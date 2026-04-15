"""
单元测试 - 规则引擎
测试5种矛盾规则及辅助函数
"""
import pytest
from datetime import datetime, timedelta
import sys
import os

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

import pandas as pd
from models import (
    ConflictRecord, ConflictType, Severity,
    ORDER_STATUS_CANCELLED, ORDER_STATUS_ACTIVE
)
from rules import (
    check_T1, check_T2, check_T3, check_T4, check_T5,
    get_rule_description, get_severity,
    get_all_conflicts, get_conflict_summary,
    CONFLICT_T1, CONFLICT_T2, CONFLICT_T3, CONFLICT_T4, CONFLICT_T5,
    RULE_DESCRIPTIONS, SEVERITY_MAP
)


class TestRuleDescriptions:
    """测试规则描述函数"""

    def test_get_rule_description_t1(self):
        desc = get_rule_description(CONFLICT_T1)
        assert desc == "计费时间早于医嘱开立时间"

    def test_get_rule_description_t2(self):
        desc = get_rule_description(CONFLICT_T2)
        assert desc == "计费时间早于护理执行时间"

    def test_get_rule_description_t3(self):
        desc = get_rule_description(CONFLICT_T3)
        assert desc == "医嘱取消后24小时内仍有计费记录"

    def test_get_rule_description_t4(self):
        desc = get_rule_description(CONFLICT_T4)
        assert desc == "同一患者同一项目24小时内重复计费"

    def test_get_rule_description_t5(self):
        desc = get_rule_description(CONFLICT_T5)
        assert desc == "计费项目与医嘱项目不一致"

    def test_get_rule_description_unknown(self):
        desc = get_rule_description("T99")
        assert desc == "未知矛盾类型"


class TestSeverityMapping:
    """测试可疑等级映射"""

    def test_get_severity_t1(self):
        sev = get_severity(CONFLICT_T1)
        assert sev == Severity.HIGH.value

    def test_get_severity_t2(self):
        sev = get_severity(CONFLICT_T2)
        assert sev == Severity.HIGH.value

    def test_get_severity_t3(self):
        sev = get_severity(CONFLICT_T3)
        assert sev == Severity.HIGH.value

    def test_get_severity_t4(self):
        sev = get_severity(CONFLICT_T4)
        assert sev == Severity.MEDIUM.value

    def test_get_severity_t5(self):
        sev = get_severity(CONFLICT_T5)
        assert sev == Severity.MEDIUM.value

    def test_get_severity_unknown(self):
        sev = get_severity("T99")
        assert sev == Severity.LOW.value


class TestCheckT1:
    """测试 T1: 计费时间 < 医嘱开立时间"""

    def test_charge_time_before_order_time(self):
        """计费时间早于医嘱时间应被检测"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 10, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),  # 早于医嘱时间
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T1(charges_df, orders_df)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == CONFLICT_T1
        assert conflicts[0].severity == Severity.HIGH.value

    def test_charge_time_after_order_time(self):
        """计费时间晚于医嘱时间应不被检测"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 10, 0, 0),  # 晚于医嘱时间
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T1(charges_df, orders_df)
        assert len(conflicts) == 0

    def test_t1_with_string_times(self):
        """时间列为字符串格式时应正确处理"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": "2026-04-01 10:00:00",
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": "2026-04-01 09:00:00",  # 早于医嘱时间
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T1(charges_df, orders_df)
        assert len(conflicts) == 1

    def test_t1_missing_order(self):
        """计费记录找不到对应医嘱时应忽略"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 10, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",  # 不存在的医嘱
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 8, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T1(charges_df, orders_df)
        assert len(conflicts) == 0

    def test_t1_empty_dataframes(self):
        """空 DataFrame 应返回空列表"""
        orders_df = pd.DataFrame(columns=["patient_id", "visit_id", "order_no", "item_code",
                                           "item_name", "order_time", "dept_code", "doctor_code", "status"])
        charges_df = pd.DataFrame(columns=["patient_id", "visit_id", "order_no", "item_code",
                                            "item_name", "charge_time", "dept_code", "operator_code", "status"])

        conflicts = check_T1(charges_df, orders_df)
        assert conflicts == []


