"""
单元测试 - 数据模型
测试 Order、Charge、NursingRecord 模型及枚举常量
"""
import pytest
from datetime import datetime
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from models import (
    Order, Charge, NursingRecord, ConflictRecord,
    OrderStatus, ChargeStatus, NursingStatus, ConflictType, Severity,
    ORDER_STATUS_ACTIVE, ORDER_STATUS_CANCELLED, ORDER_STATUS_COMPLETED, ORDER_STATUS_SUSPENDED,
    CHARGE_STATUS_NORMAL, CHARGE_STATUS_REVERSED, CHARGE_STATUS_WAITING,
    NURSING_STATUS_NOT_EXECUTED, NURSING_STATUS_EXECUTED, NURSING_STATUS_CANCELLED,
    ORDER_COLUMNS, CHARGE_COLUMNS, NURSING_RECORD_COLUMNS, CONFLICT_COLUMNS,
    create_empty_orders_df, create_empty_charges_df,
    create_empty_nursing_records_df, create_empty_conflicts_df
)


class TestOrderStatus:
    """测试 OrderStatus 枚举"""

    def test_active_value(self):
        assert OrderStatus.ACTIVE.value == "active"

    def test_cancelled_value(self):
        assert OrderStatus.CANCELLED.value == "cancelled"

    def test_completed_value(self):
        assert OrderStatus.COMPLETED.value == "completed"

    def test_suspended_value(self):
        assert OrderStatus.SUSPENDED.value == "suspended"

    def test_is_string_enum(self):
        assert isinstance(OrderStatus.ACTIVE, str)
        assert OrderStatus.ACTIVE == "active"


class TestChargeStatus:
    """测试 ChargeStatus 枚举"""

    def test_normal_value(self):
        assert ChargeStatus.NORMAL.value == "normal"

    def test_reversed_value(self):
        assert ChargeStatus.REVERSED.value == "reversed"

    def test_waiting_value(self):
        assert ChargeStatus.WAITING.value == "waiting"

    def test_is_string_enum(self):
        assert isinstance(ChargeStatus.NORMAL, str)


class TestNursingStatus:
    """测试 NursingStatus 枚举"""

    def test_not_executed_value(self):
        assert NursingStatus.NOT_EXECUTED.value == "not_executed"

    def test_executed_value(self):
        assert NursingStatus.EXECUTED.value == "executed"

    def test_cancelled_value(self):
        assert NursingStatus.CANCELLED.value == "cancelled"


class TestConflictType:
    """测试 ConflictType 枚举"""

    def test_t1_value(self):
        assert ConflictType.T1.value == "T1"

    def test_t2_value(self):
        assert ConflictType.T2.value == "T2"

    def test_t3_value(self):
        assert ConflictType.T3.value == "T3"

    def test_t4_value(self):
        assert ConflictType.T4.value == "T4"

    def test_t5_value(self):
        assert ConflictType.T5.value == "T5"


class TestSeverity:
    """测试 Severity 枚举"""

    def test_high_value(self):
        assert Severity.HIGH.value == "high"

    def test_medium_value(self):
        assert Severity.MEDIUM.value == "medium"

    def test_low_value(self):
        assert Severity.LOW.value == "low"


class TestStatusConstants:
    """测试状态常量"""

    def test_order_status_constants(self):
        assert ORDER_STATUS_ACTIVE == "active"
        assert ORDER_STATUS_CANCELLED == "cancelled"
        assert ORDER_STATUS_COMPLETED == "completed"
        assert ORDER_STATUS_SUSPENDED == "suspended"

    def test_charge_status_constants(self):
        assert CHARGE_STATUS_NORMAL == "normal"
        assert CHARGE_STATUS_REVERSED == "reversed"
        assert CHARGE_STATUS_WAITING == "waiting"

    def test_nursing_status_constants(self):
        assert NURSING_STATUS_NOT_EXECUTED == "not_executed"
        assert NURSING_STATUS_EXECUTED == "executed"
        assert NURSING_STATUS_CANCELLED == "cancelled"


