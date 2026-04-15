"""
CLI 界面 - 医嘱计费时空矛盾检测器
使用 Click 实现命令行界面
"""
import os
import sys
import json
import click

# 添加 src 目录到路径，以便导入模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_generator import generate_all_data
from detector import Detector
from report import ReportGenerator
from database import load_history, get_comparison, get_run_details, delete_run, get_db_path, init_db
from config import get_config, Config
from logger import get_logger, log_detection_start, log_detection_end, log_data_loaded, log_report_generated, log_error, DetectionTimer


@click.group()
@click.option(
    "--log-level",
    "-l",
    "log_level",
    type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]),
    default="INFO",
    help="日志级别（默认：INFO）"
)
@click.version_option(version="1.0.0")
def main(log_level):
    """医嘱计费时空矛盾检测器

    枚举并检测医嘱、计费、护理执行三个时间戳之间的矛盾模式，
    输出 Ledger 式可疑清单，供信息科和医务科核查整改。
    """
    # 初始化日志记录器
    logger = get_logger(log_level=log_level)
    logger.info("日志系统已初始化", extra={"log_level": log_level})


@main.command("generate-data")
@click.option(
    "--output",
    "-o",
    "output_dir",
    default=None,
    help="输出目录（默认：data/）"
)
@click.option(
    "--patients",
    "-p",
    "n_patients",
    default=100,
    help="患者数量（默认：100）"
)
@click.option(
    "--orders",
    "-n",
    "n_orders",
    default=500,
    help="医嘱数量（默认：500）"
)
@click.option(
    "--charges",
    "-c",
    "n_charges",
    default=600,
    help="计费记录数量（默认：600）"
)
@click.option(
    "--nursing",
    "-r",
    "n_nursing_records",
    default=400,
    help="护理记录数量（默认：400）"
)
@click.option(
    "--t1",
    "t1_ratio",
    default=0.10,
    help="T1 矛盾比例（默认：0.10）"
)
@click.option(
    "--t2",
    "t2_ratio",
    default=0.10,
    help="T2 矛盾比例（默认：0.10）"
)
@click.option(
    "--t3",
    "t3_ratio",
    default=0.05,
    help="T3 矛盾比例（默认：0.05）"
)
@click.option(
    "--t4",
    "t4_ratio",
    default=0.08,
    help="T4 矛盾比例（默认：0.08）"
)
@click.option(
    "--t5",
    "t5_ratio",
    default=0.07,
    help="T5 矛盾比例（默认：0.07）"
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="输出详细信息"
)
def generate_data(output_dir, n_patients, n_orders, n_charges, n_nursing_records,
                  t1_ratio, t2_ratio, t3_ratio, t4_ratio, t5_ratio, verbose):
    """生成模拟数据（含矛盾记录）"""
    logger = get_logger()

    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__), "..", "data")

    conflict_ratios = {
        "T1": t1_ratio,
        "T2": t2_ratio,
        "T3": t3_ratio,
        "T4": t4_ratio,
        "T5": t5_ratio
    }

    if verbose:
        click.echo("=" * 50)
        click.echo("医嘱计费矛盾检测器 - 数据生成")
        click.echo("=" * 50)
        click.echo(f"输出目录: {output_dir}")
        click.echo(f"患者数量: {n_patients}")
        click.echo(f"医嘱数量: {n_orders}")
        click.echo(f"计费记录数量: {n_charges}")
        click.echo(f"护理记录数量: {n_nursing_records}")
        click.echo(f"矛盾比例: T1={t1_ratio}, T2={t2_ratio}, T3={t3_ratio}, T4={t4_ratio}, T5={t5_ratio}")
        click.echo("-" * 50)

    with DetectionTimer(logger, "模拟数据生成", extra={"output_dir": output_dir}):
        result = generate_all_data(
            n_patients=n_patients,
            n_orders=n_orders,
            n_charges=n_charges,
            n_nursing_records=n_nursing_records,
            output_dir=output_dir,
            conflict_ratios=conflict_ratios
        )

    # 记录生成的数据统计
    logger.info(
        "模拟数据生成完成",
        extra={
            "event": "data_generated",
            "output_dir": output_dir,
            "patients_count": len(result.get("patients", [])),
            "orders_count": len(result["orders"]),
            "charges_count": len(result["charges"]),
            "nursing_records_count": len(result["nursing_records"]),
            "conflict_ratios": conflict_ratios
        }
    )

    if verbose:
        click.echo("-" * 50)
        click.echo("生成的文件:")
        for name, path in result["file_paths"].items():
            click.echo(f"  {name}: {path}")
        click.echo("=" * 50)
    else:
        click.echo(f"数据已生成到: {output_dir}")
        click.echo(f"共 {len(result['orders'])} 条医嘱, {len(result['charges'])} 条计费记录, {len(result['nursing_records'])} 条护理记录")


