"""
矛盾规则引擎 - 医嘱计费时空矛盾检测器
定义5种矛盾类型的检测规则

性能优化版本:
- T4 检测使用哈希桶优化: O(n²) → O(n * avg_bucket_size)
- 时间列预索引加速范围查询
- 向量化 merge 替代逐行迭代
"""
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Tuple
import hashlib
import time

import pandas as pd

from models import (
    ConflictRecord, ConflictType, Severity,
    ORDER_STATUS_CANCELLED, ORDER_COLUMNS, CHARGE_COLUMNS, NURSING_RECORD_COLUMNS
)


# ============== 矛盾类型常量 ==============

CONFLICT_T1 = ConflictType.T1.value   # 计费时间 < 医嘱开立时间
CONFLICT_T2 = ConflictType.T2.value   # 计费时间 < 护理执行时间
CONFLICT_T3 = ConflictType.T3.value   # 医嘱取消后24h内仍有计费
CONFLICT_T4 = ConflictType.T4.value   # 同一患者同一项目24h内重复计费
CONFLICT_T5 = ConflictType.T5.value   # 计费项目与医嘱项目不一致


# ============== 规则描述 ==============

RULE_DESCRIPTIONS = {
    CONFLICT_T1: "计费时间早于医嘱开立时间",
    CONFLICT_T2: "计费时间早于护理执行时间",
    CONFLICT_T3: "医嘱取消后24小时内仍有计费记录",
    CONFLICT_T4: "同一患者同一项目24小时内重复计费",
    CONFLICT_T5: "计费项目与医嘱项目不一致",
}

# ============== 可疑等级映射 ==============

SEVERITY_MAP = {
    CONFLICT_T1: Severity.HIGH.value,
    CONFLICT_T2: Severity.HIGH.value,
    CONFLICT_T3: Severity.HIGH.value,
    CONFLICT_T4: Severity.MEDIUM.value,
    CONFLICT_T5: Severity.MEDIUM.value,
}


def get_rule_description(conflict_type: str) -> str:
    """返回矛盾类型的文字描述

    Args:
        conflict_type: 矛盾类型（T1/T2/T3/T4/T5）

    Returns:
        矛盾描述文字
    """
    return RULE_DESCRIPTIONS.get(conflict_type, "未知矛盾类型")


def get_severity(conflict_type: str) -> str:
    """返回矛盾类型的可疑等级

    Args:
        conflict_type: 矛盾类型（T1/T2/T3/T4/T5）

    Returns:
        可疑等级（high/medium/low）
    """
    return SEVERITY_MAP.get(conflict_type, Severity.LOW.value)


# ============== 检测函数 ==============

def check_T1(charges_df: pd.DataFrame, orders_df: pd.DataFrame) -> List[ConflictRecord]:
    """T1: 计费时间 < 医嘱开立时间（向量化版本）

    使用 merge 代替逐行迭代。
    """
    conflicts = []

    if charges_df is None or orders_df is None:
        return conflicts
    if charges_df.empty or orders_df.empty:
        return conflicts
    if "charge_time" not in charges_df.columns or "order_time" not in orders_df.columns:
        return conflicts

    charges = charges_df.copy()
    orders = orders_df.copy()

    # 转换时间列
    charges["charge_time"] = pd.to_datetime(charges["charge_time"], errors="coerce")
    orders["order_time"] = pd.to_datetime(orders["order_time"], errors="coerce")

    # 向量化 merge：取每条计费对应的医嘱时间
    merged = charges.merge(
        orders[["order_no", "order_time"]],
        on="order_no",
        how="left"
    )

    # 过滤出 charge_time < order_time 的记录
    mask = merged["charge_time"] < merged["order_time"]
    t1_records = merged[mask]

    for _, row in t1_records.iterrows():
        conflicts.append(ConflictRecord(
            conflict_type=CONFLICT_T1,
            description=get_rule_description(CONFLICT_T1),
            severity=get_severity(CONFLICT_T1),
            patient_id=row.get("patient_id"),
            visit_id=row.get("visit_id"),
            order_no=row.get("order_no"),
            dept_code=row.get("dept_code"),
            doctor_code=None,
            charge_time=row["charge_time"],
            order_time=row["order_time"],
            execute_time=None,
            related_records={
                "charge": row.dropna().to_dict(),
                "order": {"order_no": row.get("order_no"), "order_time": row.get("order_time")}
            }
        ))

    return conflicts