class TestOrderModel:
    """测试 Order 模型"""

    def test_create_order_with_defaults(self):
        order = Order(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            order_time=datetime(2026, 4, 1, 9, 0, 0),
            dept_code="D001",
            doctor_code="DOC001"
        )
        assert order.patient_id == "P001"
        assert order.visit_id == "V001"
        assert order.order_no == "O001"
        assert order.item_code == "C001"
        assert order.item_name == "血常规"
        assert order.order_time == datetime(2026, 4, 1, 9, 0, 0)
        assert order.dept_code == "D001"
        assert order.doctor_code == "DOC001"
        assert order.status == ORDER_STATUS_ACTIVE  # 默认值

    def test_create_order_with_custom_status(self):
        order = Order(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            order_time=datetime(2026, 4, 1, 9, 0, 0),
            dept_code="D001",
            doctor_code="DOC001",
            status=ORDER_STATUS_CANCELLED
        )
        assert order.status == ORDER_STATUS_CANCELLED

    def test_order_to_dict(self):
        order = Order(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            order_time=datetime(2026, 4, 1, 9, 0, 0),
            dept_code="D001",
            doctor_code="DOC001",
            status=ORDER_STATUS_ACTIVE
        )
        d = order.to_dict()
        assert d["patient_id"] == "P001"
        assert d["visit_id"] == "V001"
        assert d["order_no"] == "O001"
        assert d["item_code"] == "C001"
        assert d["item_name"] == "血常规"
        assert d["order_time"] == datetime(2026, 4, 1, 9, 0, 0)
        assert d["dept_code"] == "D001"
        assert d["doctor_code"] == "DOC001"
        assert d["status"] == ORDER_STATUS_ACTIVE


class TestChargeModel:
    """测试 Charge 模型"""

    def test_create_charge_with_defaults(self):
        charge = Charge(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            charge_time=datetime(2026, 4, 1, 10, 0, 0),
            dept_code="D001",
            operator_code="OP001"
        )
        assert charge.patient_id == "P001"
        assert charge.visit_id == "V001"
        assert charge.order_no == "O001"
        assert charge.item_code == "C001"
        assert charge.item_name == "血常规"
        assert charge.charge_time == datetime(2026, 4, 1, 10, 0, 0)
        assert charge.dept_code == "D001"
        assert charge.operator_code == "OP001"
        assert charge.status == CHARGE_STATUS_NORMAL  # 默认值

    def test_create_charge_with_custom_status(self):
        charge = Charge(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            charge_time=datetime(2026, 4, 1, 10, 0, 0),
            dept_code="D001",
            operator_code="OP001",
            status=CHARGE_STATUS_REVERSED
        )
        assert charge.status == CHARGE_STATUS_REVERSED

    def test_charge_to_dict(self):
        charge = Charge(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            charge_time=datetime(2026, 4, 1, 10, 0, 0),
            dept_code="D001",
            operator_code="OP001",
            status=CHARGE_STATUS_NORMAL
        )
        d = charge.to_dict()
        assert d["patient_id"] == "P001"
        assert d["visit_id"] == "V001"
        assert d["order_no"] == "O001"
        assert d["item_code"] == "C001"
        assert d["item_name"] == "血常规"
        assert d["charge_time"] == datetime(2026, 4, 1, 10, 0, 0)
        assert d["dept_code"] == "D001"
        assert d["operator_code"] == "OP001"
        assert d["status"] == CHARGE_STATUS_NORMAL


class TestNursingRecordModel:
    """测试 NursingRecord 模型"""

    def test_create_nursing_record_with_defaults(self):
        record = NursingRecord(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            execute_time=datetime(2026, 4, 1, 9, 30, 0),
            nurse_code="N001",
            dept_code="D001"
        )
        assert record.patient_id == "P001"
        assert record.visit_id == "V001"
        assert record.order_no == "O001"
        assert record.item_code == "C001"
        assert record.item_name == "血常规"
        assert record.execute_time == datetime(2026, 4, 1, 9, 30, 0)
        assert record.nurse_code == "N001"
        assert record.dept_code == "D001"
        assert record.status == NURSING_STATUS_EXECUTED  # 默认值

    def test_create_nursing_record_with_custom_status(self):
        record = NursingRecord(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            execute_time=datetime(2026, 4, 1, 9, 30, 0),
            nurse_code="N001",
            dept_code="D001",
            status=NURSING_STATUS_NOT_EXECUTED
        )
        assert record.status == NURSING_STATUS_NOT_EXECUTED

    def test_nursing_record_to_dict(self):
        record = NursingRecord(
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            item_code="C001",
            item_name="血常规",
            execute_time=datetime(2026, 4, 1, 9, 30, 0),
            nurse_code="N001",
            dept_code="D001",
            status=NURSING_STATUS_EXECUTED
        )
        d = record.to_dict()
        assert d["patient_id"] == "P001"
        assert d["visit_id"] == "V001"
        assert d["order_no"] == "O001"
        assert d["item_code"] == "C001"
        assert d["item_name"] == "血常规"
        assert d["execute_time"] == datetime(2026, 4, 1, 9, 30, 0)
        assert d["nurse_code"] == "N001"
        assert d["dept_code"] == "D001"
        assert d["status"] == NURSING_STATUS_EXECUTED