@main.command("detect")
@click.option(
    "--input-dir",
    "-i",
    "input_dir",
    default=None,
    help="输入数据目录（默认：data/）"
)
@click.option(
    "--config",
    "-c",
    "config_path",
    default=None,
    help="配置文件路径（默认：config.yaml）"
)
@click.option(
    "--dept-filter",
    "-d",
    "dept_filter",
    default=None,
    help="按科室过滤（如：D001）"
)
@click.option(
    "--type-filter",
    "-t",
    "type_filter",
    default=None,
    help="按矛盾类型过滤（T1/T2/T3/T4/T5）"
)
@click.option(
    "--severity",
    "-s",
    "severity_filter",
    default=None,
    help="按可疑等级过滤（high/medium/low）"
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="输出详细信息"
)
@click.option(
    "--output",
    "-o",
    "output_file",
    default=None,
    help="输出结果到文件（JSON格式）"
)
def detect(input_dir, config_path, dept_filter, type_filter, severity_filter, verbose, output_file):
    """加载数据并运行矛盾检测"""
    logger = get_logger()

    if input_dir is None:
        input_dir = os.path.join(os.path.dirname(__file__), "..", "data")

    # 加载配置
    config = get_config(config_path)

    if verbose:
        click.echo("=" * 50)
        click.echo("医嘱计费矛盾检测器 - 矛盾检测")
        click.echo("=" * 50)
        click.echo(f"输入目录: {input_dir}")
        enabled = config.enabled_types
        click.echo(f"启用的矛盾类型: {enabled if enabled else '无'}")
        if config.dept_whitelist:
            click.echo(f"科室白名单: {config.dept_whitelist}")
        if config.dept_blacklist:
            click.echo(f"科室黑名单: {config.dept_blacklist}")

    # 初始化检测器并加载数据
    detector = Detector(input_dir, config=config)

    with DetectionTimer(logger, "加载数据", extra={"input_dir": input_dir}):
        detector.load_data()

    info = detector.get_data_info()
    log_data_loaded(
        orders_count=info["orders_count"],
        charges_count=info["charges_count"],
        nursing_records_count=info["nursing_records_count"],
        input_dir=input_dir
    )

    if verbose:
        click.echo(f"已加载数据:")
        click.echo(f"  医嘱数量: {info['orders_count']}")
        click.echo(f"  计费记录: {info['charges_count']}")
        click.echo(f"  护理记录: {info['nursing_records_count']}")
        click.echo("-" * 50)
        click.echo("正在检测矛盾...")

    # 运行检测（使用配置中的 enabled_types）
    with DetectionTimer(logger, "矛盾检测", extra={"input_dir": input_dir, "enabled_types": config.enabled_types}):
        detector.detect_all()
        detector.add_metadata()

    # 获取汇总统计
    summary = detector.get_summary()

    # 记录检测完成
    logger.info(
        "矛盾检测完成",
        extra={
            "event": "detection_complete",
            "input_dir": input_dir,
            "summary": summary
        }
    )

    if verbose:
        click.echo("-" * 50)
        click.echo("检测结果汇总:")
        for t in ["T1", "T2", "T3", "T4", "T5"]:
            if t in summary:
                s = summary[t]
                click.echo(f"  {t}: {s['count']} 条 (高危:{s.get('high', 0)}, 中危:{s.get('medium', 0)}, 低危:{s.get('low', 0)})")
        click.echo(f"  总计: {summary.get('total', 0)} 条")
        click.echo("=" * 50)

    # 获取过滤后的结果
    results_df = detector.get_enriched_results(
        conflict_type=type_filter,
        severity=severity_filter,
        dept_code=dept_filter
    )

    if verbose:
        if dept_filter or type_filter or severity_filter:
            click.echo(f"\n过滤后结果: {len(results_df)} 条")

    # 输出结果
    if output_file:
        results_df.to_json(output_file, orient="records", force_ascii=False, indent=2)
        click.echo(f"结果已保存到: {output_file}")
    else:
        # 打印汇总
        click.echo("\n检测完成！")
        click.echo(f"共发现 {summary.get('total', 0)} 条矛盾记录")
        for t in ["T1", "T2", "T3", "T4", "T5"]:
            if t in summary and summary[t]['count'] > 0:
                click.echo(f"  {t}: {summary[t]['count']} 条")

    return summary


