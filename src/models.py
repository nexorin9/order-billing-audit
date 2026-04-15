"""
数据模型定义 - 医嘱计费时空矛盾检测器
定义 orders、charges、nursing_records 三张表的数据模型
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
import pandas as pd


# ============== 枚举常量 ==============

class OrderStatus(str, Enum):
    """医嘱状态枚举"""
    ACTIVE = "active"                    # 有效医嘱
    CANCELLED = "cancelled"              # 已取消医嘱
    COMPLETED = "completed"              # 已完成医嘱
    SUSPENDED = "suspended"              # 暂停医嘱


class ChargeStatus(str, Enum):
    """计费状态枚举"""
    NORMAL = "normal"                     # 正常计费
    REVERSED = "reversed"                # 已冲销
    WAITING = "waiting"                 # 待计费


class NursingStatus(str, Enum):
    """护理执行状态枚举"""
    NOT_EXECUTED = "not_executed"        # 未执行
    EXECUTED = "executed"                # 已执行
    CANCELLED = "cancelled"             # 已取消执行


class ConflictType(str, Enum):
    """矛盾类型枚举（T开头表示矛盾类型）"""
    T1 = "T1"                            # 计费时间 < 医嘱开立时间
    T2 = "T2"                            # 计费时间 < 护理执行时间
    T3 = "T3"                            # 医嘱取消后24h内仍有计费
    T4 = "T4"                            # 同一患者同一项目24h内重复计费
    T5 = "T5"                            # 计费项目与医嘱项目不一致


class Severity(str, Enum):
    """可疑等级枚举"""
    HIGH = "high"                        # 高危
    MEDIUM = "medium"                    # 中危
    LOW = "low"                          # 低危


# ============== 状态常量 ==============

ORDER_STATUS_ACTIVE = OrderStatus.ACTIVE.value
ORDER_STATUS_CANCELLED = OrderStatus.CANCELLED.value
ORDER_STATUS_COMPLETED = OrderStatus.COMPLETED.value
ORDER_STATUS_SUSPENDED = OrderStatus.SUSPENDED.value

CHARGE_STATUS_NORMAL = ChargeStatus.NORMAL.value
CHARGE_STATUS_REVERSED = ChargeStatus.REVERSED.value
CHARGE_STATUS_WAITING = ChargeStatus.WAITING.value

NURSING_STATUS_NOT_EXECUTED = NursingStatus.NOT_EXECUTED.value
NURSING_STATUS_EXECUTED = NursingStatus.EXECUTED.value
NURSING_STATUS_CANCELLED = NursingStatus.CANCELLED.value


# ============== 数据模型 ==============

@dataclass
class Order:
    """医嘱模型"""
    patient_id: str           # 患者ID
    visit_id: str             # 住院/门诊次数ID
    order_no: str             # 医嘱编号
    item_code: str            # 项目编码
    item_name: str            # 项目名称
    order_time: datetime      # 医嘱开立时间
    dept_code: str            # 开立科室编码
    doctor_code: str          # 医生编码
    status: str = ORDER_STATUS_ACTIVE  # 医嘱状态

    def to_dict(self) -> dict:
        return {
            "patient_id": self.patient_id,
            "visit_id": self.visit_id,
            "order_no": self.order_no,
            "item_code": self.item_code,
            "item_name": self.item_name,
            "order_time": self.order_time,
            "dept_code": self.dept_code,
            "doctor_code": self.doctor_code,
            "status": self.status
        }


@dataclass
class Charge:
    """计费模型"""
    patient_id: str           # 患者ID
    visit_id: str             # 住院/门诊次数ID
    order_no: str             # 关联医嘱编号
    item_code: str            # 计费项目编码
    item_name: str            # 计费项目名称
    charge_time: datetime     # 计费时间
    dept_code: str            # 计费科室编码
    operator_code: str        # 操作员编码
    status: str = CHARGE_STATUS_NORMAL  # 计费状态

    def to_dict(self) -> dict:
        return {
            "patient_id": self.patient_id,
            "visit_id": self.visit_id,
            "order_no": self.order_no,
            "item_code": self.item_code,
            "item_name": self.item_name,
            "charge_time": self.charge_time,
            "dept_code": self.dept_code,
            "operator_code": self.operator_code,
            "status": self.status
        }


@dataclass
class NursingRecord:
    """护理执行记录模型"""
    patient_id: str           # 患者ID
    visit_id: str             # 住院/门诊次数ID
    order_no: str              # 关联医嘱编号
    item_code: str            # 项目编码
    item_name: str            # 项目名称
    execute_time: datetime    # 执行时间
    nurse_code: str           # 护士编码
    dept_code: str            # 执行科室编码
    status: str = NURSING_STATUS_EXECUTED  # 执行状态

    def to_dict(self) -> dict:
        return {
            "patient_id": self.patient_id,
            "visit_id": self.visit_id,
            "order_no": self.order_no,
            "item_code": self.item_code,
            "item_name": self.item_name,
            "execute_time": self.execute_time,
            "nurse_code": self.nurse_code,
            "dept_code": self.dept_code,
            "status": self.status
        }


@dataclass
class ConflictRecord:
    """矛盾记录模型（检测结果）"""
    conflict_type: str        # 矛盾类型（T1/T2/T3/T4/T5）
    description: str          # 矛盾描述
    severity: str             # 可疑等级（high/medium/low）
    patient_id: str           # 患者ID
    visit_id: str             # 住院/门诊次数ID
    order_no: str             # 关联医嘱编号
    dept_code: str            # 科室编码
    doctor_code: Optional[str] = None  # 医生编码
    charge_time: Optional[datetime] = None  # 计费时间
    order_time: Optional[datetime] = None  # 医嘱时间
    execute_time: Optional[datetime] = None  # 执行时间
    related_records: Optional[dict] = None  # 相关原始记录

    def to_dict(self) -> dict:
        return {
            "conflict_type": self.conflict_type,
            "description": self.description,
            "severity": self.severity,
            "patient_id": self.patient_id,
            "visit_id": self.visit_id,
            "order_no": self.order_no,
            "dept_code": self.dept_code,
            "doctor_code": self.doctor_code,
            "charge_time": self.charge_time,
            "order_time": self.order_time,
            "execute_time": self.execute_time,
            "related_records": self.related_records
        }


# ============== DataFrame Schema ==============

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

CONFLICT_COLUMNS = [
    "conflict_type", "description", "severity", "patient_id", "visit_id",
    "order_no", "dept_code", "doctor_code", "charge_time", "order_time",
    "execute_time"
]


def create_empty_orders_df() -> pd.DataFrame:
    """创建空医嘱DataFrame"""
    return pd.DataFrame(columns=ORDER_COLUMNS)


def create_empty_charges_df() -> pd.DataFrame:
    """创建空计费DataFrame"""
    return pd.DataFrame(columns=CHARGE_COLUMNS)


def create_empty_nursing_records_df() -> pd.DataFrame:
    """创建空护理记录DataFrame"""
    return pd.DataFrame(columns=NURSING_RECORD_COLUMNS)


def create_empty_conflicts_df() -> pd.DataFrame:
    """创建空矛盾记录DataFrame"""
    return pd.DataFrame(columns=CONFLICT_COLUMNS)
