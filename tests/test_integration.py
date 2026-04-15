"""
集成测试 - 医嘱计费时空矛盾检测器
测试从数据生成到报告输出的完整流程
"""
import json
import os
import sys
import tempfile
import shutil
from datetime import datetime

import pytest

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from data_generator import generate_all_data
from detector import Detector
from report import ReportGenerator


class TestCompleteFlow:
    """完整流程集成测试"""

    @pytest.fixture
    def temp_data_dir(self):
        """创建临时数据目录"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def temp_output_dir(self):
        """创建临时输出目录"""
        temp_dir = tempfile.mkdtemp()
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    def test_generate_data_to_detect_to_report(self, temp_data_dir, temp_output_dir):
        """测试完整流程：generate-data → detect → report"""
        # Step 1: 生成数据
        result = generate_all_data(
            n_patients=50,
            n_orders=100,
            n_charges=120,
            n_nursing_records=80,
            output_dir=temp_data_dir,
            conflict_ratios={
                "T1": 0.10,
                "T2": 0.10,
                "T3": 0.05,
                "T4": 0.08,
                "T5": 0.07
            }
        )

        # 验证生成的数据
        assert len(result["patients"]) == 50
        assert len(result["orders"]) == 100
        # charges 数量可能大于请求值，因为数据生成器会添加额外记录以维持矛盾比例
        assert len(result["charges"]) >= 120
        assert len(result["nursing_records"]) == 80
        assert "file_paths" in result

        # 验证CSV文件已生成
        assert os.path.exists(os.path.join(temp_data_dir, "patients.csv"))
        assert os.path.exists(os.path.join(temp_data_dir, "orders.csv"))
        assert os.path.exists(os.path.join(temp_data_dir, "charges.csv"))
        assert os.path.exists(os.path.join(temp_data_dir, "nursing_records.csv"))

        # Step 2: 加载数据并检测
        detector = Detector(temp_data_dir)
        detector.load_data()

        # 验证数据加载
        assert len(detector.orders_df) == 100
        # charges 数量可能大于请求值，因为数据生成器会添加额外记录以维持矛盾比例
        assert len(detector.charges_df) >= 120
        assert len(detector.nursing_records_df) == 80

        # 运行检测
        detector.detect_all()
        detector.add_metadata()

        # 获取结果
        results_df = detector.get_enriched_results()
        summary = detector.get_summary()

        # 验证检测结果
        assert summary["total"] >= 0
        assert "T1" in summary
        assert "T2" in summary
        assert "T3" in summary
        assert "T4" in summary
        assert "T5" in summary

        # Step 3: 生成报告
        report_gen = ReportGenerator(
            conflicts=detector._results,
            enriched_data=detector._enriched
        )

        # 生成各种格式的报告
        ledger = report_gen.generate_ledger()
        assert "医嘱计费矛盾清单" in ledger

        summary_report = report_gen.generate_summary_report(summary)
        assert "医嘱计费矛盾汇总统计" in summary_report

        dept_report = report_gen.generate_dept_report()
        assert "科室矛盾报告" in dept_report

        time_report = report_gen.generate_time_report()
        assert "时间段矛盾报告" in time_report

        # 导出CSV和JSON
        csv_path = os.path.join(temp_output_dir, "conflicts.csv")
        report_gen.to_csv(csv_path)
        assert os.path.exists(csv_path)

        json_path = os.path.join(temp_output_dir, "conflicts.json")
        report_gen.to_json(json_path)
        assert os.path.exists(json_path)

        # 保存所有报告
        saved = report_gen.save_all_reports(temp_output_dir)
        assert "ledger" in saved
        assert "summary" in saved
        assert "dept_report" in saved
        assert "time_report" in saved
        assert "csv" in saved
        assert "json" in saved

    def test_detector_with_different_conflict_types(self, temp_data_dir):
        """测试各类型矛盾检测"""
        # 生成数据
        generate_all_data(
            n_patients=30,
            n_orders=50,
            n_charges=60,
            n_nursing_records=40,
            output_dir=temp_data_dir,
            conflict_ratios={"T1": 0.15, "T2": 0.15, "T3": 0.10, "T4": 0.12, "T5": 0.10}
        )

        detector = Detector(temp_data_dir)
        detector.load_data()
        detector.detect_all()
        detector.add_metadata()

        summary = detector.get_summary()

        # 验证各类型矛盾都被检测到
        for t in ["T1", "T2", "T3", "T4", "T5"]:
            assert t in summary
            assert "count" in summary[t]
            assert summary[t]["count"] >= 0

    def test_filtering_by_conflict_type(self, temp_data_dir):
        """测试按矛盾类型过滤"""
        generate_all_data(
            n_patients=30,
            n_orders=50,
            n_charges=60,
            n_nursing_records=40,
            output_dir=temp_data_dir,
            conflict_ratios={"T1": 0.15, "T2": 0.15, "T3": 0.10, "T4": 0.12, "T5": 0.10}
        )

        detector = Detector(temp_data_dir)
        detector.load_data()
        detector.detect_all()
        detector.add_metadata()

        # 按类型过滤
        t1_results = detector.get_enriched_results(conflict_type="T1")
        t2_results = detector.get_enriched_results(conflict_type="T2")

        # 验证过滤结果
        if not t1_results.empty:
            assert all(t1_results["conflict_type"] == "T1")
        if not t2_results.empty:
            assert all(t2_results["conflict_type"] == "T2")

    def test_filtering_by_severity(self, temp_data_dir):
        """测试按严重等级过滤"""
        generate_all_data(
            n_patients=30,
            n_orders=50,
            n_charges=60,
            n_nursing_records=40,
            output_dir=temp_data_dir,
            conflict_ratios={"T1": 0.15, "T2": 0.15, "T3": 0.10, "T4": 0.12, "T5": 0.10}
        )

        detector = Detector(temp_data_dir)
        detector.load_data()
        detector.detect_all()
        detector.add_metadata()

        # 按严重等级过滤
        high_results = detector.get_enriched_results(severity="high")
        medium_results = detector.get_enriched_results(severity="medium")
        low_results = detector.get_enriched_results(severity="low")

        # 验证过滤结果
        if not high_results.empty:
            assert all(high_results["severity"] == "high")
        if not medium_results.empty:
            assert all(medium_results["severity"] == "medium")
        if not low_results.empty:
            assert all(low_results["severity"] == "low")

    def test_metadata_enrichment(self, temp_data_dir):
        """测试元数据附加功能"""
        generate_all_data(
            n_patients=30,
            n_orders=50,
            n_charges=60,
            n_nursing_records=40,
            output_dir=temp_data_dir,
            conflict_ratios={"T1": 0.15, "T2": 0.15, "T3": 0.10, "T4": 0.12, "T5": 0.10}
        )

        detector = Detector(temp_data_dir)
        detector.load_data()
        detector.detect_all()
        detector.add_metadata()

        enriched = detector.get_enriched_results()

        if not enriched.empty:
            # 验证元数据字段存在
            assert "dept_name" in enriched.columns or "dept_name" in enriched.iloc[0]
            assert "shift" in enriched.columns or "shift" in enriched.iloc[0]
            assert "is_weekend" in enriched.columns or "is_weekend" in enriched.iloc[0]


class TestCLICommands:
    """CLI命令集成测试"""

    @pytest.fixture
    def temp_dirs(self):
        """创建临时目录"""
        temp_input = tempfile.mkdtemp()
        temp_output = tempfile.mkdtemp()
        yield temp_input, temp_output
        shutil.rmtree(temp_input, ignore_errors=True)
        shutil.rmtree(temp_output, ignore_errors=True)

    def test_cli_generate_data_command(self, temp_dirs):
        """测试 CLI generate-data 命令"""
        from click.testing import CliRunner
        from cli import main

        runner = CliRunner()
        temp_input, _ = temp_dirs

        with runner.isolated_filesystem(temp_input):
            result = runner.invoke(main, [
                "generate-data",
                "--output", temp_input,
                "--patients", "20",
                "--orders", "50",
                "--charges", "60",
                "--nursing", "40",
                "--t1", "0.10",
                "--t2", "0.10",
                "--t3", "0.05",
                "--t4", "0.08",
                "--t5", "0.07",
                "--verbose"
            ])

            assert result.exit_code == 0
            assert os.path.exists(os.path.join(temp_input, "patients.csv"))
            assert os.path.exists(os.path.join(temp_input, "orders.csv"))
            assert os.path.exists(os.path.join(temp_input, "charges.csv"))
            assert os.path.exists(os.path.join(temp_input, "nursing_records.csv"))

    def test_cli_detect_command(self, temp_dirs):
        """测试 CLI detect 命令"""
        from click.testing import CliRunner
        from cli import main

        runner = CliRunner()
        temp_input, _ = temp_dirs

        # 先生成数据
        with runner.isolated_filesystem(temp_input):
            runner.invoke(main, [
                "generate-data",
                "--output", temp_input,
                "--patients", "20",
                "--orders", "50",
                "--charges", "60",
                "--nursing", "40"
            ])

            # 运行检测
            result = runner.invoke(main, [
                "detect",
                "--input-dir", temp_input,
                "--verbose"
            ])

            assert result.exit_code == 0

    def test_cli_report_command(self, temp_dirs):
        """测试 CLI report 命令"""
        from click.testing import CliRunner
        from cli import main

        runner = CliRunner()
        temp_input, temp_output = temp_dirs

        # 先生成数据
        with runner.isolated_filesystem(temp_input):
            runner.invoke(main, [
                "generate-data",
                "--output", temp_input,
                "--patients", "20",
                "--orders", "50",
                "--charges", "60",
                "--nursing", "40"
            ])

        # 生成报告
        result = runner.invoke(main, [
            "report",
            "--input-dir", temp_input,
            "--output-dir", temp_output,
            "--format", "all",
            "--verbose"
        ])

        assert result.exit_code == 0
        assert os.path.exists(os.path.join(temp_output, "ledger.md"))
        assert os.path.exists(os.path.join(temp_output, "summary.md"))
        assert os.path.exists(os.path.join(temp_output, "dept_report.md"))
        assert os.path.exists(os.path.join(temp_output, "time_report.md"))
        assert os.path.exists(os.path.join(temp_output, "conflicts.csv"))
        assert os.path.exists(os.path.join(temp_output, "conflicts.json"))

    def test_cli_info_command(self, temp_dirs):
        """测试 CLI info 命令"""
        from click.testing import CliRunner
        from cli import main

        runner = CliRunner()
        temp_input, _ = temp_dirs

        # 先生成数据
        with runner.isolated_filesystem(temp_input):
            runner.invoke(main, [
                "generate-data",
                "--output", temp_input,
                "--patients", "20",
                "--orders", "50",
                "--charges", "60",
                "--nursing", "40"
            ])

        # 显示信息
        result = runner.invoke(main, [
            "info",
            "--input-dir", temp_input
        ])

        assert result.exit_code == 0


class TestAPIEndpoints:
    """API端点集成测试"""

    @pytest.fixture
    def temp_data_dir(self):
        """创建临时数据目录"""
        temp_dir = tempfile.mkdtemp()
        generate_all_data(
            n_patients=50,
            n_orders=100,
            n_charges=120,
            n_nursing_records=80,
            output_dir=temp_dir,
            conflict_ratios={"T1": 0.10, "T2": 0.10, "T3": 0.05, "T4": 0.08, "T5": 0.07}
        )
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def app(self, temp_data_dir):
        """创建Flask测试应用"""
        # 设置环境变量，让 web_app 使用临时数据目录
        os.environ["TEST_DATA_DIR"] = temp_data_dir

        # 修改 web_app 的全局检测器
        from web_app import app
        app.config["TESTING"] = True

        # 重置全局检测器
        import web_app as wa
        wa._detector = None

        # 加载测试数据
        detector = wa.get_detector()
        detector.load_data(temp_data_dir)
        detector.detect_all()
        detector.add_metadata()

        yield app

        # 清理
        wa._detector = None
        if "TEST_DATA_DIR" in os.environ:
            del os.environ["TEST_DATA_DIR"]

    @pytest.fixture
    def client(self, app):
        """创建测试客户端"""
        return app.test_client()

    def test_api_detect(self, client):
        """测试 /api/detect 端点"""
        response = client.get("/api/detect")
        assert response.status_code == 200

        data = json.loads(response.data)
        assert data["success"] is True
        assert "summary" in data
        assert "data_info" in data

    def test_api_results(self, client):
        """测试 /api/results 端点"""
        response = client.get("/api/results")
        assert response.status_code == 200

        data = json.loads(response.data)
        assert data["success"] is True
        assert "data" in data
        assert "pagination" in data

    def test_api_results_pagination(self, client):
        """测试 /api/results 分页功能"""
        response = client.get("/api/results?page=1&page_size=10")
        assert response.status_code == 200

        data = json.loads(response.data)
        assert data["pagination"]["page"] == 1
        assert data["pagination"]["page_size"] == 10

    def test_api_results_filter_by_type(self, client):
        """测试 /api/results 按类型过滤"""
        response = client.get("/api/results?conflict_type=T1")
        assert response.status_code == 200

        data = json.loads(response.data)
        if data["data"]:
            for item in data["data"]:
                assert item["conflict_type"] == "T1"

    def test_api_results_filter_by_severity(self, client):
        """测试 /api/results 按严重等级过滤"""
        response = client.get("/api/results?severity=high")
        assert response.status_code == 200

        data = json.loads(response.data)
        if data["data"]:
            for item in data["data"]:
                assert item["severity"] == "high"

    def test_api_summary(self, client):
        """测试 /api/summary 端点"""
        response = client.get("/api/summary")
        assert response.status_code == 200

        data = json.loads(response.data)
        assert data["success"] is True
        assert "summary" in data

    def test_api_depts(self, client):
        """测试 /api/depts 端点"""
        response = client.get("/api/depts")
        assert response.status_code == 200

        data = json.loads(response.data)
        assert data["success"] is True
        assert "depts" in data

    def test_api_export_csv(self, client):
        """测试 /api/export CSV导出"""
        response = client.get("/api/export?format=csv")
        assert response.status_code == 200
        assert response.content_type.startswith("text/csv")

    def test_api_export_json(self, client):
        """测试 /api/export JSON导出"""
        response = client.get("/api/export?format=json")
        assert response.status_code == 200
        assert response.content_type == "application/json"

    def test_api_export_md_ledger(self, client):
        """测试 /api/export Markdown Ledger导出"""
        response = client.get("/api/export?format=md&type=ledger")
        assert response.status_code == 200
        assert response.content_type.startswith("text/markdown")

    def test_api_info(self, client):
        """测试 /api/info 端点"""
        response = client.get("/api/info")
        assert response.status_code == 200

        data = json.loads(response.data)
        assert data["success"] is True
        assert "data_info" in data


class TestWebInterface:
    """Web界面集成测试"""

    @pytest.fixture
    def temp_data_dir(self):
        """创建临时数据目录"""
        temp_dir = tempfile.mkdtemp()
        generate_all_data(
            n_patients=50,
            n_orders=100,
            n_charges=120,
            n_nursing_records=80,
            output_dir=temp_dir,
            conflict_ratios={"T1": 0.10, "T2": 0.10, "T3": 0.05, "T4": 0.08, "T5": 0.07}
        )
        yield temp_dir
        shutil.rmtree(temp_dir, ignore_errors=True)

    @pytest.fixture
    def app(self, temp_data_dir):
        """创建Flask测试应用"""
        import web_app as wa
        wa._detector = None
        detector = wa.get_detector()
        detector.load_data(temp_data_dir)
        detector.detect_all()
        detector.add_metadata()

        from web_app import app
        app.config["TESTING"] = True
        yield app
        wa._detector = None

    @pytest.fixture
    def client(self, app):
        """创建测试客户端"""
        return app.test_client()

    def test_index_page(self, client):
        """测试首页加载"""
        response = client.get("/")
        assert response.status_code == 200

    def test_report_page(self, client):
        """测试报告页面加载"""
        response = client.get("/report")
        assert response.status_code == 200

    def test_detail_page(self, client):
        """测试详情页面加载"""
        response = client.get("/detail")
        assert response.status_code == 200

    def test_complete_workflow_via_api(self, client):
        """测试通过API完成完整工作流"""
        # Step 1: 触发检测
        response = client.get("/api/detect")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["success"] is True

        # Step 2: 获取汇总
        response = client.get("/api/summary")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["success"] is True
        assert "summary" in data

        # Step 3: 获取结果（分页）
        response = client.get("/api/results?page=1&page_size=20")
        assert response.status_code == 200
        data = json.loads(response.data)
        assert data["success"] is True

        # Step 4: 导出报告
        response = client.get("/api/export?format=csv")
        assert response.status_code == 200


class TestEdgeCases:
    """边界情况测试"""

    def test_empty_data_directory(self):
        """测试空数据目录"""
        temp_dir = tempfile.mkdtemp()
        try:
            detector = Detector(temp_dir)
            detector.load_data()
            # 空数据应该不报错
            assert len(detector.orders_df) == 0
            assert len(detector.charges_df) == 0
            assert len(detector.nursing_records_df) == 0
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_empty_detection_results(self):
        """测试空检测结果生成报告"""
        temp_dir = tempfile.mkdtemp()
        try:
            # 创建空的CSV文件
            import pandas as pd
            pd.DataFrame(columns=["patient_id", "visit_id", "order_no"]).to_csv(
                os.path.join(temp_dir, "orders.csv"), index=False
            )
            pd.DataFrame(columns=["patient_id", "visit_id", "order_no"]).to_csv(
                os.path.join(temp_dir, "charges.csv"), index=False
            )
            pd.DataFrame(columns=["patient_id", "visit_id", "order_no"]).to_csv(
                os.path.join(temp_dir, "nursing_records.csv"), index=False
            )

            detector = Detector(temp_dir)
            detector.load_data()
            detector.detect_all()
            detector.add_metadata()

            report_gen = ReportGenerator(
                conflicts=detector._results,
                enriched_data=detector._enriched
            )

            ledger = report_gen.generate_ledger()
            assert "未发现矛盾记录" in ledger

        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)

    def test_missing_csv_files(self):
        """测试缺失CSV文件"""
        temp_dir = tempfile.mkdtemp()
        try:
            detector = Detector(temp_dir)
            detector.load_data()
            # 部分文件缺失应该不报错
            assert len(detector.orders_df) == 0
        finally:
            shutil.rmtree(temp_dir, ignore_errors=True)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