@main.command("report")
@click.option(
    "--input-dir",
    "-i",
    "input_dir",
    default=None,
    help="输入数据目录（默认：data/）"
)
@click.option(
    "--config",
    "-c",
    "config_path",
    default=None,
    help="配置文件路径（默认：config.yaml）"
)
@click.option(
    "--output-dir",
    "-o",
    "output_dir",
    default=None,
    help="输出报告目录（默认：output/）"
)
@click.option(
    "--format",
    "-f",
    "format_type",
    type=click.Choice(["md", "csv", "json", "all"]),
    default="md",
    help="输出格式（默认：md）"
)
@click.option(
    "--dept-filter",
    "-d",
    "dept_filter",
    default=None,
    help="按科室过滤"
)
@click.option(
    "--type-filter",
    "-t",
    "type_filter",
    default=None,
    help="按矛盾类型过滤（T1/T2/T3/T4/T5）"
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="输出详细信息"
)
def report(input_dir, config_path, output_dir, format_type, dept_filter, type_filter, verbose):
    """生成矛盾检测报告"""
    logger = get_logger()

    if input_dir is None:
        input_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(__file__), "..", "output")

    # 加载配置
    config = get_config(config_path)

    if verbose:
        click.echo("=" * 50)
        click.echo("医嘱计费矛盾检测器 - 报告生成")
        click.echo("=" * 50)
        click.echo(f"输入目录: {input_dir}")
        click.echo(f"输出目录: {output_dir}")
        click.echo(f"输出格式: {format_type}")
        click.echo("-" * 50)

    # 加载数据并检测
    detector = Detector(input_dir, config=config)

    with DetectionTimer(logger, "加载数据和检测", extra={"input_dir": input_dir}):
        detector.load_data()
        detector.detect_all()
        detector.add_metadata()

    # 获取汇总
    summary = detector.get_summary()

    # 创建报告生成器
    report_gen = ReportGenerator(
        conflicts=detector._results,
        enriched_data=detector._enriched if hasattr(detector, "_enriched") else None
    )

    # 确保输出目录存在
    os.makedirs(output_dir, exist_ok=True)

    # 记录开始生成报告
    logger.info(
        "开始生成报告",
        extra={
            "event": "report_generation_start",
            "output_dir": output_dir,
            "format": format_type,
            "total_conflicts": summary.get("total", 0)
        }
    )

    with DetectionTimer(logger, "报告生成", extra={"output_dir": output_dir, "format": format_type}):
        if format_type == "md" or format_type == "all":
            if verbose:
                click.echo("生成 Markdown 报告...")
            saved = report_gen.save_all_reports(output_dir)
            if verbose:
                for name, path in saved.items():
                    click.echo(f"  {name}: {path}")

        if format_type == "csv":
            if verbose:
                click.echo("生成 CSV 报告...")
            csv_path = os.path.join(output_dir, "conflicts.csv")
            report_gen.to_csv(csv_path)
            if verbose:
                click.echo(f"  csv: {csv_path}")

        if format_type == "json":
            if verbose:
                click.echo("生成 JSON 报告...")
            json_path = os.path.join(output_dir, "conflicts.json")
            report_gen.to_json(json_path)
            if verbose:
                click.echo(f"  json: {json_path}")

    # 记录报告生成完成
    log_report_generated(
        output_dir=output_dir,
        report_types=[format_type] if format_type != "all" else ["md", "csv", "json"],
        conflicts_count=summary.get("total", 0)
    )

    if verbose:
        click.echo("=" * 50)
        click.echo(f"报告已保存到: {output_dir}")
        click.echo(f"共 {summary.get('total', 0)} 条矛盾记录")
    else:
        click.echo(f"报告已生成到: {output_dir}")