class TestCheckT2:
    """测试 T2: 计费时间 < 护理执行时间"""

    def test_charge_time_before_execute_time(self):
        """计费时间早于护理执行时间应被检测"""
        nursing_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "execute_time": datetime(2026, 4, 1, 10, 0, 0),
                "nurse_code": "N001",
                "dept_code": "D001",
                "status": "executed"
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),  # 早于执行时间
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T2(charges_df, nursing_df)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == CONFLICT_T2
        assert conflicts[0].severity == Severity.HIGH.value

    def test_charge_time_after_execute_time(self):
        """计费时间晚于护理执行时间应不被检测"""
        nursing_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "execute_time": datetime(2026, 4, 1, 9, 0, 0),
                "nurse_code": "N001",
                "dept_code": "D001",
                "status": "executed"
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 10, 0, 0),  # 晚于执行时间
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T2(charges_df, nursing_df)
        assert len(conflicts) == 0

    def test_t2_no_nursing_record(self):
        """没有护理执行记录时不应检测"""
        nursing_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "execute_time": datetime(2026, 4, 1, 10, 0, 0),
                "nurse_code": "N001",
                "dept_code": "D001",
                "status": "executed"
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",  # 没有对应的护理记录
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T2(charges_df, nursing_df)
        assert len(conflicts) == 0

    def test_t2_multiple_nursing_records(self):
        """同一医嘱多条执行记录时取最早一条"""
        nursing_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "execute_time": datetime(2026, 4, 1, 11, 0, 0),  # 第二条
                "nurse_code": "N002",
                "dept_code": "D001",
                "status": "executed"
            },
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "execute_time": datetime(2026, 4, 1, 9, 0, 0),  # 最早一条
                "nurse_code": "N001",
                "dept_code": "D001",
                "status": "executed"
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 8, 0, 0),  # 早于最早执行时间
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T2(charges_df, nursing_df)
        assert len(conflicts) == 1


