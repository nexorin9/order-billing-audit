"""
单元测试 - 检测引擎
测试检测逻辑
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
    ORDER_STATUS_ACTIVE, ORDER_STATUS_CANCELLED,
    CONFLICT_COLUMNS, create_empty_orders_df, create_empty_charges_df,
    create_empty_nursing_records_df
)
from detector import Detector
from rules import (
    CONFLICT_T1, CONFLICT_T2, CONFLICT_T3, CONFLICT_T4, CONFLICT_T5
)


class TestDetectorInit:
    """测试检测器初始化"""

    def test_detector_default_init(self):
        """测试默认初始化"""
        detector = Detector()
        assert detector.input_dir is not None
        assert len(detector.orders_df) == 0
        assert len(detector.charges_df) == 0
        assert len(detector.nursing_records_df) == 0
        assert len(detector._results) == 0

    def test_detector_custom_input_dir(self):
        """测试自定义输入目录"""
        detector = Detector(input_dir="/tmp/test_data")
        assert detector.input_dir == "/tmp/test_data"


class TestLoadData:
    """测试数据加载"""

    def test_load_data_from_csv(self):
        """测试从 CSV 加载数据"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        # 验证数据加载成功
        assert len(detector.orders_df) > 0, "医嘱数据应大于0"
        assert len(detector.charges_df) > 0, "计费数据应大于0"
        assert len(detector.nursing_records_df) > 0, "护理记录数据应大于0"

    def test_load_data_time_conversion(self):
        """测试时间列转换"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        # 验证时间列已转换为 datetime
        assert pd.api.types.is_datetime64_any_dtype(detector.orders_df["order_time"])
        assert pd.api.types.is_datetime64_any_dtype(detector.charges_df["charge_time"])
        assert pd.api.types.is_datetime64_any_dtype(detector.nursing_records_df["execute_time"])

    def test_load_data_chainable(self):
        """测试 load_data 支持链式调用"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        result = detector.load_data(data_dir)
        assert result is detector, "load_data 应返回 self 支持链式调用"


class TestDetectT1:
    """测试 T1: 计费时间 < 医嘱开立时间"""

    def test_detect_t1_finds_conflicts(self):
        """测试 T1 检出"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        # 记录初始结果数量
        initial_count = len(detector._results)

        # 运行 T1 检测
        t1_results = detector.detect_t1()

        # 验证 T1 矛盾被检出
        assert len(t1_results) > 0, "应检出 T1 矛盾"
        assert all(r.conflict_type == CONFLICT_T1 for r in t1_results)
        # 验证结果已累加到 _results
        assert len(detector._results) > initial_count

    def test_detect_t1_returns_list(self):
        """测试 detect_t1 返回类型"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        t1_results = detector.detect_t1()
        assert isinstance(t1_results, list)
        assert all(isinstance(r, ConflictRecord) for r in t1_results)


class TestDetectT2:
    """测试 T2: 计费时间 < 护理执行时间"""

    def test_detect_t2_finds_conflicts(self):
        """测试 T2 检出"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        initial_count = len(detector._results)
        t2_results = detector.detect_t2()

        assert len(t2_results) > 0, "应检出 T2 矛盾"
        assert all(r.conflict_type == CONFLICT_T2 for r in t2_results)
        assert len(detector._results) > initial_count

    def test_detect_t2_returns_list(self):
        """测试 detect_t2 返回类型"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        t2_results = detector.detect_t2()
        assert isinstance(t2_results, list)
        assert all(isinstance(r, ConflictRecord) for r in t2_results)


class TestDetectT3:
    """测试 T3: 医嘱取消后24h内仍有计费"""

    def test_detect_t3_finds_conflicts(self):
        """测试 T3 检出"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        initial_count = len(detector._results)
        t3_results = detector.detect_t3()

        assert len(t3_results) > 0, "应检出 T3 矛盾"
        assert all(r.conflict_type == CONFLICT_T3 for r in t3_results)
        assert len(detector._results) > initial_count

    def test_detect_t3_returns_list(self):
        """测试 detect_t3 返回类型"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        t3_results = detector.detect_t3()
        assert isinstance(t3_results, list)
        assert all(isinstance(r, ConflictRecord) for r in t3_results)