@main.command("serve")
@click.option(
    "--host",
    "-h",
    "host",
    default=None,
    help="监听地址（默认：使用配置文件中的值）"
)
@click.option(
    "--port",
    "-p",
    "port",
    default=None,
    type=int,
    help="监听端口（默认：使用配置文件中的值）"
)
@click.option(
    "--debug",
    "-d",
    "debug",
    default=None,
    type=bool,
    help="启用调试模式（默认：使用配置文件中的值）"
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="输出详细信息"
)
def serve(host, port, debug, verbose):
    """启动 Web 服务"""
    logger = get_logger()

    # 加载配置
    config = get_config()

    # 使用配置中的默认值（命令行参数会覆盖配置）
    if host is None:
        host = config.web_host
    if port is None:
        port = config.web_port
    if debug is None:
        debug = config.web_debug

    # 检查 web_app.py 是否存在
    web_app_path = os.path.join(os.path.dirname(__file__), "web_app.py")
    if not os.path.exists(web_app_path):
        click.echo("错误: web_app.py 不存在，请先完成任务 9 (实现Web界面-后端)", err=True)
        click.echo("当前 Web 服务暂不可用。", err=True)
        click.echo("可以使用 'python -m src.cli generate-data' 生成测试数据", err=True)
        click.echo("可以使用 'python -m src.cli detect' 运行检测", err=True)
        click.echo("可以使用 'python -m src.cli report' 生成报告", err=True)
        sys.exit(1)

    logger.info(
        "启动 Web 服务",
        extra={
            "event": "web_server_start",
            "host": host,
            "port": port,
            "debug": debug
        }
    )

    if verbose:
        click.echo(f"启动 Web 服务: http://{host}:{port}")

    # 动态导入并启动 Flask 应用
    from web_app import app
    app.run(host=host, port=port, debug=debug)


@main.command("info")
@click.option(
    "--input-dir",
    "-i",
    "input_dir",
    default=None,
    help="输入数据目录（默认：data/）"
)
def info(input_dir):
    """显示数据统计信息"""
    logger = get_logger()

    if input_dir is None:
        input_dir = os.path.join(os.path.dirname(__file__), "..", "data")

    detector = Detector(input_dir)
    detector.load_data()
    info = detector.get_data_info()

    # 记录数据信息查询
    logger.info(
        "数据统计信息查询",
        extra={
            "event": "data_info_queried",
            "input_dir": input_dir,
            "orders_count": info["orders_count"],
            "charges_count": info["charges_count"],
            "nursing_records_count": info["nursing_records_count"]
        }
    )

    click.echo("=" * 50)
    click.echo("数据统计信息")
    click.echo("=" * 50)
    click.echo(f"医嘱数量: {info['orders_count']}")
    click.echo(f"计费记录: {info['charges_count']}")
    click.echo(f"护理记录: {info['nursing_records_count']}")
    click.echo(f"发现矛盾: {info['conflicts_found']}")

    if "data_time_range" in info:
        click.echo("\n数据时间范围:")
        orders_range = info["data_time_range"].get("orders", {})
        charges_range = info["data_time_range"].get("charges", {})
        if orders_range.get("min") and orders_range.get("max"):
            click.echo(f"  医嘱: {orders_range['min'][:19]} ~ {orders_range['max'][:19]}")
        if charges_range.get("min") and charges_range.get("max"):
            click.echo(f"  计费: {charges_range['min'][:19]} ~ {charges_range['max'][:19]}")

    click.echo("=" * 50)