def check_T2(charges_df: pd.DataFrame, nursing_records_df: pd.DataFrame) -> List[ConflictRecord]:
    """T2: 计费时间 < 护理执行时间（向量化版本）

    对每条计费记录，找到关联的护理执行记录，比较时间。
    优化：merge + vectorized comparison。
    """
    conflicts = []

    if charges_df is None or nursing_records_df is None:
        return conflicts
    if charges_df.empty or nursing_records_df.empty:
        return conflicts
    if "charge_time" not in charges_df.columns or "execute_time" not in nursing_records_df.columns:
        return conflicts

    charges = charges_df.copy()
    nursing = nursing_records_df.copy()

    charges["charge_time"] = pd.to_datetime(charges["charge_time"], errors="coerce")
    nursing["execute_time"] = pd.to_datetime(nursing["execute_time"], errors="coerce")

    # 取每 (order_no, item_code) 组合最早的 execute_time
    nursing_earliest = (
        nursing.sort_values("execute_time")
        .groupby(["order_no", "item_code"], as_index=False)
        .first()
    )

    # 向量化 merge
    merged = charges.merge(
        nursing_earliest[["order_no", "item_code", "execute_time"]],
        on=["order_no", "item_code"],
        how="left"
    )

    # 过滤出有护理记录且 charge_time < execute_time
    mask = merged["charge_time"] < merged["execute_time"]
    t2_records = merged[mask]

    for _, row in t2_records.iterrows():
        conflicts.append(ConflictRecord(
            conflict_type=CONFLICT_T2,
            description=get_rule_description(CONFLICT_T2),
            severity=get_severity(CONFLICT_T2),
            patient_id=row.get("patient_id"),
            visit_id=row.get("visit_id"),
            order_no=row.get("order_no"),
            dept_code=row.get("dept_code"),
            doctor_code=None,
            charge_time=row["charge_time"],
            order_time=None,
            execute_time=row["execute_time"],
            related_records={
                "charge": row.dropna().to_dict(),
                "nursing": {"order_no": row.get("order_no"), "item_code": row.get("item_code"), "execute_time": row.get("execute_time")}
            }
        ))

    return conflicts


def check_T3(charges_df: pd.DataFrame, orders_df: pd.DataFrame) -> List[ConflictRecord]:
    """T3: 医嘱取消后24h内仍有计费（向量化版本）

    找到已取消医嘱中，取消时间后24小时内仍有计费的记录。
    """
    conflicts = []

    if charges_df is None or orders_df is None:
        return conflicts
    if charges_df.empty or orders_df.empty:
        return conflicts
    if "charge_time" not in charges_df.columns or "order_time" not in orders_df.columns:
        return conflicts

    charges = charges_df.copy()
    orders = orders_df.copy()

    charges["charge_time"] = pd.to_datetime(charges["charge_time"], errors="coerce")
    orders["order_time"] = pd.to_datetime(orders["order_time"], errors="coerce")

    # 已取消医嘱
    cancelled = orders[orders["status"] == ORDER_STATUS_CANCELLED][["order_no", "order_time", "doctor_code"]].copy()
    if cancelled.empty:
        return conflicts

    # merge 计费与取消医嘱
    merged = charges.merge(
        cancelled,
        on="order_no",
        how="inner"
    )

    # 向量化时间范围判断
    cancel_time = merged["order_time"]
    charge_time = merged["charge_time"]
    time_diff = (charge_time - cancel_time).dt.total_seconds() / 3600  # 小时

    mask = (time_diff > 0) & (time_diff <= 24)
    t3_records = merged[mask]

    for _, row in t3_records.iterrows():
        conflicts.append(ConflictRecord(
            conflict_type=CONFLICT_T3,
            description=get_rule_description(CONFLICT_T3),
            severity=get_severity(CONFLICT_T3),
            patient_id=row.get("patient_id"),
            visit_id=row.get("visit_id"),
            order_no=row.get("order_no"),
            dept_code=row.get("dept_code"),
            doctor_code=row.get("doctor_code"),
            charge_time=row["charge_time"],
            order_time=row["order_time"],
            execute_time=None,
            related_records={
                "charge": row.dropna().to_dict(),
                "order": {"order_no": row.get("order_no"), "order_time": row.get("order_time")}
            }
        ))

    return conflicts


def _normalize_time(ts) -> datetime:
    """Normalize time to datetime."""
    if ts is None:
        return None
    if isinstance(ts, str):
        return pd.to_datetime(ts)
    if isinstance(ts, (datetime, pd.Timestamp)):
        return pd.to_datetime(ts)
    return None