class TestConflictRecordModel:
    """测试 ConflictRecord 模型"""

    def test_create_conflict_record_required_fields(self):
        conflict = ConflictRecord(
            conflict_type="T1",
            description="计费时间早于医嘱时间",
            severity="high",
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            dept_code="D001"
        )
        assert conflict.conflict_type == "T1"
        assert conflict.description == "计费时间早于医嘱时间"
        assert conflict.severity == "high"
        assert conflict.patient_id == "P001"
        assert conflict.visit_id == "V001"
        assert conflict.order_no == "O001"
        assert conflict.dept_code == "D001"
        assert conflict.doctor_code is None
        assert conflict.charge_time is None

    def test_create_conflict_record_all_fields(self):
        conflict = ConflictRecord(
            conflict_type="T1",
            description="计费时间早于医嘱时间",
            severity="high",
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            dept_code="D001",
            doctor_code="DOC001",
            charge_time=datetime(2026, 4, 1, 8, 0, 0),
            order_time=datetime(2026, 4, 1, 9, 0, 0),
            execute_time=datetime(2026, 4, 1, 9, 30, 0),
            related_records={"order": {}, "charge": {}}
        )
        assert conflict.doctor_code == "DOC001"
        assert conflict.charge_time == datetime(2026, 4, 1, 8, 0, 0)
        assert conflict.order_time == datetime(2026, 4, 1, 9, 0, 0)
        assert conflict.execute_time == datetime(2026, 4, 1, 9, 30, 0)
        assert conflict.related_records == {"order": {}, "charge": {}}

    def test_conflict_record_to_dict(self):
        conflict = ConflictRecord(
            conflict_type="T2",
            description="计费时间早于执行时间",
            severity="medium",
            patient_id="P001",
            visit_id="V001",
            order_no="O001",
            dept_code="D001",
            doctor_code="DOC001"
        )
        d = conflict.to_dict()
        assert d["conflict_type"] == "T2"
        assert d["description"] == "计费时间早于执行时间"
        assert d["severity"] == "medium"
        assert d["patient_id"] == "P001"
        assert d["visit_id"] == "V001"
        assert d["order_no"] == "O001"
        assert d["dept_code"] == "D001"
        assert d["doctor_code"] == "DOC001"


class TestColumnConstants:
    """测试列名常量"""

    def test_order_columns(self):
        expected = [
            "patient_id", "visit_id", "order_no", "item_code", "item_name",
            "order_time", "dept_code", "doctor_code", "status"
        ]
        assert ORDER_COLUMNS == expected

    def test_charge_columns(self):
        expected = [
            "patient_id", "visit_id", "order_no", "item_code", "item_name",
            "charge_time", "dept_code", "operator_code", "status"
        ]
        assert CHARGE_COLUMNS == expected

    def test_nursing_record_columns(self):
        expected = [
            "patient_id", "visit_id", "order_no", "item_code", "item_name",
            "execute_time", "nurse_code", "dept_code", "status"
        ]
        assert NURSING_RECORD_COLUMNS == expected

    def test_conflict_columns(self):
        expected = [
            "conflict_type", "description", "severity", "patient_id", "visit_id",
            "order_no", "dept_code", "doctor_code", "charge_time", "order_time",
            "execute_time"
        ]
        assert CONFLICT_COLUMNS == expected


class TestEmptyDataFrames:
    """测试空 DataFrame 创建函数"""

    def test_create_empty_orders_df(self):
        df = create_empty_orders_df()
        assert list(df.columns) == ORDER_COLUMNS
        assert len(df) == 0

    def test_create_empty_charges_df(self):
        df = create_empty_charges_df()
        assert list(df.columns) == CHARGE_COLUMNS
        assert len(df) == 0

    def test_create_empty_nursing_records_df(self):
        df = create_empty_nursing_records_df()
        assert list(df.columns) == NURSING_RECORD_COLUMNS
        assert len(df) == 0

    def test_create_empty_conflicts_df(self):
        df = create_empty_conflicts_df()
        assert list(df.columns) == CONFLICT_COLUMNS
        assert len(df) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
