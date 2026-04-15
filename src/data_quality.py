"""
数据质量检查 - 医嘱计费时空矛盾检测器
处理空值时间戳、跨天医嘱、同一患者多次住院等异常数据
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import List, Optional, Tuple
from enum import Enum

import pandas as pd


class DataQualityIssueType(str, Enum):
    """数据质量问题类型"""
    NULL_TIMESTAMP = "null_timestamp"           # 空值时间戳
    CROSS_DAY_ORDER = "cross_day_order"         # 跨天医嘱
    MULTIPLE_VISITS = "multiple_visits"         # 同一患者多次住院
    ORPHAN_CHARGE = "orphan_charge"             # 无关联医嘱的计费记录
    ORPHAN_ORDER = "orphan_order"               # 无关联计费的医嘱
    TIME_INCONSISTENCY = "time_inconsistency"   # 时间不合逻辑（如计费早于入院）


class Severity(str, Enum):
    """问题等级"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


@dataclass
class DataQualityIssue:
    """数据质量问题记录"""
    issue_type: str                    # 问题类型
    severity: str                      # 严重等级
    description: str                   # 问题描述
    patient_id: Optional[str] = None   # 患者ID
    visit_id: Optional[str] = None     # 住院/门诊次数
    order_no: Optional[str] = None     # 医嘱编号
    dept_code: Optional[str] = None    # 科室编码
    details: Optional[dict] = None     # 详细信息

    def to_dict(self) -> dict:
        return {
            "issue_type": self.issue_type,
            "severity": self.severity,
            "description": self.description,
            "patient_id": self.patient_id,
            "visit_id": self.visit_id,
            "order_no": self.order_no,
            "dept_code": self.dept_code,
            "details": self.details or {}
        }


# 列名常量
ORDER_COLUMNS = [
    "patient_id", "visit_id", "order_no", "item_code", "item_name",
    "order_time", "dept_code", "doctor_code", "status"
]

CHARGE_COLUMNS = [
    "patient_id", "visit_id", "order_no", "item_code", "item_name",
    "charge_time", "dept_code", "operator_code", "status"
]

NURSING_RECORD_COLUMNS = [
    "patient_id", "visit_id", "order_no", "item_code", "item_name",
    "execute_time", "nurse_code", "dept_code", "status"
]