@main.command("history")
@click.option(
    "--list",
    "-l",
    "list_runs",
    is_flag=True,
    help="查看历史检测记录列表"
)
@click.option(
    "--compare",
    "-c",
    "compare_runs",
    is_flag=True,
    help="比较两次检测结果"
)
@click.option(
    "--id1",
    type=int,
    help="第一次检测记录的 ID（配合 --compare 使用）"
)
@click.option(
    "--id2",
    type=int,
    help="第二次检测记录的 ID（配合 --compare 使用）"
)
@click.option(
    "--since",
    "-s",
    "since",
    default=None,
    help="只显示指定时间之后的记录（格式：YYYY-MM-DD 或 YYYY-MM-DD HH:MM:SS）"
)
@click.option(
    "--type-filter",
    "-t",
    "type_filter",
    default=None,
    help="按矛盾类型过滤（T1/T2/T3/T4/T5）"
)
@click.option(
    "--dept-filter",
    "-d",
    "dept_filter",
    default=None,
    help="按科室过滤"
)
@click.option(
    "--limit",
    type=int,
    default=10,
    help="显示记录数量限制（默认：10）"
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="输出详细信息"
)
def history(list_runs, compare_runs, id1, id2, since, type_filter, dept_filter, limit, verbose):
    """查看和管理历史检测记录"""

    # 如果没有指定子命令，显示帮助
    if not list_runs and not compare_runs:
        click.echo("请指定操作：--list 或 --compare")
        click.echo("使用 'python -m src.cli history --help' 查看详细帮助")
        return

    db_path = get_db_path()

    # 检查数据库是否存在
    if not os.path.exists(db_path):
        click.echo(f"数据库文件不存在: {db_path}")
        click.echo("请先运行检测并保存结果（Web界面中点击'保存到历史'）")
        return

    # 列出历史记录
    if list_runs:
        runs, conflicts = load_history(
            db_path=db_path,
            limit=limit,
            conflict_type=type_filter,
            dept_code=dept_filter,
            since=since
        )

        if not runs:
            click.echo("没有找到历史检测记录")
            return

        click.echo("=" * 70)
        click.echo("历史检测记录")
        click.echo("=" * 70)

        for run in runs:
            click.echo(f"\n[# {run['id']}] {run['run_time']}")
            click.echo(f"  总矛盾: {run['total_conflicts']} 条")
            if verbose:
                click.echo(f"  T1: {run['t1_count']} | T2: {run['t2_count']} | T3: {run['t3_count']} | T4: {run['t4_count']} | T5: {run['t5_count']}")
                click.echo(f"  高危: {run['high_count']} | 中危: {run['medium_count']} | 低危: {run['low_count']}")
                if run.get('data_source_dir'):
                    click.echo(f"  数据源: {run['data_source_dir']}")
                if run.get('notes'):
                    click.echo(f"  备注: {run['notes']}")

                # 显示该次检测的矛盾详情（如果有过滤条件）
                if type_filter or dept_filter:
                    run_conflicts = [c for c in conflicts if c['run_id'] == run['id']]
                    if run_conflicts:
                        click.echo(f"  矛盾详情 ({len(run_conflicts)} 条):")
                        for c in run_conflicts[:5]:  # 最多显示5条
                            click.echo(f"    - {c['conflict_type']}: {c.get('order_no', 'N/A')} ({c.get('dept_name', 'N/A')})")
                        if len(run_conflicts) > 5:
                            click.echo(f"    ... 还有 {len(run_conflicts) - 5} 条")
            else:
                t1_t2 = f"T1={run['t1_count']} T2={run['t2_count']} T3={run['t3_count']} T4={run['t4_count']} T5={run['t5_count']}"
                click.echo(f"  {t1_t2}")

        click.echo("\n" + "=" * 70)
        click.echo(f"共 {len(runs)} 条检测记录")

        # 如果有过滤条件，显示矛盾统计
        if type_filter or dept_filter:
            filter_parts = []
            if type_filter:
                filter_parts.append(f"矛盾类型={type_filter}")
            if dept_filter:
                filter_parts.append(f"科室={dept_filter}")
            click.echo(f"（已按 {', '.join(filter_parts)} 过滤）")

    # 比较两次检测
    if compare_runs:
        if id1 is None or id2 is None:
            click.echo("错误: --compare 需要同时指定 --id1 和 --id2")
            return

        result = get_comparison(run_id1=id1, run_id2=id2, db_path=db_path)

        if "error" in result:
            click.echo(f"错误: {result['error']}")
            return

        run1 = result["run1"]
        run2 = result["run2"]

        click.echo("=" * 70)
        click.echo("检测结果对比")
        click.echo("=" * 70)

        click.echo(f"\n基线检测 [# {run1['id']}] {run1['run_time']}")
        click.echo(f"  总矛盾: {run1['total_conflicts']} 条")
        click.echo(f"  T1={run1['t1_count']} T2={run1['t2_count']} T3={run1['t3_count']} T4={run1['t4_count']} T5={run1['t5_count']}")

        click.echo(f"\n当前检测 [# {run2['id']}] {run2['run_time']}")
        click.echo(f"  总矛盾: {run2['total_conflicts']} 条")
        click.echo(f"  T1={run2['t1_count']} T2={run2['t2_count']} T3={run2['t3_count']} T4={run2['t4_count']} T5={run2['t5_count']}")

        summary = result["summary"]
        click.echo("\n" + "-" * 70)
        click.echo("对比结果:")
        click.echo(f"  🆕 新发现: {summary['new_count']} 条")
        click.echo(f"  ✅ 已解决: {summary['resolved_count']} 条")
        click.echo(f"  🔄 持续存在: {summary['unchanged_count']} 条")

        if verbose and summary['new_count'] > 0:
            click.echo("\n" + "-" * 70)
            click.echo("新发现的矛盾:")
            for c in result["new_conflicts"][:10]:
                click.echo(f"  - {c['conflict_type']}: {c.get('order_no', 'N/A')} ({c.get('dept_name', 'N/A')})")
            if len(result["new_conflicts"]) > 10:
                click.echo(f"  ... 还有 {len(result['new_conflicts']) - 10} 条")

        if verbose and summary['resolved_count'] > 0:
            click.echo("\n" + "-" * 70)
            click.echo("已解决的矛盾:")
            for c in result["resolved_conflicts"][:10]:
                click.echo(f"  - {c['conflict_type']}: {c.get('order_no', 'N/A')} ({c.get('dept_name', 'N/A')})")
            if len(result["resolved_conflicts"]) > 10:
                click.echo(f"  ... 还有 {len(result['resolved_conflicts']) - 10} 条")

        click.echo("\n" + "=" * 70)


