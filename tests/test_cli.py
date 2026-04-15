"""
CLI 详细测试 - 医嘱计费时空矛盾检测器
"""
import os
import sys
import json
import tempfile
import shutil
import subprocess
from click.testing import CliRunner

# 添加 src 目录到路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from cli import main


class TestCLICommands:
    """测试 CLI 命令"""

    def setup_method(self):
        """每个测试方法前设置"""
        self.runner = CliRunner()
        self.temp_dir = tempfile.mkdtemp()
        self.data_dir = os.path.join(self.temp_dir, "data")
        self.output_dir = os.path.join(self.temp_dir, "output")
        os.makedirs(self.data_dir, exist_ok=True)
        os.makedirs(self.output_dir, exist_ok=True)

    def teardown_method(self):
        """每个测试方法后清理"""
        if os.path.exists(self.temp_dir):
            shutil.rmtree(self.temp_dir)

    def test_help_output(self):
        """测试 --help 输出"""
        result = self.runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        assert "医嘱计费时空矛盾检测器" in result.output
        assert "generate-data" in result.output
        assert "detect" in result.output
        assert "report" in result.output
        assert "serve" in result.output
        assert "info" in result.output

    def test_generate_data_help(self):
        """测试 generate-data --help"""
        result = self.runner.invoke(main, ["generate-data", "--help"])
        assert result.exit_code == 0
        assert "--output" in result.output or "-o" in result.output
        assert "--verbose" in result.output or "-v" in result.output
        assert "--patients" in result.output or "-p" in result.output
        assert "--orders" in result.output or "-n" in result.output

    def test_detect_help(self):
        """测试 detect --help"""
        result = self.runner.invoke(main, ["detect", "--help"])
        assert result.exit_code == 0
        assert "--input-dir" in result.output or "-i" in result.output
        assert "--dept-filter" in result.output or "-d" in result.output
        assert "--type-filter" in result.output or "-t" in result.output
        assert "--verbose" in result.output or "-v" in result.output
        assert "--output" in result.output or "-o" in result.output

    def test_report_help(self):
        """测试 report --help"""
        result = self.runner.invoke(main, ["report", "--help"])
        assert result.exit_code == 0
        assert "--input-dir" in result.output or "-i" in result.output
        assert "--output-dir" in result.output or "-o" in result.output
        assert "--format" in result.output or "-f" in result.output
        assert "--verbose" in result.output or "-v" in result.output

    def test_serve_help(self):
        """测试 serve --help"""
        result = self.runner.invoke(main, ["serve", "--help"])
        assert result.exit_code == 0
        assert "--host" in result.output or "-h" in result.output
        assert "--port" in result.output or "-p" in result.output
        assert "--debug" in result.output or "-d" in result.output

    def test_info_help(self):
        """测试 info --help"""
        result = self.runner.invoke(main, ["info", "--help"])
        assert result.exit_code == 0
        assert "--input-dir" in result.output or "-i" in result.output

    def test_generate_data_output_parameter(self):
        """测试 generate-data --output 参数"""
        result = self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "10",
            "--orders", "20",
            "--charges", "25",
            "--nursing", "15"
        ])
        assert result.exit_code == 0

        # 验证文件是否生成到指定目录
        expected_files = ["patients.csv", "orders.csv", "charges.csv", "nursing_records.csv"]
        for filename in expected_files:
            filepath = os.path.join(self.data_dir, filename)
            assert os.path.exists(filepath), f"文件 {filename} 未生成到指定输出目录"

    def test_generate_data_verbose(self):
        """测试 generate-data --verbose 参数"""
        result = self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "10",
            "--orders", "20",
            "--charges", "25",
            "--nursing", "15",
            "--verbose"
        ])
        assert result.exit_code == 0
        assert "数据生成" in result.output
        assert "输出目录" in result.output
        assert "患者数量" in result.output

    def test_detect_with_dept_filter(self):
        """测试 detect --dept-filter 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 使用科室过滤检测
        result = self.runner.invoke(main, [
            "detect",
            "--input-dir", self.data_dir,
            "--dept-filter", "D001"
        ])
        assert result.exit_code == 0
        assert "检测完成" in result.output

    def test_detect_with_type_filter(self):
        """测试 detect --type-filter 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 使用类型过滤检测
        result = self.runner.invoke(main, [
            "detect",
            "--input-dir", self.data_dir,
            "--type-filter", "T1"
        ])
        assert result.exit_code == 0
        assert "检测完成" in result.output

    def test_detect_with_verbose(self):
        """测试 detect --verbose 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 使用 verbose 模式检测
        result = self.runner.invoke(main, [
            "detect",
            "--input-dir", self.data_dir,
            "--verbose"
        ])
        assert result.exit_code == 0
        assert "矛盾检测" in result.output
        assert "已加载数据" in result.output
        assert "医嘱数量" in result.output
        assert "计费记录" in result.output
        assert "护理记录" in result.output
        assert "检测结果汇总" in result.output

    def test_detect_output_to_file(self):
        """测试 detect --output 参数（输出到文件）"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        output_file = os.path.join(self.temp_dir, "detection_result.json")

        # 检测并输出到文件
        result = self.runner.invoke(main, [
            "detect",
            "--input-dir", self.data_dir,
            "--output", output_file
        ])
        assert result.exit_code == 0
        assert os.path.exists(output_file), "检测结果未输出到文件"

        # 验证 JSON 格式
        with open(output_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert isinstance(data, list), "输出应该是 JSON 数组"

    def test_report_format_md_with_output(self):
        """测试 report --format md --output 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 生成 md 格式报告
        result = self.runner.invoke(main, [
            "report",
            "--input-dir", self.data_dir,
            "--output-dir", self.output_dir,
            "--format", "md"
        ])
        assert result.exit_code == 0

        # 验证报告文件是否生成
        expected_files = ["ledger.md", "summary.md", "dept_report.md", "time_report.md"]
        for filename in expected_files:
            filepath = os.path.join(self.output_dir, filename)
            assert os.path.exists(filepath), f"报告文件 {filename} 未生成"

    def test_report_verbose(self):
        """测试 report --verbose 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 生成报告（verbose 模式）
        result = self.runner.invoke(main, [
            "report",
            "--input-dir", self.data_dir,
            "--output-dir", self.output_dir,
            "--verbose"
        ])
        assert result.exit_code == 0
        assert "报告生成" in result.output
        assert "输入目录" in result.output
        assert "输出目录" in result.output
        assert "输出格式" in result.output

    def test_report_format_csv(self):
        """测试 report --format csv 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 生成 csv 格式报告
        result = self.runner.invoke(main, [
            "report",
            "--input-dir", self.data_dir,
            "--output-dir", self.output_dir,
            "--format", "csv"
        ])
        assert result.exit_code == 0

        # 验证 CSV 文件
        csv_file = os.path.join(self.output_dir, "conflicts.csv")
        assert os.path.exists(csv_file), "CSV 报告文件未生成"

    def test_report_format_json(self):
        """测试 report --format json 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 生成 json 格式报告
        result = self.runner.invoke(main, [
            "report",
            "--input-dir", self.data_dir,
            "--output-dir", self.output_dir,
            "--format", "json"
        ])
        assert result.exit_code == 0

        # 验证 JSON 文件
        json_file = os.path.join(self.output_dir, "conflicts.json")
        assert os.path.exists(json_file), "JSON 报告文件未生成"

        # 验证 JSON 格式
        with open(json_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            assert isinstance(data, list), "输出应该是 JSON 数组"

    def test_report_with_dept_filter(self):
        """测试 report --dept-filter 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 按科室过滤生成报告
        result = self.runner.invoke(main, [
            "report",
            "--input-dir", self.data_dir,
            "--output-dir", self.output_dir,
            "--format", "md",
            "--dept-filter", "D001"
        ])
        assert result.exit_code == 0

    def test_report_with_type_filter(self):
        """测试 report --type-filter 参数"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 按类型过滤生成报告
        result = self.runner.invoke(main, [
            "report",
            "--input-dir", self.data_dir,
            "--output-dir", self.output_dir,
            "--format", "md",
            "--type-filter", "T1"
        ])
        assert result.exit_code == 0

    def test_info_command(self):
        """测试 info 命令"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "20",
            "--orders", "50",
            "--charges", "60",
            "--nursing", "40"
        ])

        # 查看统计信息
        result = self.runner.invoke(main, [
            "info",
            "--input-dir", self.data_dir
        ])
        assert result.exit_code == 0
        assert "数据统计信息" in result.output
        assert "医嘱数量" in result.output
        assert "计费记录" in result.output
        assert "护理记录" in result.output

    def test_full_workflow(self):
        """测试完整工作流：generate-data -> detect -> report"""
        # 1. 生成数据
        result = self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "30",
            "--orders", "80",
            "--charges", "100",
            "--nursing", "60"
        ])
        assert result.exit_code == 0

        # 2. 运行检测
        result = self.runner.invoke(main, [
            "detect",
            "--input-dir", self.data_dir,
            "--verbose"
        ])
        assert result.exit_code == 0
        assert "检测完成" in result.output

        # 3. 生成报告
        result = self.runner.invoke(main, [
            "report",
            "--input-dir", self.data_dir,
            "--output-dir", self.output_dir,
            "--format", "all",
            "--verbose"
        ])
        assert result.exit_code == 0

        # 验证所有报告文件
        expected_files = [
            "ledger.md", "summary.md", "dept_report.md", "time_report.md",
            "conflicts.csv", "conflicts.json"
        ]
        for filename in expected_files:
            filepath = os.path.join(self.output_dir, filename)
            assert os.path.exists(filepath), f"报告文件 {filename} 未生成"

    def test_version_option(self):
        """测试 --version 选项"""
        result = self.runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "1.0.0" in result.output

    def test_empty_data_directory(self):
        """测试空数据目录"""
        # 不生成数据，直接检测
        result = self.runner.invoke(main, [
            "detect",
            "--input-dir", self.data_dir
        ])
        # 应该能运行但没有数据
        assert result.exit_code == 0

    def test_invalid_type_filter(self):
        """测试无效的类型过滤"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "10",
            "--orders", "20",
            "--charges", "25",
            "--nursing", "15"
        ])

        # 使用无效的类型过滤
        result = self.runner.invoke(main, [
            "detect",
            "--input-dir", self.data_dir,
            "--type-filter", "INVALID"
        ])
        # 应该仍能运行，但可能没有匹配结果
        assert result.exit_code == 0

    def test_combined_filters(self):
        """测试组合过滤"""
        # 先生成数据
        self.runner.invoke(main, [
            "generate-data",
            "--output", self.data_dir,
            "--patients", "30",
            "--orders", "80",
            "--charges", "100",
            "--nursing", "60"
        ])

        # 组合使用多个过滤器
        result = self.runner.invoke(main, [
            "detect",
            "--input-dir", self.data_dir,
            "--dept-filter", "D001",
            "--type-filter", "T1",
            "--severity", "high",
            "--verbose"
        ])
        assert result.exit_code == 0
        assert "检测完成" in result.output


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
