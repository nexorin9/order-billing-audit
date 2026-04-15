"""
检测引擎 - 医嘱计费时空矛盾检测器
核心检测逻辑，加载数据并运行规则

性能优化:
- 时间列索引加速范围查询
- 30分钟TTL缓存检测结果
"""
import os
import hashlib
import time
from datetime import datetime
from typing import Optional, List

import pandas as pd

from models import (
    CONFLICT_COLUMNS, ConflictRecord,
    create_empty_orders_df, create_empty_charges_df,
    create_empty_nursing_records_df, create_empty_conflicts_df
)
from rules import (
    check_T1, check_T2, check_T3, check_T4, check_T5,
    get_all_conflicts, get_conflict_summary,
    CONFLICT_T1, CONFLICT_T2, CONFLICT_T3, CONFLICT_T4, CONFLICT_T5
)
from data_quality import DataQualityChecker, check_data_quality
from config import Config, get_config


# ============== 检测结果缓存（30分钟TTL） ==============

_DETECTION_CACHE: dict = {}
_CACHE_TTL_SECONDS = 30 * 60  # 30 minutes


def _get_cache_key(input_dir: str) -> str:
    """生成缓存键（基于数据文件路径和修改时间）"""
    key_parts = [input_dir]
    for fname in ["orders.csv", "charges.csv", "nursing_records.csv"]:
        fpath = os.path.join(input_dir, fname)
        if os.path.exists(fpath):
            key_parts.append(f"{fname}:{os.path.getmtime(fpath):.0f}")
    key_str = "|".join(key_parts)
    return hashlib.md5(key_str.encode()).hexdigest()


def _get_cached_results(cache_key: str) -> Optional[tuple]:
    """获取缓存的检测结果"""
    entry = _DETECTION_CACHE.get(cache_key)
    if entry is None:
        return None
    results, summary, timestamp = entry
    if time.time() - timestamp > _CACHE_TTL_SECONDS:
        del _DETECTION_CACHE[cache_key]
        return None
    return results, summary


def _set_cached_results(cache_key: str, results: List[ConflictRecord], summary: dict):
    """设置检测结果缓存"""
    _DETECTION_CACHE[cache_key] = (results, summary, time.time())
    # 限制缓存数量
    if len(_DETECTION_CACHE) > 10:
        oldest_key = min(_DETECTION_CACHE, key=lambda k: _DETECTION_CACHE[k][2])
        del _DETECTION_CACHE[oldest_key]