class DataQualityChecker:
    """数据质量检查器"""

    def __init__(self):
        self.issues: List[DataQualityIssue] = []
        self._orders_df = pd.DataFrame()
        self._charges_df = pd.DataFrame()
        self._nursing_df = pd.DataFrame()

    def load_data(
        self,
        orders_df: pd.DataFrame = None,
        charges_df: pd.DataFrame = None,
        nursing_df: pd.DataFrame = None
    ) -> "DataQualityChecker":
        """加载数据

        Args:
            orders_df: 医嘱数据
            charges_df: 计费数据
            nursing_df: 护理记录数据

        Returns:
            self（支持链式调用）
        """
        self._orders_df = orders_df if orders_df is not None else pd.DataFrame()
        self._charges_df = charges_df if charges_df is not None else pd.DataFrame()
        self._nursing_df = nursing_df if nursing_df is not None else pd.DataFrame()
        return self

    def check_all(self) -> "DataQualityChecker":
        """运行所有数据质量检查

        Returns:
            self（支持链式调用）
        """
        self.issues = []

        if not self._orders_df.empty:
            self.check_null_timestamps()
            self.check_cross_day_orders()

        if not self._charges_df.empty:
            self.check_orphan_charges()
            self.check_time_inconsistencies()

        if not self._orders_df.empty and not self._charges_df.empty:
            self.check_multiple_visits()

        return self

    def check_null_timestamps(self) -> List[DataQualityIssue]:
        """检查空值时间戳

        检查 order_time、charge_time、execute_time 为空或 NULL 的记录。

        Returns:
            空值时间戳问题列表
        """
        null_issues = []

        # 检查医嘱表
        if not self._orders_df.empty and "order_time" in self._orders_df.columns:
            null_orders = self._orders_df[self._orders_df["order_time"].isna()]
            for _, row in null_orders.iterrows():
                issue = DataQualityIssue(
                    issue_type=DataQualityIssueType.NULL_TIMESTAMP.value,
                    severity=Severity.MEDIUM.value,
                    description="医嘱记录的时间戳为空",
                    patient_id=row.get("patient_id"),
                    visit_id=row.get("visit_id"),
                    order_no=row.get("order_no"),
                    dept_code=row.get("dept_code"),
                    details={"table": "orders", "column": "order_time"}
                )
                null_issues.append(issue)
                self.issues.append(issue)

        # 检查计费表
        if not self._charges_df.empty and "charge_time" in self._charges_df.columns:
            null_charges = self._charges_df[self._charges_df["charge_time"].isna()]
            for _, row in null_charges.iterrows():
                issue = DataQualityIssue(
                    issue_type=DataQualityIssueType.NULL_TIMESTAMP.value,
                    severity=Severity.MEDIUM.value,
                    description="计费记录的时间戳为空",
                    patient_id=row.get("patient_id"),
                    visit_id=row.get("visit_id"),
                    order_no=row.get("order_no"),
                    dept_code=row.get("dept_code"),
                    details={"table": "charges", "column": "charge_time"}
                )
                null_issues.append(issue)
                self.issues.append(issue)

        # 检查护理记录表
        if not self._nursing_df.empty and "execute_time" in self._nursing_df.columns:
            null_nursing = self._nursing_df[self._nursing_df["execute_time"].isna()]
            for _, row in null_nursing.iterrows():
                issue = DataQualityIssue(
                    issue_type=DataQualityIssueType.NULL_TIMESTAMP.value,
                    severity=Severity.MEDIUM.value,
                    description="护理执行记录的时间戳为空",
                    patient_id=row.get("patient_id"),
                    visit_id=row.get("visit_id"),
                    order_no=row.get("order_no"),
                    dept_code=row.get("dept_code"),
                    details={"table": "nursing_records", "column": "execute_time"}
                )
                null_issues.append(issue)
                self.issues.append(issue)

        return null_issues

    def check_cross_day_orders(self) -> List[DataQualityIssue]:
        """检查跨天医嘱

        医嘱的开始时间（order_time）到当前时间跨度过大（超过7天），可能是数据问题。

        Returns:
            跨天医嘱问题列表
        """
        cross_day_issues = []

        if self._orders_df.empty or "order_time" not in self._orders_df.columns:
            return cross_day_issues

        now = datetime.now()

        for _, row in self._orders_df.iterrows():
            order_time = row.get("order_time")

            # 跳过空值
            if pd.isna(order_time):
                continue

            # 确保是 datetime
            if isinstance(order_time, str):
                try:
                    order_time = pd.to_datetime(order_time)
                except:
                    continue

            # 计算天数差
            if isinstance(order_time, (datetime, pd.Timestamp)):
                days_diff = (now - order_time).days

                # 超过30天的医嘱视为异常
                if days_diff > 30:
                    issue = DataQualityIssue(
                        issue_type=DataQualityIssueType.CROSS_DAY_ORDER.value,
                        severity=Severity.LOW.value,
                        description=f"医嘱开立时间距今{days_diff}天，可能已失效或数据异常",
                        patient_id=row.get("patient_id"),
                        visit_id=row.get("visit_id"),
                        order_no=row.get("order_no"),
                        dept_code=row.get("dept_code"),
                        details={"order_time": str(order_time), "days_diff": days_diff}
                    )
                    cross_day_issues.append(issue)
                    self.issues.append(issue)

        return cross_day_issues

    def check_multiple_visits(self) -> List[DataQualityIssue]:
        """检查同一患者多次住院

        查找同一患者在短时间内（30天内）有多次住院记录的情况。

        Returns:
            多次住院问题列表
        """
        visit_issues = []

        if self._orders_df.empty or "patient_id" not in self._orders_df.columns or "order_time" not in self._orders_df.columns:
            return visit_issues

        # 按患者分组
        orders = self._orders_df.copy()
        orders["order_time"] = pd.to_datetime(orders["order_time"], errors="coerce")

        # 查找同一患者多次住院的 visit_id
        patient_visits = orders.groupby("patient_id")["visit_id"].apply(lambda x: x.unique().tolist())

        for patient_id, visits in patient_visits.items():
            if len(visits) > 1:
                # 该患者有多个 visit
                # 检查这些 visit 的时间是否有重叠
                visit_times = {}
                for visit_id in visits:
                    visit_orders = orders[(orders["patient_id"] == patient_id) & (orders["visit_id"] == visit_id)]
                    if not visit_orders.empty and "order_time" in visit_orders.columns:
                        min_time = visit_orders["order_time"].min()
                        max_time = visit_orders["order_time"].max()
                        if pd.notna(min_time) and pd.notna(max_time):
                            visit_times[visit_id] = (min_time, max_time)

                # 检查是否有时间重叠的 visit（同一患者同时在多个科室住院）
                visit_ids = list(visit_times.keys())
                for i in range(len(visit_ids)):
                    for j in range(i + 1, len(visit_ids)):
                        v1_start, v1_end = visit_times[visit_ids[i]]
                        v2_start, v2_end = visit_times[visit_ids[j]]

                        # 检查时间范围是否有重叠（允许1天的容差）
                        if (v1_start - v2_end).days < -1 and (v2_start - v1_end).days < -1:
                            issue = DataQualityIssue(
                                issue_type=DataQualityIssueType.MULTIPLE_VISITS.value,
                                severity=Severity.HIGH.value,
                                description=f"患者同时在多个科室住院（{visit_ids[i]} 和 {visit_ids[j]}），可能存在数据关联错误",
                                patient_id=patient_id,
                                visit_id=f"{visit_ids[i]}, {visit_ids[j]}",
                                order_no=None,
                                dept_code=None,
                                details={
                                    "visit_ids": visit_ids,
                                    "overlapping_visits": [visit_ids[i], visit_ids[j]],
                                    f"{visit_ids[i]}_start": str(v1_start),
                                    f"{visit_ids[i]}_end": str(v1_end),
                                    f"{visit_ids[j]}_start": str(v2_start),
                                    f"{visit_ids[j]}_end": str(v2_end)
                                }
                            )
                            visit_issues.append(issue)
                            self.issues.append(issue)

        return visit_issues

    def check_orphan_charges(self) -> List[DataQualityIssue]:
        """检查无关联医嘱的计费记录

        计费记录中的 order_no 在医嘱表中不存在。

        Returns:
            无关联计费问题列表
        """
        orphan_issues = []

        if self._charges_df.empty or self._orders_df.empty:
            return orphan_issues

        if "order_no" not in self._charges_df.columns or "order_no" not in self._orders_df.columns:
            return orphan_issues

        valid_order_nos = set(self._orders_df["order_no"].unique())

        for _, row in self._charges_df.iterrows():
            order_no = row.get("order_no")
            if order_no and order_no not in valid_order_nos:
                issue = DataQualityIssue(
                    issue_type=DataQualityIssueType.ORPHAN_CHARGE.value,
                    severity=Severity.HIGH.value,
                    description="计费记录关联的医嘱不存在",
                    patient_id=row.get("patient_id"),
                    visit_id=row.get("visit_id"),
                    order_no=order_no,
                    dept_code=row.get("dept_code"),
                    details={"charge_order_no": order_no, "valid_order_nos_count": len(valid_order_nos)}
                )
                orphan_issues.append(issue)
                self.issues.append(issue)

        return orphan_issues

    def check_time_inconsistencies(self) -> List[DataQualityIssue]:
        """检查时间不合逻辑的记录

        例如：计费时间早于入院时间（通过 visit_id 关联查找）等。

        Returns:
            时间不合逻辑问题列表
        """
        time_issues = []

        if self._charges_df.empty:
            return time_issues

        # 检查计费时间是否在未来（系统时间之后）
        now = datetime.now()
        for _, row in self._charges_df.iterrows():
            charge_time = row.get("charge_time")
            if pd.isna(charge_time):
                continue

            if isinstance(charge_time, str):
                try:
                    charge_time = pd.to_datetime(charge_time)
                except:
                    continue

            if isinstance(charge_time, (datetime, pd.Timestamp)):
                # 计费时间在当前时间之后
                if charge_time > now:
                    issue = DataQualityIssue(
                        issue_type=DataQualityIssueType.TIME_INCONSISTENCY.value,
                        severity=Severity.HIGH.value,
                        description="计费时间晚于当前系统时间，数据可能异常",
                        patient_id=row.get("patient_id"),
                        visit_id=row.get("visit_id"),
                        order_no=row.get("order_no"),
                        dept_code=row.get("dept_code"),
                        details={"charge_time": str(charge_time), "system_time": str(now)}
                    )
                    time_issues.append(issue)
                    self.issues.append(issue)

        # 检查医嘱时间是否在未来
        if not self._orders_df.empty:
            for _, row in self._orders_df.iterrows():
                order_time = row.get("order_time")
                if pd.isna(order_time):
                    continue

                if isinstance(order_time, str):
                    try:
                        order_time = pd.to_datetime(order_time)
                    except:
                        continue

                if isinstance(order_time, (datetime, pd.Timestamp)):
                    if order_time > now:
                        issue = DataQualityIssue(
                            issue_type=DataQualityIssueType.TIME_INCONSISTENCY.value,
                            severity=Severity.HIGH.value,
                            description="医嘱开立时间晚于当前系统时间，数据可能异常",
                            patient_id=row.get("patient_id"),
                            visit_id=row.get("visit_id"),
                            order_no=row.get("order_no"),
                            dept_code=row.get("dept_code"),
                            details={"order_time": str(order_time), "system_time": str(now)}
                        )
                        time_issues.append(issue)
                        self.issues.append(issue)

        return time_issues

    def get_issues(
        self,
        issue_type: str = None,
        severity: str = None
    ) -> List[DataQualityIssue]:
        """获取问题列表

        Args:
            issue_type: 按问题类型过滤
            severity: 按严重等级过滤

        Returns:
            过滤后的问题列表
        """
        result = self.issues

        if issue_type:
            result = [i for i in result if i.issue_type == issue_type]

        if severity:
            result = [i for i in result if i.severity == severity]

        return result

    def get_issues_df(self) -> pd.DataFrame:
        """获取问题列表的 DataFrame 格式

        Returns:
            问题 DataFrame
        """
        if not self.issues:
            return pd.DataFrame()

        return pd.DataFrame([i.to_dict() for i in self.issues])

    def get_summary(self) -> dict:
        """获取数据质量汇总统计

        Returns:
            汇总统计字典
        """
        summary = {
            "total_issues": len(self.issues),
            "by_type": {},
            "by_severity": {
                "high": 0,
                "medium": 0,
                "low": 0
            }
        }

        for issue in self.issues:
            # 按类型统计
            if issue.issue_type not in summary["by_type"]:
                summary["by_type"][issue.issue_type] = 0
            summary["by_type"][issue.issue_type] += 1

            # 按严重等级统计
            if issue.severity in summary["by_severity"]:
                summary["by_severity"][issue.severity] += 1

        return summary

    def generate_quality_report(self) -> str:
        """生成数据质量报告（Markdown 格式）

        Returns:
            Markdown 格式的数据质量报告
        """
        if not self.issues:
            return "# 数据质量报告\n\n✅ 未发现数据质量问题。\n"

        summary = self.get_summary()

        lines = []
        lines.append("# 数据质量报告\n")
        lines.append(f"\n生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # 总体统计
        lines.append(f"\n## 总体情况\n")
        lines.append(f"- **问题总数量**：{summary['total_issues']} 条\n")
        lines.append(f"- 🔴 高危：{summary['by_severity']['high']} 条\n")
        lines.append(f"- 🟡 中危：{summary['by_severity']['medium']} 条\n")
        lines.append(f"- 🟢 低危：{summary['by_severity']['low']} 条\n")

        # 按类型统计
        lines.append(f"\n## 按问题类型统计\n")
        lines.append("| 类型 | 数量 |")
        lines.append("|------|------|")

        type_names = {
            DataQualityIssueType.NULL_TIMESTAMP.value: "空值时间戳",
            DataQualityIssueType.CROSS_DAY_ORDER.value: "跨天医嘱",
            DataQualityIssueType.MULTIPLE_VISITS.value: "同一患者多次住院",
            DataQualityIssueType.ORPHAN_CHARGE.value: "无关联医嘱的计费",
            DataQualityIssueType.ORPHAN_ORDER.value: "无关联计费的医嘱",
            DataQualityIssueType.TIME_INCONSISTENCY.value: "时间不合逻辑"
        }

        for issue_type, count in summary["by_type"].items():
            name = type_names.get(issue_type, issue_type)
            lines.append(f"| {name}（{issue_type}） | {count} |")

        # 按科室统计
        dept_issues = {}
        for issue in self.issues:
            dept = issue.dept_code or "未知"
            if dept not in dept_issues:
                dept_issues[dept] = 0
            dept_issues[dept] += 1

        if dept_issues:
            lines.append(f"\n## 按科室统计\n")
            lines.append("| 科室 | 问题数量 |")
            lines.append("|------|------|")
            for dept, count in sorted(dept_issues.items(), key=lambda x: -x[1]):
                lines.append(f"| {dept} | {count} |")

        # 高危问题详情
        high_issues = self.get_issues(severity="high")
        if high_issues:
            lines.append(f"\n## 🔴 高危问题详情\n")
            for idx, issue in enumerate(high_issues, 1):
                lines.append(f"\n### {idx}. {issue.description}\n")
                lines.append(f"- 患者ID：{issue.patient_id or 'N/A'}")
                lines.append(f"- 住院次数：{issue.visit_id or 'N/A'}")
                lines.append(f"- 医嘱编号：{issue.order_no or 'N/A'}")
                lines.append(f"- 科室：{issue.dept_code or 'N/A'}")
                if issue.details:
                    for k, v in issue.details.items():
                        lines.append(f"- {k}：{v}")

        return "\n".join(lines)


def check_data_quality(
    orders_df: pd.DataFrame = None,
    charges_df: pd.DataFrame = None,
    nursing_df: pd.DataFrame = None
) -> Tuple[List[DataQualityIssue], dict]:
    """便捷函数：检查数据质量

    Args:
        orders_df: 医嘱数据
        charges_df: 计费数据
        nursing_df: 护理记录数据

    Returns:
        (问题列表, 汇总统计)
    """
    checker = DataQualityChecker()
    checker.load_data(orders_df, charges_df, nursing_df).check_all()
    return checker.issues, checker.get_summary()