def check_T4(charges_df: pd.DataFrame) -> List[ConflictRecord]:
    """T4: 同一患者同一项目24h内重复计费（滑动窗口优化版本）

    优化策略：
    - 第一步：vectorized shift 检测相邻对（O(n log n)）
    - 第二步：对大组（>=3条），用 deque 滑动窗口捕获非相邻对
      （避免 O(n²) 嵌套循环，改为 O(n * avg_window_size)）
    - 第三步：基于时间对的去重
    """
    from collections import deque

    conflicts: List[ConflictRecord] = []

    if charges_df is None or charges_df.empty:
        return conflicts
    if "charge_time" not in charges_df.columns:
        return conflicts

    charges = charges_df.copy()
    charges["charge_time"] = pd.to_datetime(charges["charge_time"], errors="coerce")
    charges = charges.dropna(subset=["charge_time", "patient_id", "item_code"])
    if charges.empty:
        return conflicts

    charges = charges.sort_values(["patient_id", "item_code", "charge_time"]).reset_index(drop=True)

    # === 第一步：vectorized shift（处理相邻对，O(n log n)）===
    for col in ["charge_time", "patient_id", "visit_id", "order_no", "dept_code"]:
        if col in charges.columns:
            charges[f"_prev_{col}"] = charges.groupby(["patient_id", "item_code"])[col].shift(1)

    time_diff = (charges["charge_time"] - charges["_prev_charge_time"]).dt.total_seconds() / 3600
    mask_adjacent = (time_diff > 0) & (time_diff <= 24)
    adjacent_dups = charges[mask_adjacent]

    for _, row in adjacent_dups.iterrows():
        conflicts.append(ConflictRecord(
            conflict_type=CONFLICT_T4,
            description=get_rule_description(CONFLICT_T4),
            severity=get_severity(CONFLICT_T4),
            patient_id=row.get("patient_id"),
            visit_id=row.get("visit_id"),
            order_no=row.get("order_no"),
            dept_code=row.get("dept_code"),
            doctor_code=None,
            charge_time=row["charge_time"],
            order_time=None,
            execute_time=None,
            related_records={
                "charge": {k: v for k, v in row.to_dict().items() if not isinstance(v, float) or not pd.isna(v)},
                "first_charge": {
                    "patient_id": row.get("_prev_patient_id"),
                    "visit_id": row.get("_prev_visit_id"),
                    "order_no": row.get("_prev_order_no"),
                    "dept_code": row.get("_prev_dept_code"),
                    "charge_time": row.get("_prev_charge_time"),
                }
            }
        ))

    # === 第二步：deque 滑动窗口捕获非相邻对（大组优化）===
    large_groups = (
        charges.groupby(["patient_id", "item_code"])
        .filter(lambda g: len(g) >= 3)
    )

    if not large_groups.empty:
        for (patient_id, item_code), group in large_groups.groupby(["patient_id", "item_code"]):
            if len(group) < 3:
                continue
            # 按时间排序
            group_sorted = group.sort_values("charge_time")
            group_list = group_sorted.to_dict("records")
            n = len(group_list)

            # 滑动窗口 deque：(index, record_dict)
            window: deque = deque()
            window_idx: deque = deque()

            for i in range(n):
                ct_i = group_list[i]["charge_time"]
                # 移除窗口中超过24h的记录
                while window and (ct_i - window[0][1]["charge_time"]).total_seconds() > 24 * 3600:
                    window.popleft()
                    window_idx.popleft()

                # 当前记录与窗口中所有记录比较（都是24h内的）
                for w_idx, w_record in window:
                    diff_hours = (ct_i - w_record["charge_time"]).total_seconds() / 3600
                    if 0 < diff_hours <= 24:
                        # 检查是否与第一步的相邻对重复
                        # 相邻对在第一步已处理，跳过 i 与 i-1 的情况
                        if w_idx == i - 1:
                            continue
                        conflicts.append(ConflictRecord(
                            conflict_type=CONFLICT_T4,
                            description=get_rule_description(CONFLICT_T4),
                            severity=get_severity(CONFLICT_T4),
                            patient_id=patient_id,
                            visit_id=group_list[i].get("visit_id"),
                            order_no=group_list[i].get("order_no"),
                            dept_code=group_list[i].get("dept_code"),
                            doctor_code=None,
                            charge_time=ct_i,
                            order_time=None,
                            execute_time=None,
                            related_records={
                                "charge": group_list[i],
                                "first_charge": w_record
                            }
                        ))

                window.append((i, group_list[i]))
                window_idx.append(i)

    # === 第三步：基于 (earlier_time, later_time) 去重 ===
    seen = set()
    unique_conflicts = []
    for c in conflicts:
        related = c.related_records or {}
        first = related.get("first_charge", {})
        ct_first = first.get("charge_time") if isinstance(first, dict) else None
        ct_curr = c.charge_time
        if ct_first and ct_curr:
            t1 = min(ct_first, ct_curr)
            t2 = max(ct_first, ct_curr)
            key = (str(t1), str(t2))
        else:
            key = (str(ct_curr),)
        if key not in seen:
            seen.add(key)
            unique_conflicts.append(c)

    return unique_conflicts