class TestDetectT4:
    """测试 T4: 同一患者同一项目24h内重复计费"""

    def test_detect_t4_finds_conflicts(self):
        """测试 T4 检出"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        initial_count = len(detector._results)
        t4_results = detector.detect_t4()

        assert len(t4_results) > 0, "应检出 T4 矛盾"
        assert all(r.conflict_type == CONFLICT_T4 for r in t4_results)
        assert len(detector._results) > initial_count

    def test_detect_t4_returns_list(self):
        """测试 detect_t4 返回类型"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        t4_results = detector.detect_t4()
        assert isinstance(t4_results, list)
        assert all(isinstance(r, ConflictRecord) for r in t4_results)


class TestDetectT5:
    """测试 T5: 计费项目与医嘱项目不一致"""

    def test_detect_t5_finds_conflicts(self):
        """测试 T5 检出"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        initial_count = len(detector._results)
        t5_results = detector.detect_t5()

        assert len(t5_results) > 0, "应检出 T5 矛盾"
        assert all(r.conflict_type == CONFLICT_T5 for r in t5_results)
        assert len(detector._results) > initial_count

    def test_detect_t5_returns_list(self):
        """测试 detect_t5 返回类型"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        t5_results = detector.detect_t5()
        assert isinstance(t5_results, list)
        assert all(isinstance(r, ConflictRecord) for r in t5_results)


class TestDetectAll:
    """测试 detect_all 全部检测"""

    def test_detect_all_returns_detector(self):
        """测试 detect_all 返回类型（支持链式）"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        result = detector.detect_all()
        assert result is detector, "detect_all 应返回 self 支持链式调用"

    def test_detect_all_finds_all_types(self):
        """测试 detect_all 检出所有类型"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        detector.detect_all()

        # 验证所有5种矛盾类型都被检出
        conflict_types = set(r.conflict_type for r in detector._results)
        assert CONFLICT_T1 in conflict_types, "应检出 T1 矛盾"
        assert CONFLICT_T2 in conflict_types, "应检出 T2 矛盾"
        assert CONFLICT_T3 in conflict_types, "应检出 T3 矛盾"
        assert CONFLICT_T4 in conflict_types, "应检出 T4 矛盾"
        assert CONFLICT_T5 in conflict_types, "应检出 T5 矛盾"

    def test_detect_all_accumulates_results(self):
        """测试 detect_all 累加结果"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        # 分别检测
        detector.detect_t1()
        detector.detect_t2()
        t1_t2_count = len(detector._results)

        # 全量检测
        detector2 = Detector()
        detector2.load_data(data_dir)
        detector2.detect_all()

        # 全量检测结果应比分类型检测更多或相等（因为包含所有类型）
        assert len(detector2._results) >= t1_t2_count


class TestGetResults:
    """测试 get_results 结果获取"""

    def test_get_results_returns_dataframe(self):
        """测试 get_results 返回 DataFrame"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        results = detector.get_results()
        assert isinstance(results, pd.DataFrame)
        assert len(results) > 0

    def test_get_results_empty_when_no_detection(self):
        """测试未检测时返回空 DataFrame"""
        detector = Detector()
        results = detector.get_results()
        assert isinstance(results, pd.DataFrame)
        assert len(results) == 0

    def test_get_results_filter_by_conflict_type(self):
        """测试按矛盾类型过滤"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        # 按 T1 过滤
        t1_results = detector.get_results(conflict_type=CONFLICT_T1)
        assert all(t1_results["conflict_type"] == CONFLICT_T1)

        # 按 T2 过滤
        t2_results = detector.get_results(conflict_type=CONFLICT_T2)
        assert all(t2_results["conflict_type"] == CONFLICT_T2)

    def test_get_results_filter_by_severity(self):
        """测试按可疑等级过滤"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        # 过滤高危
        high_results = detector.get_results(severity="high")
        assert all(high_results["severity"] == "high")

    def test_get_results_filter_by_dept(self):
        """测试按科室过滤"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        # 获取一个有矛盾的科室
        all_results = detector.get_results()
        if len(all_results) > 0 and "dept_code" in all_results.columns:
            dept = all_results["dept_code"].iloc[0]
            dept_results = detector.get_results(dept_code=dept)
            assert all(dept_results["dept_code"] == dept)

    def test_get_results_with_limit(self):
        """测试限制返回条数"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        limited_results = detector.get_results(limit=5)
        assert len(limited_results) <= 5


