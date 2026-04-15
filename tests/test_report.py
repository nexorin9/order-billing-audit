"""
单元测试 - 报告生成器
测试 ReportGenerator 类的所有功能
"""
import json
import os
import sys
import tempfile
from datetime import datetime

import pytest

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from report import ReportGenerator
from models import ConflictRecord, Severity


class TestReportGeneratorInit:
    """测试 ReportGenerator 初始化"""

    def test_init_empty(self):
        """测试空初始化"""
        rg = ReportGenerator()
        assert rg.conflicts == []
        assert rg.enriched_data == []

    def test_init_with_conflicts(self):
        """测试用矛盾记录初始化"""
        conflicts = [
            ConflictRecord(
                conflict_type="T1",
                description="计费时间早于医嘱时间",
                severity="high",
                patient_id="P001",
                visit_id="V001",
                order_no="O001",
                dept_code="D001"
            )
        ]
        rg = ReportGenerator(conflicts=conflicts)
        assert len(rg.conflicts) == 1
        assert rg.conflicts[0].conflict_type == "T1"

    def test_init_with_enriched_data(self):
        """测试用富化数据初始化"""
        enriched = [
            {
                "conflict_type": "T2",
                "description": "计费时间早于执行时间",
                "severity": "medium",
                "patient_id": "P002",
                "visit_id": "V001",
                "order_no": "O002",
                "dept_code": "D002",
                "dept_name": "外科",
                "doctor_code": "DOC001",
                "charge_time": datetime(2024, 1, 1, 10, 0, 0),
                "order_time": datetime(2024, 1, 1, 8, 0, 0),
                "execute_time": datetime(2024, 1, 1, 9, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        assert len(rg.enriched_data) == 1
        assert rg.enriched_data[0]["conflict_type"] == "T2"


class TestHelperMethods:
    """测试辅助方法"""

    def test_get_dept_name(self):
        """测试获取科室名称"""
        rg = ReportGenerator()
        assert rg._get_dept_name("D001") == "内科"
        assert rg._get_dept_name("D010") == "ICU"
        assert rg._get_dept_name("D999") == "D999"  # 未知科室返回原代码

    def test_get_severity_display(self):
        """测试获取可疑等级显示"""
        rg = ReportGenerator()
        assert "🔴" in rg._get_severity_display("high")
        assert "高危" in rg._get_severity_display("high")
        assert "🟡" in rg._get_severity_display("medium")
        assert "中危" in rg._get_severity_display("medium")
        assert "🟢" in rg._get_severity_display("low")
        assert "低危" in rg._get_severity_display("low")
        assert "⚪" in rg._get_severity_display("unknown")
        assert "未知" in rg._get_severity_display("unknown")

    def test_format_time(self):
        """测试时间格式化"""
        rg = ReportGenerator()
        # None
        assert rg._format_time(None) == "N/A"
        # datetime 对象
        dt = datetime(2024, 1, 15, 10, 30, 45)
        assert "2024-01-15" in rg._format_time(dt)
        assert "10:30:45" in rg._format_time(dt)
        # 字符串
        assert rg._format_time("2024-01-15 10:30:45") == "2024-01-15 10:30:45"
        # 字符串格式的时间（会被转换为完整格式）
        assert rg._format_time("2024-01-15") == "2024-01-15 00:00:00"


class TestGenerateLedger:
    """测试 generate_ledger() 方法"""

    def test_ledger_empty(self):
        """测试空数据生成 Ledger"""
        rg = ReportGenerator()
        ledger = rg.generate_ledger()
        assert "# 医嘱计费矛盾清单" in ledger
        assert "未发现矛盾记录" in ledger

    def test_ledger_with_conflicts(self):
        """测试用 ConflictRecord 生成 Ledger"""
        conflicts = [
            ConflictRecord(
                conflict_type="T1",
                description="计费时间早于医嘱时间",
                severity="high",
                patient_id="P001",
                visit_id="V001",
                order_no="O001",
                dept_code="D001",
                doctor_code="DOC001",
                charge_time=datetime(2024, 1, 1, 8, 0, 0),
                order_time=datetime(2024, 1, 1, 10, 0, 0)
            )
        ]
        rg = ReportGenerator(conflicts=conflicts)
        ledger = rg.generate_ledger()
        assert "# 医嘱计费矛盾清单" in ledger
        assert "T1" in ledger
        assert "P001" in ledger
        assert "🔴" in ledger
        assert "高危" in ledger

    def test_ledger_with_enriched_data(self):
        """测试用富化数据生成 Ledger"""
        enriched = [
            {
                "conflict_type": "T2",
                "description": "计费时间早于执行时间",
                "severity": "medium",
                "patient_id": "P002",
                "visit_id": "V001",
                "order_no": "O002",
                "dept_code": "D002",
                "dept_name": "外科",
                "doctor_code": "DOC002",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0),
                "order_time": datetime(2024, 1, 1, 10, 0, 0),
                "execute_time": datetime(2024, 1, 1, 9, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        ledger = rg.generate_ledger()
        assert "# 医嘱计费矛盾清单" in ledger
        assert "T2" in ledger
        assert "P002" in ledger
        assert "外科" in ledger

    def test_ledger_include_details_false(self):
        """测试不包含详情列"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "计费时间早于医嘱时间",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "dept_name": "内科",
                "doctor_code": "DOC001",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0),
                "order_time": datetime(2024, 1, 1, 10, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        ledger = rg.generate_ledger(include_details=False)
        # "医生" 列不应出现（完整单词）
        assert "| 医生 |" not in ledger
        # "计费时间" 列不应出现（完整列名）
        assert "| 计费时间 |" not in ledger

    def test_ledger_multiple_records(self):
        """测试多条记录"""
        enriched = [
            {
                "conflict_type": f"T{i}",
                "description": f"矛盾类型T{i}",
                "severity": "high" if i % 2 == 0 else "medium",
                "patient_id": f"P{i:03d}",
                "visit_id": f"V001",
                "order_no": f"O{i:03d}",
                "dept_code": f"D{(i % 5) + 1:03d}",
                "dept_name": f"科室{i}",
                "doctor_code": f"DOC{i:03d}",
                "charge_time": datetime(2024, 1, 1, 8 + i, 0, 0),
                "order_time": datetime(2024, 1, 1, 10 + i, 0, 0),
                "execute_time": datetime(2024, 1, 1, 9 + i, 0, 0)
            }
            for i in range(1, 6)
        ]
        rg = ReportGenerator(enriched_data=enriched)
        ledger = rg.generate_ledger()
        # 检查所有 5 条记录都存在
        for i in range(1, 6):
            assert f"P{i:03d}" in ledger

    def test_ledger_time_string_conversion(self):
        """测试时间字符串自动转换"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "计费时间早于医嘱时间",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "dept_name": "内科",
                "doctor_code": "DOC001",
                "charge_time": "2024-01-01 08:00:00",
                "order_time": "2024-01-01 10:00:00"
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        ledger = rg.generate_ledger()
        assert "2024-01-01" in ledger


class TestGenerateSummaryReport:
    """测试 generate_summary_report() 方法"""

    def test_summary_empty(self):
        """测试空数据生成汇总报告"""
        rg = ReportGenerator()
        summary = rg.generate_summary_report()
        assert "# 医嘱计费矛盾汇总统计" in summary
        assert "矛盾总数量" in summary

    def test_summary_with_data(self):
        """测试有数据时的汇总报告"""
        conflicts = [
            ConflictRecord(
                conflict_type="T1",
                description="计费时间早于医嘱时间",
                severity="high",
                patient_id="P001",
                visit_id="V001",
                order_no="O001",
                dept_code="D001"
            ),
            ConflictRecord(
                conflict_type="T2",
                description="计费时间早于执行时间",
                severity="medium",
                patient_id="P002",
                visit_id="V001",
                order_no="O002",
                dept_code="D002"
            )
        ]
        rg = ReportGenerator(conflicts=conflicts)
        summary = rg.generate_summary_report()
        assert "# 医嘱计费矛盾汇总统计" in summary
        assert "T1" in summary
        assert "T2" in summary

    def test_summary_with_external_summary(self):
        """测试使用外部汇总字典"""
        summary_dict = {
            "total": 10,
            "T1": {"count": 5, "high": 3, "medium": 2, "low": 0},
            "T2": {"count": 3, "high": 1, "medium": 1, "low": 1},
            "T3": {"count": 2, "high": 0, "medium": 1, "low": 1},
            "T4": {"count": 0, "high": 0, "medium": 0, "low": 0},
            "T5": {"count": 0, "high": 0, "medium": 0, "low": 0}
        }
        rg = ReportGenerator()
        summary = rg.generate_summary_report(summary=summary_dict)
        assert "10" in summary
        assert "T1" in summary
        assert "5" in summary

    def test_summary_calc_summary(self):
        """测试内部汇总计算"""
        conflicts = [
            ConflictRecord(
                conflict_type="T1",
                description="测试",
                severity="high",
                patient_id=f"P{i:03d}",
                visit_id="V001",
                order_no=f"O{i:03d}",
                dept_code="D001"
            )
            for i in range(5)
        ]
        rg = ReportGenerator(conflicts=conflicts)
        calc = rg._calc_summary()
        assert calc["total"] == 5
        assert calc["T1"]["count"] == 5
        assert calc["T1"]["high"] == 5


class TestGenerateDeptReport:
    """测试 generate_dept_report() 方法"""

    def test_dept_report_no_enriched_data(self):
        """测试无富化数据时"""
        rg = ReportGenerator()
        report = rg.generate_dept_report()
        assert "# 科室矛盾报告" in report
        assert "无详细数据" in report

    def test_dept_report_with_enriched_data(self):
        """测试有富化数据时的科室报告"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "测试",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "dept_name": "内科",
                "charge_time": datetime(2024, 1, 1, 10, 0, 0)
            },
            {
                "conflict_type": "T2",
                "description": "测试",
                "severity": "medium",
                "patient_id": "P002",
                "visit_id": "V001",
                "order_no": "O002",
                "dept_code": "D001",
                "dept_name": "内科",
                "charge_time": datetime(2024, 1, 1, 11, 0, 0)
            },
            {
                "conflict_type": "T1",
                "description": "测试",
                "severity": "high",
                "patient_id": "P003",
                "visit_id": "V001",
                "order_no": "O003",
                "dept_code": "D002",
                "dept_name": "外科",
                "charge_time": datetime(2024, 1, 1, 14, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        report = rg.generate_dept_report()
        assert "# 科室矛盾报告" in report
        assert "内科" in report
        assert "外科" in report
        assert "2" in report  # 内科 2 条


class TestGenerateTimeReport:
    """测试 generate_time_report() 方法"""

    def test_time_report_no_enriched_data(self):
        """测试无富化数据时"""
        rg = ReportGenerator()
        report = rg.generate_time_report()
        assert "# 时间段矛盾报告" in report
        assert "无详细数据" in report

    def test_time_report_with_enriched_data(self):
        """测试有富化数据时的时段报告"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "测试",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "dept_name": "内科",
                "charge_time": datetime(2024, 1, 1, 10, 0, 0),  # 白班
                "charge_hour": 10,
                "shift": "白班",
                "is_weekend": "工作日"
            },
            {
                "conflict_type": "T2",
                "description": "测试",
                "severity": "medium",
                "patient_id": "P002",
                "visit_id": "V001",
                "order_no": "O002",
                "dept_code": "D001",
                "dept_name": "内科",
                "charge_time": datetime(2024, 1, 1, 22, 0, 0),  # 夜班
                "charge_hour": 22,
                "shift": "夜班",
                "is_weekend": "工作日"
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        report = rg.generate_time_report()
        assert "# 时间段矛盾报告" in report
        assert "白班" in report
        assert "夜班" in report


class TestToCSV:
    """测试 to_csv() 方法"""

    def test_csv_empty(self):
        """测试空数据导出 CSV"""
        rg = ReportGenerator()
        csv_str = rg.to_csv()
        assert csv_str == ""

    def test_csv_with_enriched_data(self):
        """测试富化数据导出 CSV"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "计费时间早于医嘱时间",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0),
                "order_time": datetime(2024, 1, 1, 10, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        csv_str = rg.to_csv()
        assert "T1" in csv_str
        assert "P001" in csv_str
        assert "2024-01-01" in csv_str

    def test_csv_to_file(self):
        """测试导出到文件"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "测试",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            result = rg.to_csv(temp_path)
            assert result == temp_path
            assert os.path.exists(temp_path)
            with open(temp_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert "T1" in content
                assert "P001" in content
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)


class TestToJSON:
    """测试 to_json() 方法"""

    def test_json_empty(self):
        """测试空数据导出 JSON"""
        rg = ReportGenerator()
        json_str = rg.to_json()
        assert json_str == "{}"

    def test_json_with_enriched_data(self):
        """测试富化数据导出 JSON"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "计费时间早于医嘱时间",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0),
                "order_time": datetime(2024, 1, 1, 10, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        json_str = rg.to_json()
        data = json.loads(json_str)
        assert len(data) == 1
        assert data[0]["conflict_type"] == "T1"
        assert data[0]["patient_id"] == "P001"

    def test_json_to_file(self):
        """测试导出到文件"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "测试",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False, encoding='utf-8') as f:
            temp_path = f.name

        try:
            result = rg.to_json(temp_path)
            assert result == temp_path
            assert os.path.exists(temp_path)
            with open(temp_path, 'r', encoding='utf-8') as f:
                content = f.read()
                assert "T1" in content
                assert "P001" in content
        finally:
            if os.path.exists(temp_path):
                os.unlink(temp_path)

    def test_json_time_formatting(self):
        """测试 JSON 中时间格式化"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "测试",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0)
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)
        json_str = rg.to_json()
        # 时间应该被格式化为字符串
        assert "2024-01-01 08:00:00" in json_str


class TestSaveAllReports:
    """测试 save_all_reports() 方法"""

    def test_save_all_reports(self):
        """测试保存所有报告"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "计费时间早于医嘱时间",
                "severity": "high",
                "patient_id": "P001",
                "visit_id": "V001",
                "order_no": "O001",
                "dept_code": "D001",
                "dept_name": "内科",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0),
                "order_time": datetime(2024, 1, 1, 10, 0, 0),
                "shift": "白班",
                "is_weekend": "工作日"
            },
            {
                "conflict_type": "T2",
                "description": "计费时间早于执行时间",
                "severity": "medium",
                "patient_id": "P002",
                "visit_id": "V001",
                "order_no": "O002",
                "dept_code": "D002",
                "dept_name": "外科",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0),
                "order_time": datetime(2024, 1, 1, 10, 0, 0),
                "execute_time": datetime(2024, 1, 1, 9, 0, 0),
                "shift": "夜班",
                "is_weekend": "工作日"
            }
        ]
        rg = ReportGenerator(enriched_data=enriched)

        with tempfile.TemporaryDirectory() as tmpdir:
            saved = rg.save_all_reports(tmpdir)

            # 验证所有文件都存在
            assert "ledger" in saved
            assert "summary" in saved
            assert "dept_report" in saved
            assert "time_report" in saved
            assert "csv" in saved
            assert "json" in saved

            # 验证文件内容
            with open(saved["ledger"], 'r', encoding='utf-8') as f:
                ledger_content = f.read()
                assert "T1" in ledger_content
                assert "T2" in ledger_content

            with open(saved["csv"], 'r', encoding='utf-8') as f:
                csv_content = f.read()
                assert "T1" in csv_content

            with open(saved["json"], 'r', encoding='utf-8') as f:
                json_content = f.read()
                assert "T1" in json_content


class TestDepartmentGrouping:
    """测试按科室分组"""

    def test_dept_grouping_multiple_depts(self):
        """测试多科室分组"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": f"测试{i}",
                "severity": "high",
                "patient_id": f"P{i:03d}",
                "visit_id": "V001",
                "order_no": f"O{i:03d}",
                "dept_code": f"D{i:03d}",
                "dept_name": f"科室{i}",
                "charge_time": datetime(2024, 1, 1, 8 + i, 0, 0)
            }
            for i in range(1, 6)
        ]
        rg = ReportGenerator(enriched_data=enriched)
        report = rg.generate_dept_report()

        # 验证每个科室都出现
        for i in range(1, 6):
            assert f"科室{i}" in report

    def test_dept_grouping_sorted_by_count(self):
        """测试科室按数量排序"""
        enriched = [
            {
                "conflict_type": "T1",
                "description": "测试",
                "severity": "high",
                "patient_id": f"P{i:03d}",
                "visit_id": "V001",
                "order_no": f"O{i:03d}",
                "dept_code": "D001",
                "dept_name": "多量科室",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0)
            }
            for i in range(5)
        ] + [
            {
                "conflict_type": "T1",
                "description": "测试",
                "severity": "high",
                "patient_id": f"P{i:03d}",
                "visit_id": "V001",
                "order_no": f"O{i:03d}",
                "dept_code": "D002",
                "dept_name": "单量科室",
                "charge_time": datetime(2024, 1, 1, 8, 0, 0)
            }
            for i in range(5, 6)
        ]
        rg = ReportGenerator(enriched_data=enriched)
        report = rg.generate_dept_report()

        # 多量科室应该在前面
        multi_idx = report.find("多量科室")
        single_idx = report.find("单量科室")
        assert multi_idx < single_idx


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