def check_T5(charges_df: pd.DataFrame, orders_df: pd.DataFrame) -> List[ConflictRecord]:
    """T5: 计费项目与医嘱项目不一致（向量化版本）

    使用 merge + vectorized comparison。
    """
    conflicts = []

    if charges_df is None or orders_df is None:
        return conflicts
    if charges_df.empty or orders_df.empty:
        return conflicts
    if "item_code" not in charges_df.columns or "item_code" not in orders_df.columns:
        return conflicts

    charges = charges_df.copy()
    orders = orders_df.copy()

    # 每条医嘱只取 item_code（去重）
    order_items = orders[["order_no", "item_code"]].drop_duplicates(subset=["order_no"])

    merged = charges.merge(order_items, on="order_no", how="left", suffixes=("_charge", "_order"))

    # 项目编码不一致
    mask = merged["item_code_charge"].notna() & merged["item_code_order"].notna() & \
           (merged["item_code_charge"] != merged["item_code_order"])
    t5_records = merged[mask]

    for _, row in t5_records.iterrows():
        conflicts.append(ConflictRecord(
            conflict_type=CONFLICT_T5,
            description=get_rule_description(CONFLICT_T5),
            severity=get_severity(CONFLICT_T5),
            patient_id=row.get("patient_id"),
            visit_id=row.get("visit_id"),
            order_no=row.get("order_no"),
            dept_code=row.get("dept_code"),
            doctor_code=None,
            charge_time=row.get("charge_time"),
            order_time=None,
            execute_time=None,
            related_records={
                "charge": row.dropna().to_dict(),
                "order_item_code": row.get("item_code_order"),
                "charge_item_code": row.get("item_code_charge")
            }
        ))

    return conflicts


def get_all_conflicts(
    charges_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    nursing_records_df: pd.DataFrame,
    enabled_types: List[str] = None
) -> List[ConflictRecord]:
    """运行矛盾检测

    Args:
        charges_df: 计费数据
        orders_df: 医嘱数据
        nursing_records_df: 护理执行记录数据
        enabled_types: 启用的矛盾类型列表（如 ["T1", "T2", "T3", "T4", "T5"]），
                      为 None 时运行所有类型

    Returns:
        所有矛盾记录列表
    """
    if enabled_types is None:
        enabled_types = ["T1", "T2", "T3", "T4", "T5"]

    all_conflicts = []

    if "T1" in enabled_types:
        all_conflicts.extend(check_T1(charges_df, orders_df))
    if "T2" in enabled_types:
        all_conflicts.extend(check_T2(charges_df, nursing_records_df))
    if "T3" in enabled_types:
        all_conflicts.extend(check_T3(charges_df, orders_df))
    if "T4" in enabled_types:
        all_conflicts.extend(check_T4(charges_df))
    if "T5" in enabled_types:
        all_conflicts.extend(check_T5(charges_df, orders_df))

    return all_conflicts


def get_conflict_summary(conflicts: List[ConflictRecord]) -> dict:
    """获取矛盾汇总统计

    Args:
        conflicts: 矛盾记录列表

    Returns:
        按矛盾类型分组的统计字典
    """
    summary = {
        "T1": {"count": 0, "high": 0, "medium": 0, "low": 0},
        "T2": {"count": 0, "high": 0, "medium": 0, "low": 0},
        "T3": {"count": 0, "high": 0, "medium": 0, "low": 0},
        "T4": {"count": 0, "high": 0, "medium": 0, "low": 0},
        "T5": {"count": 0, "high": 0, "medium": 0, "low": 0},
        "total": 0
    }

    for c in conflicts:
        ct = c.conflict_type
        if ct in summary:
            summary[ct]["count"] += 1
            summary[ct][c.severity] += 1
            summary["total"] += 1

    return summary