@main.command("quality")
@click.option(
    "--input-dir",
    "-i",
    "input_dir",
    default=None,
    help="输入数据目录（默认：data/）"
)
@click.option(
    "--output",
    "-o",
    "output_file",
    default=None,
    help="输出报告到文件"
)
@click.option(
    "--issue-type",
    "-t",
    "issue_type",
    default=None,
    help="按问题类型过滤（null_timestamp/cross_day_order/multiple_visits/orphan_charge/time_inconsistency）"
)
@click.option(
    "--severity",
    "-s",
    "severity_filter",
    default=None,
    help="按严重等级过滤（high/medium/low）"
)
@click.option(
    "--verbose",
    "-v",
    is_flag=True,
    help="输出详细信息"
)
def quality(input_dir, output_file, issue_type, severity_filter, verbose):
    """检查数据质量（空值时间戳、跨天医嘱、多次住院等）"""
    logger = get_logger()

    if input_dir is None:
        input_dir = os.path.join(os.path.dirname(__file__), "..", "data")

    if verbose:
        click.echo("=" * 50)
        click.echo("医嘱计费矛盾检测器 - 数据质量检查")
        click.echo("=" * 50)
        click.echo(f"输入目录: {input_dir}")

    # 初始化检测器并加载数据
    detector = Detector(input_dir)

    with DetectionTimer(logger, "加载数据", extra={"input_dir": input_dir}):
        detector.load_data()

    if verbose:
        info = detector.get_data_info()
        click.echo(f"已加载数据:")
        click.echo(f"  医嘱数量: {info['orders_count']}")
        click.echo(f"  计费记录: {info['charges_count']}")
        click.echo(f"  护理记录: {info['nursing_records_count']}")
        click.echo("-" * 50)
        click.echo("正在检查数据质量...")

    # 检查数据质量
    with DetectionTimer(logger, "数据质量检查", extra={"input_dir": input_dir}):
        summary = detector.check_data_quality()

    # 获取问题列表
    issues = detector.get_data_quality_issues(
        issue_type=issue_type,
        severity=severity_filter
    )

    # 记录数据质量检查完成
    logger.info(
        "数据质量检查完成",
        extra={
            "event": "quality_check_complete",
            "input_dir": input_dir,
            "total_issues": summary["total_issues"],
            "by_severity": summary["by_severity"],
            "by_type": summary["by_type"]
        }
    )

    if verbose:
        click.echo("-" * 50)
        click.echo("数据质量检查结果汇总:")
        click.echo(f"  问题总数量: {summary['total_issues']} 条")
        click.echo(f"  🔴 高危: {summary['by_severity']['high']} 条")
        click.echo(f"  🟡 中危: {summary['by_severity']['medium']} 条")
        click.echo(f"  🟢 低危: {summary['by_severity']['low']} 条")
        click.echo("\n按问题类型统计:")
        for issue_type_name, count in summary['by_type'].items():
            click.echo(f"  {issue_type_name}: {count} 条")

    # 输出或保存报告
    if output_file:
        report = detector.get_data_quality_report()
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(report)
        click.echo(f"\n数据质量报告已保存到: {output_file}")
    else:
        click.echo("\n数据质量检查完成！")
        click.echo(f"共发现 {summary['total_issues']} 个数据质量问题")
        if summary['by_severity']['high'] > 0:
            click.echo(f"  🔴 高危: {summary['by_severity']['high']} 条（需要立即处理）")
        if summary['by_severity']['medium'] > 0:
            click.echo(f"  🟡 中危: {summary['by_severity']['medium']} 条（需要尽快处理）")
        if summary['by_severity']['low'] > 0:
            click.echo(f"  🟢 低危: {summary['by_severity']['low']} 条（建议关注）")
        click.echo("\n使用 --output 指定文件可以保存详细报告")


if __name__ == "__main__":
    main()