class Detector:
    """矛盾检测引擎"""

    def __init__(self, input_dir: str = None, config: Config = None):
        """初始化检测器

        Args:
            input_dir: 数据文件所在目录（默认使用项目 data/ 目录）
            config: 配置对象（默认使用全局配置）
        """
        if input_dir is None:
            input_dir = os.path.join(os.path.dirname(__file__), "..", "data")
        self.input_dir = input_dir
        self._config = config if config is not None else get_config()

        self.orders_df = create_empty_orders_df()
        self.charges_df = create_empty_charges_df()
        self.nursing_records_df = create_empty_nursing_records_df()

        self._results: List[ConflictRecord] = []
        self._summary: dict = {}

    def load_data(self, input_dir: str = None) -> "Detector":
        """加载 orders、charges、nursing_records 数据

        Args:
            input_dir: 数据文件目录路径

        Returns:
            self（支持链式调用）
        """
        if input_dir is not None:
            self.input_dir = input_dir

        orders_file = os.path.join(self.input_dir, "orders.csv")
        charges_file = os.path.join(self.input_dir, "charges.csv")
        nursing_file = os.path.join(self.input_dir, "nursing_records.csv")

        if os.path.exists(orders_file):
            self.orders_df = pd.read_csv(orders_file, encoding="utf-8")
            # 转换时间列
            if "order_time" in self.orders_df.columns:
                self.orders_df["order_time"] = pd.to_datetime(
                    self.orders_df["order_time"], errors="coerce"
                )

        if os.path.exists(charges_file):
            self.charges_df = pd.read_csv(charges_file, encoding="utf-8")
            if "charge_time" in self.charges_df.columns:
                self.charges_df["charge_time"] = pd.to_datetime(
                    self.charges_df["charge_time"], errors="coerce"
                )

        if os.path.exists(nursing_file):
            self.nursing_records_df = pd.read_csv(nursing_file, encoding="utf-8")
            if "execute_time" in self.nursing_records_df.columns:
                self.nursing_records_df["execute_time"] = pd.to_datetime(
                    self.nursing_records_df["execute_time"], errors="coerce"
                )

        # 时间列排序优化：加速时间范围查询（不设索引，避免破坏列访问）
        if not self.orders_df.empty and "order_time" in self.orders_df.columns:
            self.orders_df = self.orders_df.sort_values("order_time")
        if not self.charges_df.empty and "charge_time" in self.charges_df.columns:
            self.charges_df = self.charges_df.sort_values("charge_time")
        if not self.nursing_records_df.empty and "execute_time" in self.nursing_records_df.columns:
            self.nursing_records_df = self.nursing_records_df.sort_values("execute_time")

        return self

    def detect_all(self, enabled_types: List[str] = None) -> "Detector":
        """运行矛盾检测

        根据配置或 enabled_types 参数决定运行哪些类型的检测。

        Args:
            enabled_types: 启用的矛盾类型列表（如 ["T1", "T2", "T3"]），
                          为 None 时使用配置文件中的 enabled_types

        Returns:
            self（支持链式调用）
        """
        if enabled_types is None:
            enabled_types = self._config.enabled_types

        # 如果没有启用任何类型，直接返回
        if not enabled_types:
            self._results = []
            self._summary = {"total": 0}
            return self

        cache_key = _get_cache_key(self.input_dir)

        # 尝试从缓存获取
        cached = _get_cached_results(cache_key)
        if cached is not None:
            cached_results, cached_summary = cached
            # 缓存命中，但需要过滤掉未启用的类型
            if enabled_types != ["T1", "T2", "T3", "T4", "T5"]:
                self._results = [r for r in cached_results if r.conflict_type in enabled_types]
                self._summary = get_conflict_summary(self._results)
            else:
                self._results = cached_results
                self._summary = cached_summary
            return self

        # 缓存未命中，运行检测
        self._results = get_all_conflicts(
            self.charges_df,
            self.orders_df,
            self.nursing_records_df,
            enabled_types=enabled_types
        )
        self._summary = get_conflict_summary(self._results)

        # 写入缓存
        _set_cached_results(cache_key, self._results, self._summary)
        return self

    def detect_t1(self) -> List[ConflictRecord]:
        """T1: 计费时间 < 医嘱开立时间

        Returns:
            T1 矛盾记录列表（同时累加到 self._results）
        """
        results = check_T1(self.charges_df, self.orders_df)
        self._results.extend(results)
        return results

    def detect_t2(self) -> List[ConflictRecord]:
        """T2: 计费时间 < 护理执行时间

        Returns:
            T2 矛盾记录列表（同时累加到 self._results）
        """
        results = check_T2(self.charges_df, self.nursing_records_df)
        self._results.extend(results)
        return results

    def detect_t3(self) -> List[ConflictRecord]:
        """T3: 医嘱取消后24h内仍有计费

        Returns:
            T3 矛盾记录列表（同时累加到 self._results）
        """
        results = check_T3(self.charges_df, self.orders_df)
        self._results.extend(results)
        return results

    def detect_t4(self) -> List[ConflictRecord]:
        """T4: 同一患者同一项目24h内重复计费

        Returns:
            T4 矛盾记录列表（同时累加到 self._results）
        """
        results = check_T4(self.charges_df)
        self._results.extend(results)
        return results

    def detect_t5(self) -> List[ConflictRecord]:
        """T5: 计费项目与医嘱项目不一致

        Returns:
            T5 矛盾记录列表（同时累加到 self._results）
        """
        results = check_T5(self.charges_df, self.orders_df)
        self._results.extend(results)
        return results

    def get_results(
        self,
        conflict_type: str = None,
        severity: str = None,
        dept_code: str = None,
        limit: int = None
    ) -> pd.DataFrame:
        """返回检测结果 DataFrame

        Args:
            conflict_type: 按矛盾类型过滤（T1/T2/T3/T4/T5）
            severity: 按可疑等级过滤（high/medium/low）
            dept_code: 按科室过滤
            limit: 限制返回条数

        Returns:
            矛盾记录 DataFrame
        """
        if not self._results:
            return create_empty_conflicts_df()

        rows = []
        for record in self._results:
            row = record.to_dict()
            rows.append(row)

        df = pd.DataFrame(rows)

        # 应用过滤
        if conflict_type:
            df = df[df["conflict_type"] == conflict_type]
        if severity:
            df = df[df["severity"] == severity]
        if dept_code:
            df = df[df["dept_code"] == dept_code]

        if limit:
            df = df.head(limit)

        return df

    def get_summary(self) -> dict:
        """返回汇总统计（每种矛盾数量）

        Returns:
            汇总统计字典，格式：
            {
                "T1": {"count": int, "high": int, "medium": int, "low": int},
                "T2": {...},
                ...
                "total": int
            }
        """
        if not self._summary:
            self._summary = get_conflict_summary(self._results)
        return self._summary

    def add_metadata(self) -> "Detector":
        """给矛盾记录附加科室、医生、时间段信息

        为每条矛盾记录补充以下元数据：
        - 科室名称（从 dept_code 映射）
        - 矛盾发生的时间段（班次：白班/夜班/周末）

        Returns:
            self（支持链式调用）
        """
        # 科室名称映射
        DEPT_NAMES = {
            "D001": "内科", "D002": "外科", "D003": "儿科", "D004": "妇产科", "D005": "骨科",
            "D006": "神经科", "D007": "心内科", "D008": "呼吸科", "D009": "消化科", "D010": "ICU"
        }

        def get_shift(dt: datetime) -> str:
            """根据时间判断班次"""
            if dt is None:
                return "未知"
            hour = dt.hour
            if 8 <= hour < 18:
                return "白班"
            elif 18 <= hour < 24 or 0 <= hour < 8:
                return "夜班"
            return "未知"

        def get_weekday(dt: datetime) -> str:
            """判断是否周末"""
            if dt is None:
                return "未知"
            if dt.weekday() >= 5:
                return "周末"
            return "工作日"

        enriched = []
        for record in self._results:
            d = record.to_dict()
            # 科室名称
            d["dept_name"] = DEPT_NAMES.get(record.dept_code, record.dept_code)
            # 班次
            charge_time = record.charge_time
            d["shift"] = get_shift(charge_time)
            d["is_weekend"] = get_weekday(charge_time)
            # 时间段（小时粒度，用于后续分析）
            if charge_time:
                d["charge_hour"] = charge_time.hour
            else:
                d["charge_hour"] = None
            enriched.append(d)

        # 用附加字段更新 _results（转为 EnrichedConflictRecord 暂不支持，仅保留 dict 形式）
        self._enriched = enriched
        return self

    def get_enriched_results(
        self,
        conflict_type: str = None,
        severity: str = None,
        dept_code: str = None
    ) -> pd.DataFrame:
        """返回带元数据的检测结果

        Args:
            conflict_type: 按矛盾类型过滤
            severity: 按可疑等级过滤
            dept_code: 按科室过滤

        Returns:
            带元数据的矛盾记录 DataFrame
        """
        if hasattr(self, "_enriched") and self._enriched:
            df = pd.DataFrame(self._enriched)
        else:
            return self.get_results(conflict_type, severity, dept_code)

        if conflict_type:
            df = df[df["conflict_type"] == conflict_type]
        if severity:
            df = df[df["severity"] == severity]
        if dept_code:
            df = df[df["dept_code"] == dept_code]

        return df

    def get_data_info(self) -> dict:
        """获取已加载数据的基本信息

        Returns:
            数据统计字典
        """
        return {
            "orders_count": len(self.orders_df),
            "charges_count": len(self.charges_df),
            "nursing_records_count": len(self.nursing_records_df),
            "conflicts_found": len(self._results),
            "data_time_range": {
                "orders": {
                    "min": str(self.orders_df["order_time"].min()) if "order_time" in self.orders_df.columns else None,
                    "max": str(self.orders_df["order_time"].max()) if "order_time" in self.orders_df.columns else None,
                },
                "charges": {
                    "min": str(self.charges_df["charge_time"].min()) if "charge_time" in self.charges_df.columns else None,
                    "max": str(self.charges_df["charge_time"].max()) if "charge_time" in self.charges_df.columns else None,
                }
            }
        }

    def get_related_records(
        self,
        order_no: str = None,
        patient_id: str = None,
        visit_id: str = None,
        item_code: str = None,
        charge_time: str = None
    ) -> dict:
        """获取与矛盾相关的原始记录（医嘱、计费、护理执行记录）

        Args:
            order_no: 医嘱编号
            patient_id: 患者ID
            visit_id: 住院次数
            item_code: 项目编码
            charge_time: 计费时间（用于精确匹配）

        Returns:
            包含 order_record, charge_record, nursing_records 的字典
        """
        result = {
            "order_record": None,
            "charge_record": None,
            "nursing_records": []
        }

        # 查找医嘱记录
        if order_no and not self.orders_df.empty:
            orders = self.orders_df
            if "order_no" in orders.columns:
                match = orders[orders["order_no"] == order_no]
                if not match.empty:
                    record = match.iloc[0].to_dict()
                    for key, value in record.items():
                        if isinstance(value, (datetime, pd.Timestamp)):
                            record[key] = value.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(value) else None
                    result["order_record"] = record

        # 查找计费记录
        if order_no and not self.charges_df.empty:
            charges = self.charges_df
            if "order_no" in charges.columns:
                # 可能有多条计费记录，查找与矛盾相关的
                matches = charges[charges["order_no"] == order_no]
                if not matches.empty:
                    # 如果有 charge_time，进一步精确匹配
                    if charge_time:
                        try:
                            ct = pd.to_datetime(charge_time)
                            for _, row in matches.iterrows():
                                if pd.notna(row.get("charge_time")) and row["charge_time"] == ct:
                                    record = row.to_dict()
                                    for key, value in record.items():
                                        if isinstance(value, (datetime, pd.Timestamp)):
                                            record[key] = value.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(value) else None
                                    result["charge_record"] = record
                                    break
                        except:
                            pass
                    # 如果没找到精确匹配，取第一条
                    if result["charge_record"] is None:
                        record = matches.iloc[0].to_dict()
                        for key, value in record.items():
                            if isinstance(value, (datetime, pd.Timestamp)):
                                record[key] = value.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(value) else None
                        result["charge_record"] = record

        # 查找护理执行记录
        if order_no and not self.nursing_records_df.empty:
            nursing = self.nursing_records_df
            if "order_no" in nursing.columns:
                matches = nursing[nursing["order_no"] == order_no]
                if not matches.empty:
                    records = []
                    for _, row in matches.iterrows():
                        record = row.to_dict()
                        for key, value in record.items():
                            if isinstance(value, (datetime, pd.Timestamp)):
                                record[key] = value.strftime("%Y-%m-%d %H:%M:%S") if pd.notna(value) else None
                        records.append(record)
                    result["nursing_records"] = records

        return result

    def check_data_quality(self) -> dict:
        """检查数据质量（空值时间戳、跨天医嘱、多次住院等）

        Returns:
            数据质量检查汇总统计字典
        """
        checker = DataQualityChecker()
        checker.load_data(
            orders_df=self.orders_df,
            charges_df=self.charges_df,
            nursing_df=self.nursing_records_df
        ).check_all()
        self._quality_checker = checker
        return checker.get_summary()

    def get_data_quality_issues(
        self,
        issue_type: str = None,
        severity: str = None
    ) -> list:
        """获取数据质量问题列表

        Args:
            issue_type: 按问题类型过滤
            severity: 按严重等级过滤

        Returns:
            问题列表
        """
        if not hasattr(self, "_quality_checker") or self._quality_checker is None:
            self.check_data_quality()
        return self._quality_checker.get_issues(issue_type=issue_type, severity=severity)

    def get_data_quality_report(self) -> str:
        """生成数据质量报告（Markdown格式）

        Returns:
            Markdown格式的数据质量报告
        """
        if not hasattr(self, "_quality_checker") or self._quality_checker is None:
            self.check_data_quality()
        return self._quality_checker.generate_quality_report()