class TestCheckT3:
    """测试 T3: 医嘱取消后24h内仍有计费"""

    def test_charge_after_cancellation_within_24h(self):
        """取消后24小时内计费应被检测"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),  # 取消时间
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_CANCELLED
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 12, 0, 0),  # 取消后3小时计费
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T3(charges_df, orders_df)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == CONFLICT_T3
        assert conflicts[0].severity == Severity.HIGH.value

    def test_charge_after_cancellation_after_24h(self):
        """取消后超过24小时计费不应被检测"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),  # 取消时间
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_CANCELLED
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 2, 12, 0, 0),  # 取消后27小时计费
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T3(charges_df, orders_df)
        assert len(conflicts) == 0

    def test_charge_before_cancellation(self):
        """取消前计费不应被检测"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 12, 0, 0),  # 取消时间
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_CANCELLED
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),  # 取消前计费
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T3(charges_df, orders_df)
        assert len(conflicts) == 0

    def test_t3_active_order_no_charge(self):
        """有效医嘱的计费不应被检测为T3"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE  # 有效医嘱，不是取消
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 12, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T3(charges_df, orders_df)
        assert len(conflicts) == 0

    def test_t3_at_boundary_24h(self):
        """恰好24小时边界应不被检测（>24h才不算）"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_CANCELLED
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 2, 9, 0, 1),  # 24小时零1秒
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T3(charges_df, orders_df)
        assert len(conflicts) == 0


class TestCheckT4:
    """测试 T4: 同一患者同一项目24h内重复计费"""

    def test_duplicate_charge_within_24h(self):
        """24小时内重复计费应被检测"""
        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",
                "item_code": "C001",  # 同一项目
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 12, 0, 0),  # 3小时后重复计费
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T4(charges_df)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == CONFLICT_T4
        assert conflicts[0].severity == Severity.MEDIUM.value

    def test_no_duplicate_after_24h(self):
        """超过24小时的重复计费不应被检测"""
        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 2, 10, 0, 0),  # 25小时后
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T4(charges_df)
        assert len(conflicts) == 0

    def test_different_patients_same_item(self):
        """不同患者的相同项目不应被检测为T4"""
        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            {
                "patient_id": "P002",  # 不同患者
                "visit_id": "V001",
                "order_no": "O002",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 10, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T4(charges_df)
        assert len(conflicts) == 0

    def test_different_items_same_patient(self):
        """同一患者不同项目不应被检测为T4"""
        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",
                "item_code": "C002",  # 不同项目
                "item_name": "尿常规",
                "charge_time": datetime(2026, 4, 1, 10, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T4(charges_df)
        assert len(conflicts) == 0

    def test_t4_multiple_duplicates(self):
        """连续多次重复计费应被检测"""
        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 12, 0, 0),  # 3小时后
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O003",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 15, 0, 0),  # 再3小时后
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T4(charges_df)
        # 第二次对第一次(3h)，第三次对第一次(6h)，第三次对第二次(3h) = 3个矛盾
        assert len(conflicts) == 3

    def test_t4_single_charge(self):
        """单条计费记录不应被检测"""
        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T4(charges_df)
        assert len(conflicts) == 0


class TestCheckT5:
    """测试 T5: 计费项目与医嘱项目不一致"""

    def test_item_code_mismatch(self):
        """计费项目编码与医嘱不一致应被检测"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C002",  # 与医嘱不一致
                "item_name": "尿常规",
                "charge_time": datetime(2026, 4, 1, 10, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T5(charges_df, orders_df)
        assert len(conflicts) == 1
        assert conflicts[0].conflict_type == CONFLICT_T5
        assert conflicts[0].severity == Severity.MEDIUM.value

    def test_item_code_match(self):
        """计费项目编码与医嘱一致不应被检测"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",  # 与医嘱一致
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 10, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T5(charges_df, orders_df)
        assert len(conflicts) == 0

    def test_t5_no_matching_order(self):
        """没有对应医嘱的计费不应被检测"""
        orders_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE
            }
        ])

        charges_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",  # 没有对应的医嘱
                "item_code": "C002",
                "item_name": "尿常规",
                "charge_time": datetime(2026, 4, 1, 10, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = check_T5(charges_df, orders_df)
        assert len(conflicts) == 0


class TestGetAllConflicts:
    """测试 get_all_conflicts 综合检测"""

    def test_all_conflicts_detected(self):
        """应检测到所有类型的矛盾"""
        orders_df = pd.DataFrame([
            # 正常医嘱
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "order_time": datetime(2026, 4, 1, 10, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_ACTIVE
            },
            # 已取消医嘱
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",
                "item_code": "C002",
                "item_name": "尿常规",
                "order_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "doctor_code": "DOC001",
                "status": ORDER_STATUS_CANCELLED
            }
        ])

        nursing_df = pd.DataFrame([
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "execute_time": datetime(2026, 4, 1, 10, 0, 0),
                "nurse_code": "N001",
                "dept_code": "D001",
                "status": "executed"
            }
        ])

        charges_df = pd.DataFrame([
            # T1: 计费早于医嘱
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            # T2: 计费早于执行
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C001",
                "item_name": "血常规",
                "charge_time": datetime(2026, 4, 1, 8, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            # T3: 取消后计费
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O002",
                "item_code": "C002",
                "item_name": "尿常规",
                "charge_time": datetime(2026, 4, 1, 12, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            # T4: 重复计费
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O003",
                "item_code": "C003",
                "item_name": "肝功能",
                "charge_time": datetime(2026, 4, 1, 9, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O004",
                "item_code": "C003",
                "item_name": "肝功能",
                "charge_time": datetime(2026, 4, 1, 12, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            },
            # T5: 项目不一致
            {
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "item_code": "C999",
                "item_name": "不匹配项目",
                "charge_time": datetime(2026, 4, 1, 11, 0, 0),
                "dept_code": "D001",
                "operator_code": "OP001",
                "status": "normal"
            }
        ])

        conflicts = get_all_conflicts(charges_df, orders_df, nursing_df)
        # Verify all 5 conflict types are detected
        conflict_types = [c.conflict_type for c in conflicts]
        assert CONFLICT_T1 in conflict_types
        assert CONFLICT_T2 in conflict_types
        assert CONFLICT_T3 in conflict_types
        assert CONFLICT_T4 in conflict_types
        assert CONFLICT_T5 in conflict_types

        # Verify T1 detects charges before order time
        t1_conflicts = [c for c in conflicts if c.conflict_type == CONFLICT_T1]
        assert len(t1_conflicts) >= 1

        # Verify T2 detects charges before execute time
        t2_conflicts = [c for c in conflicts if c.conflict_type == CONFLICT_T2]
        assert len(t2_conflicts) >= 1

        # Verify T3 detects charges after cancelled order within 24h
        t3_conflicts = [c for c in conflicts if c.conflict_type == CONFLICT_T3]
        assert len(t3_conflicts) >= 1

        # Verify T4 detects duplicate charges within 24h
        t4_conflicts = [c for c in conflicts if c.conflict_type == CONFLICT_T4]
        assert len(t4_conflicts) >= 1

        # Verify T5 detects item code mismatch
        t5_conflicts = [c for c in conflicts if c.conflict_type == CONFLICT_T5]
        assert len(t5_conflicts) >= 1


class TestGetConflictSummary:
    """测试 get_conflict_summary 汇总统计"""

    def test_summary_counts(self):
        """汇总统计应正确计数"""
        conflicts = [
            ConflictRecord(
                conflict_type=CONFLICT_T1,
                description="T1",
                severity=Severity.HIGH.value,
                patient_id="P001",
                visit_id="V001",
                order_no="O001",
                dept_code="D001"
            ),
            ConflictRecord(
                conflict_type=CONFLICT_T1,
                description="T1",
                severity=Severity.HIGH.value,
                patient_id="P002",
                visit_id="V001",
                order_no="O002",
                dept_code="D001"
            ),
            ConflictRecord(
                conflict_type=CONFLICT_T4,
                description="T4",
                severity=Severity.MEDIUM.value,
                patient_id="P001",
                visit_id="V001",
                order_no="O003",
                dept_code="D002"
            )
        ]

        summary = get_conflict_summary(conflicts)

        assert summary["T1"]["count"] == 2
        assert summary["T1"]["high"] == 2
        assert summary["T4"]["count"] == 1
        assert summary["T4"]["medium"] == 1
        assert summary["total"] == 3

    def test_empty_summary(self):
        """空列表应返回零值"""
        summary = get_conflict_summary([])
        assert summary["total"] == 0
        for key in ["T1", "T2", "T3", "T4", "T5"]:
            assert summary[key]["count"] == 0


class TestConstants:
    """测试规则常量"""

    def test_conflict_type_constants(self):
        assert CONFLICT_T1 == "T1"
        assert CONFLICT_T2 == "T2"
        assert CONFLICT_T3 == "T3"
        assert CONFLICT_T4 == "T4"
        assert CONFLICT_T5 == "T5"

    def test_rule_descriptions_complete(self):
        assert len(RULE_DESCRIPTIONS) == 5
        assert "T1" in RULE_DESCRIPTIONS
        assert "T2" in RULE_DESCRIPTIONS
        assert "T3" in RULE_DESCRIPTIONS
        assert "T4" in RULE_DESCRIPTIONS
        assert "T5" in RULE_DESCRIPTIONS

    def test_severity_map_complete(self):
        assert len(SEVERITY_MAP) == 5
        assert SEVERITY_MAP.get(CONFLICT_T1) == Severity.HIGH.value
        assert SEVERITY_MAP.get(CONFLICT_T2) == Severity.HIGH.value
        assert SEVERITY_MAP.get(CONFLICT_T3) == Severity.HIGH.value
        assert SEVERITY_MAP.get(CONFLICT_T4) == Severity.MEDIUM.value
        assert SEVERITY_MAP.get(CONFLICT_T5) == Severity.MEDIUM.value


if __name__ == "__main__":
    pytest.main([__file__, "-v"])