class TestGetSummary:
    """测试 get_summary 汇总统计"""

    def test_get_summary_returns_dict(self):
        """测试 get_summary 返回字典"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        summary = detector.get_summary()
        assert isinstance(summary, dict)

    def test_get_summary_contains_all_types(self):
        """测试汇总包含所有类型"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        summary = detector.get_summary()

        assert "T1" in summary
        assert "T2" in summary
        assert "T3" in summary
        assert "T4" in summary
        assert "T5" in summary
        assert "total" in summary

    def test_get_summary_counts(self):
        """测试汇总计数正确"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        summary = detector.get_summary()

        # 验证 total 等于各类型之和
        type_sum = sum(summary[t]["count"] for t in ["T1", "T2", "T3", "T4", "T5"])
        assert summary["total"] == type_sum

    def test_get_summary_severity_breakdown(self):
        """测试每种类型的严重等级分布"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        summary = detector.get_summary()

        for t in ["T1", "T2", "T3", "T4", "T5"]:
            type_data = summary[t]
            assert "count" in type_data
            assert "high" in type_data
            assert "medium" in type_data
            assert "low" in type_data
            # count 应等于 high + medium + low
            assert type_data["count"] == type_data["high"] + type_data["medium"] + type_data["low"]

    def test_get_summary_empty_when_no_detection(self):
        """测试未检测时汇总为空"""
        detector = Detector()
        summary = detector.get_summary()
        assert summary["total"] == 0


class TestAddMetadata:
    """测试 add_metadata 元数据附加"""

    def test_add_metadata_chainable(self):
        """测试 add_metadata 支持链式调用"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()

        result = detector.add_metadata()
        assert result is detector

    def test_add_metadata_enriches_results(self):
        """测试 add_metadata 丰富结果"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()
        detector.add_metadata()

        # 验证 _enriched 属性存在
        assert hasattr(detector, "_enriched")
        assert len(detector._enriched) > 0


class TestGetEnrichedResults:
    """测试 get_enriched_results 带元数据的结果"""

    def test_get_enriched_results_returns_dataframe(self):
        """测试返回 DataFrame"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()
        detector.add_metadata()

        enriched = detector.get_enriched_results()
        assert isinstance(enriched, pd.DataFrame)

    def test_get_enriched_results_filters(self):
        """测试过滤功能"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)
        detector.detect_all()
        detector.add_metadata()

        # 按类型过滤
        t1_enriched = detector.get_enriched_results(conflict_type=CONFLICT_T1)
        assert all(t1_enriched["conflict_type"] == CONFLICT_T1)


class TestGetDataInfo:
    """测试 get_data_info 数据信息"""

    def test_get_data_info_returns_dict(self):
        """测试返回字典"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        info = detector.get_data_info()
        assert isinstance(info, dict)

    def test_get_data_info_contains_counts(self):
        """测试包含数据条数"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        info = detector.get_data_info()

        assert "orders_count" in info
        assert "charges_count" in info
        assert "nursing_records_count" in info
        assert "conflicts_found" in info
        assert info["orders_count"] > 0
        assert info["charges_count"] > 0
        assert info["nursing_records_count"] > 0

    def test_get_data_info_contains_time_range(self):
        """测试包含时间范围"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = Detector()
        detector.load_data(data_dir)

        info = detector.get_data_info()

        assert "data_time_range" in info
        assert "orders" in info["data_time_range"]
        assert "charges" in info["data_time_range"]


class TestChainable:
    """测试链式调用"""

    def test_full_chain(self):
        """测试完整链式调用"""
        data_dir = os.path.join(os.path.dirname(__file__), '..', 'data')
        detector = (
            Detector()
            .load_data(data_dir)
            .detect_all()
            .add_metadata()
        )

        assert len(detector._results) > 0
        assert hasattr(detector, "_enriched")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
