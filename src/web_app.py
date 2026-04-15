"""
Web后端 - 医嘱计费时空矛盾检测器
使用Flask实现REST API和WebSocket
"""
import json
import os
import threading
from datetime import datetime

import pandas as pd
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS

# 尝试导入websockets（可选）
try:
    from websocket import create_connection
    WEBSOCKET_AVAILABLE = True
except ImportError:
    WEBSOCKET_AVAILABLE = False

from detector import Detector
from report import ReportGenerator
from database import (
    init_db, save_results, load_history,
    get_comparison, get_run_details, get_db_path
)
from config import get_config, Config


# 创建Flask应用
app = Flask(__name__,
            static_folder=os.path.join(os.path.dirname(__file__), "..", "static"),
            template_folder=os.path.join(os.path.dirname(__file__), "..", "templates"))

# 启用CORS
CORS(app, resources={r"/api/*": {"origins": "*"}})

# 全局检测器实例
_detector = None
_detection_lock = threading.Lock()

# 检测进度状态
_detection_progress = {
    "stage": "idle",      # idle, loading, detecting, enriching, complete, error
    "progress": 0,        # 0-100
    "message": "等待检测任务",
    "error": None,
    "start_time": None,
    "end_time": None
}


def get_detector() -> Detector:
    """获取或创建全局检测器实例"""
    global _detector
    if _detector is None:
        # 获取项目根目录
        project_root = os.path.dirname(os.path.dirname(__file__))
        data_dir = os.path.join(project_root, "data")
        config = get_config()
        _detector = Detector(input_dir=data_dir, config=config)
    return _detector


def get_output_dir() -> str:
    """获取输出目录"""
    project_root = os.path.dirname(os.path.dirname(__file__))
    output_dir = os.path.join(project_root, "output")
    os.makedirs(output_dir, exist_ok=True)
    return output_dir


# ============== 辅助函数 ==============

def broadcast_progress(message: dict):
    """更新检测进度状态"""
    global _detection_progress
    stage = message.get("stage", "idle")
    progress = message.get("progress", 0)
    msg = message.get("message", "")
    error = message.get("error")

    _detection_progress = {
        "stage": stage,
        "progress": progress,
        "message": msg,
        "error": error,
        "start_time": _detection_progress.get("start_time") or datetime.now().isoformat() if stage != "idle" else None,
        "end_time": datetime.now().isoformat() if stage in ("complete", "error", "idle") else None
    }


def parse_datetime(dt_str: str):
    """解析日期时间字符串"""
    if not dt_str:
        return None
    try:
        return datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
    except ValueError:
        return None


# ============== API路由 ==============

@app.route("/")
def index():
    """返回首页"""
    return send_file(os.path.join(app.root_path, "..", "templates", "index.html"))


@app.route("/api/detect", methods=["GET"])
def detect():
    """触发检测

    Query参数:
        - input_dir: 数据目录路径（可选）
        - reload_data: 是否重新加载数据（默认true）

    返回:
        {
            "success": true,
            "message": "检测完成",
            "summary": {...},
            "data_info": {...}
        }
    """
    input_dir = request.args.get("input_dir")
    reload_data = request.args.get("reload_data", "true").lower() != "false"

    try:
        detector = get_detector()

        # 重置进度状态
        broadcast_progress({"stage": "loading", "progress": 5, "message": "加载数据..."})

        with _detection_lock:
            # 重新加载数据
            if reload_data or input_dir:
                if input_dir:
                    detector.load_data(input_dir)
                else:
                    detector.load_data()

            broadcast_progress({"stage": "detecting", "progress": 20, "message": "开始检测..."})

            # 运行检测
            detector.detect_all()
            broadcast_progress({"stage": "detecting", "progress": 50, "message": "检测进行中..."})

            # 添加元数据
            detector.add_metadata()
            broadcast_progress({"stage": "enriching", "progress": 80, "message": "整理结果..."})

        summary = detector.get_summary()
        data_info = detector.get_data_info()

        broadcast_progress({"stage": "complete", "progress": 100, "message": "检测完成"})

        return jsonify({
            "success": True,
            "message": "检测完成",
            "summary": summary,
            "data_info": data_info
        })

    except Exception as e:
        broadcast_progress({"stage": "error", "progress": 0, "message": "检测失败", "error": str(e)})
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/results", methods=["GET"])
def get_results():
    """获取检测结果

    Query参数:
        - conflict_type: 矛盾类型过滤（T1/T2/T3/T4/T5）
        - severity: 可疑等级过滤（high/medium/low）
        - dept_code: 科室过滤
        - order_no: 医嘱编号过滤（可选，用于详情页）
        - page: 页码（默认1）
        - page_size: 每页数量（默认50）
        - start_date: 开始日期（可选）
        - end_date: 结束日期（可选）

    返回:
        {
            "success": true,
            "data": [...],
            "pagination": {
                "page": 1,
                "page_size": 50,
                "total": 100,
                "total_pages": 2
            }
        }
    """
    try:
        detector = get_detector()

        # 获取过滤参数
        conflict_type = request.args.get("conflict_type")
        severity = request.args.get("severity")
        dept_code = request.args.get("dept_code")
        order_no = request.args.get("order_no")
        page = int(request.args.get("page", 1))
        page_size = int(request.args.get("page_size", 50))
        start_date = request.args.get("start_date")
        end_date = request.args.get("end_date")

        # 获取带元数据的结果
        df = detector.get_enriched_results(
            conflict_type=conflict_type,
            severity=severity,
            dept_code=dept_code
        )

        # 按 order_no 过滤（用于详情页）
        if order_no:
            df = df[df["order_no"] == order_no]

        # 应用日期过滤
        if start_date:
            start_dt = parse_datetime(start_date)
            if start_dt and "charge_time" in df.columns:
                df = df[pd.to_datetime(df["charge_time"], errors="coerce") >= start_dt]

        if end_date:
            end_dt = parse_datetime(end_date)
            if end_dt and "charge_time" in df.columns:
                df = df[pd.to_datetime(df["charge_time"], errors="coerce") <= end_dt]

        # 计算分页
        total = len(df)
        total_pages = (total + page_size - 1) // page_size if total > 0 else 1
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size

        # 转换为字典
        records = df.iloc[start_idx:end_idx].to_dict(orient="records")

        # 格式化时间字段
        for record in records:
            for field in ["charge_time", "order_time", "execute_time"]:
                if field in record and record[field]:
                    if isinstance(record[field], (datetime, str)):
                        dt = pd.to_datetime(record[field])
                        # 检查是否是 NaT（Not a Time）
                        if pd.isna(dt):
                            record[field] = None
                        else:
                            record[field] = dt.strftime("%Y-%m-%d %H:%M:%S")

        return jsonify({
            "success": True,
            "data": records,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": total_pages
            }
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/summary", methods=["GET"])
def get_summary():
    """获取汇总统计

    返回:
        {
            "success": true,
            "summary": {
                "T1": {"count": 10, "high": 2, "medium": 3, "low": 5},
                ...
                "total": 100
            }
        }
    """
    try:
        detector = get_detector()
        summary = detector.get_summary()

        return jsonify({
            "success": True,
            "summary": summary
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/depts", methods=["GET"])
def get_depts():
    """获取科室列表

    返回:
        {
            "success": true,
            "depts": [
                {"code": "D001", "name": "内科", "count": 15},
                ...
            ]
        }
    """
    try:
        detector = get_detector()
        df = detector.get_enriched_results()

        # 科室名称映射
        DEPT_NAMES = {
            "D001": "内科", "D002": "外科", "D003": "儿科", "D004": "妇产科", "D005": "骨科",
            "D006": "神经科", "D007": "心内科", "D008": "呼吸科", "D009": "消化科", "D010": "ICU"
        }

        if df.empty:
            return jsonify({
                "success": True,
                "depts": []
            })

        # 按科室分组统计
        dept_counts = df.groupby("dept_code").size().to_dict()

        depts = []
        for code, count in dept_counts.items():
            depts.append({
                "code": code,
                "name": DEPT_NAMES.get(code, code),
                "count": int(count)
            })

        # 按数量排序
        depts.sort(key=lambda x: -x["count"])

        return jsonify({
            "success": True,
            "depts": depts
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/export", methods=["GET"])
def export_report():
    """导出报告

    Query参数:
        - format: 导出格式（csv/md/json），默认csv
        - type: 报告类型（ledger/summary/dept/time），默认ledger
        - conflict_type: 矛盾类型过滤（可选）
        - severity: 可疑等级过滤（可选）
        - dept_code: 科室过滤（可选）

    返回:
        文件下载或JSON数据
    """
    try:
        format_type = request.args.get("format", "csv")
        report_type = request.args.get("type", "ledger")
        conflict_type = request.args.get("conflict_type")
        severity = request.args.get("severity")
        dept_code = request.args.get("dept_code")

        detector = get_detector()

        # 获取过滤后的结果
        enriched_df = detector.get_enriched_results(
            conflict_type=conflict_type,
            severity=severity,
            dept_code=dept_code
        )

        # 转换为列表格式
        enriched_data = enriched_df.to_dict(orient="records") if not enriched_df.empty else []
        for item in enriched_data:
            for field in ["charge_time", "order_time", "execute_time"]:
                if field in item and item[field]:
                    if isinstance(item[field], (datetime, str)):
                        dt = pd.to_datetime(item[field])
                        # 检查是否是 NaT（Not a Time）
                        if pd.isna(dt):
                            item[field] = None
                        else:
                            item[field] = dt.strftime("%Y-%m-%d %H:%M:%S")

        # 创建报告生成器
        conflicts = detector._results if hasattr(detector, "_results") else []
        generator = ReportGenerator(conflicts=conflicts, enriched_data=enriched_data)

        output_dir = get_output_dir()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")

        if format_type == "csv":
            filename = f"conflicts_{timestamp}.csv"
            filepath = os.path.join(output_dir, filename)
            generator.to_csv(filepath)
            return send_file(filepath, mimetype="text/csv", as_attachment=True,
                            download_name=filename)

        elif format_type == "json":
            filename = f"conflicts_{timestamp}.json"
            filepath = os.path.join(output_dir, filename)
            generator.to_json(filepath)
            return send_file(filepath, mimetype="application/json", as_attachment=True,
                            download_name=filename)

        elif format_type == "md":
            if report_type == "ledger":
                content = generator.generate_ledger()
            elif report_type == "summary":
                content = generator.generate_summary_report()
            elif report_type == "dept":
                content = generator.generate_dept_report()
            elif report_type == "time":
                content = generator.generate_time_report()
            else:
                content = generator.generate_ledger()

            filename = f"report_{report_type}_{timestamp}.md"
            filepath = os.path.join(output_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)

            return send_file(filepath, mimetype="text/markdown", as_attachment=True,
                            download_name=filename)

        else:
            return jsonify({
                "success": False,
                "error": f"不支持的格式: {format_type}"
            }), 400

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/info", methods=["GET"])
def get_info():
    """获取检测器基本信息

    返回:
        {
            "success": true,
            "data_info": {...},
            "loaded": true/false
        }
    """
    try:
        detector = get_detector()
        data_info = detector.get_data_info()

        return jsonify({
            "success": True,
            "data_info": data_info,
            "loaded": len(detector.orders_df) > 0 or len(detector.charges_df) > 0
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/quality", methods=["GET"])
def get_data_quality():
    """获取数据质量报告

    Query参数:
        - issue_type: 问题类型过滤（可选）
        - severity: 严重等级过滤（可选）
        - format: 返回格式（summary/report），默认summary

    返回:
        {
            "success": true,
            "summary": {...},
            "issues": [...],
            "report": "Markdown报告内容"
        }
    """
    try:
        detector = get_detector()

        issue_type = request.args.get("issue_type")
        severity = request.args.get("severity")
        format_type = request.args.get("format", "summary")

        # 检查数据质量
        summary = detector.check_data_quality()

        # 获取问题列表
        issues = detector.get_data_quality_issues(
            issue_type=issue_type,
            severity=severity
        )

        # 转换为字典
        issues_data = [i.to_dict() for i in issues]

        result = {
            "success": True,
            "summary": summary,
            "issues": issues_data
        }

        if format_type == "report":
            result["report"] = detector.get_data_quality_report()

        return jsonify(result)

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/progress", methods=["GET"])
def get_progress():
    """获取检测进度（用于轮询）

    返回:
        {
            "success": true,
            "stage": "idle" | "loading" | "detecting" | "enriching" | "complete" | "error",
            "progress": 0-100,
            "message": "状态消息",
            "error": null | "错误信息"
        }
    """
    return jsonify({
        "success": True,
        **_detection_progress
    })


@app.route("/api/related-records", methods=["GET"])
def get_related_records():
    """获取矛盾相关的原始记录（医嘱、计费、护理执行记录）

    Query参数:
        - order_no: 医嘱编号（必填）
        - patient_id: 患者ID
        - visit_id: 住院次数
        - item_code: 项目编码
        - charge_time: 计费时间（可选，用于精确匹配）

    返回:
        {
            "success": true,
            "order_record": {...},
            "charge_record": {...},
            "nursing_records": [...]
        }
    """
    try:
        order_no = request.args.get("order_no")
        patient_id = request.args.get("patient_id")
        visit_id = request.args.get("visit_id")
        item_code = request.args.get("item_code")
        charge_time = request.args.get("charge_time")

        if not order_no:
            return jsonify({
                "success": False,
                "error": "缺少必需参数: order_no"
            }), 400

        detector = get_detector()
        records = detector.get_related_records(
            order_no=order_no,
            patient_id=patient_id,
            visit_id=visit_id,
            item_code=item_code,
            charge_time=charge_time
        )

        return jsonify({
            "success": True,
            **records
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/ws/progress", methods=["GET"])
def websocket_progress():
    """WebSocket进度推送端点（简化实现）

    注意：实际项目中应使用专业的WebSocket服务器（如socket.io）
    这里返回进度状态的JSON端点，客户端可以通过轮询获取进度

    返回:
        {
            "stage": "detecting" | "complete" | "idle",
            "progress": 0-100,
            "message": "状态消息"
        }
    """
    # 简化实现：返回当前进度状态
    # 实际项目中可以结合Redis pub/sub或其他消息队列
    return jsonify({
        "stage": "idle",
        "progress": 100,
        "message": "等待检测任务"
    })


@app.route("/api/history", methods=["GET"])
def get_history():
    """获取历史检测记录

    Query参数:
        - limit: 返回记录数量限制（默认10）
        - conflict_type: 按矛盾类型过滤（可选）
        - dept_code: 按科室过滤（可选）
        - since: 只返回指定时间之后的数据（可选）

    返回:
        {
            "success": true,
            "runs": [...],
            "conflicts": [...]
        }
    """
    try:
        limit = int(request.args.get("limit", 10))
        conflict_type = request.args.get("conflict_type")
        dept_code = request.args.get("dept_code")
        since = request.args.get("since")

        runs, conflicts = load_history(
            db_path=get_db_path(),
            limit=limit,
            conflict_type=conflict_type,
            dept_code=dept_code,
            since=since
        )

        return jsonify({
            "success": True,
            "runs": runs,
            "conflicts": conflicts
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/compare", methods=["GET"])
def compare_runs():
    """对比两次检测结果

    Query参数:
        - run_id1: 第一次检测记录的 ID（必填）
        - run_id2: 第二次检测记录的 ID（必填）

    返回:
        {
            "success": true,
            "run1": {...},
            "run2": {...},
            "new_conflicts": [...],
            "resolved_conflicts": [...],
            "unchanged_conflicts": [...],
            "summary": {
                "new_count": int,
                "resolved_count": int,
                "unchanged_count": int
            }
        }
    """
    try:
        run_id1 = request.args.get("run_id1")
        run_id2 = request.args.get("run_id2")

        if not run_id1 or not run_id2:
            return jsonify({
                "success": False,
                "error": "缺少必需参数: run_id1 和 run_id2"
            }), 400

        result = get_comparison(
            run_id1=int(run_id1),
            run_id2=int(run_id2),
            db_path=get_db_path()
        )

        if "error" in result:
            return jsonify({
                "success": False,
                "error": result["error"]
            }), 404

        return jsonify({
            "success": True,
            **result
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/run/<int:run_id>", methods=["GET"])
def get_run(run_id):
    """获取指定检测记录的详细信息

    URL参数:
        - run_id: 检测记录的 ID

    返回:
        {
            "success": true,
            "run": {...},
            "conflicts": [...]
        }
    """
    try:
        result = get_run_details(run_id=run_id, db_path=get_db_path())

        if "error" in result:
            return jsonify({
                "success": False,
                "error": result["error"]
            }), 404

        return jsonify({
            "success": True,
            **result
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


@app.route("/api/save", methods=["POST"])
def save_detection():
    """保存当前检测结果到历史记录

    返回:
        {
            "success": true,
            "run_id": int,
            "message": "保存成功"
        }
    """
    try:
        detector = get_detector()
        # 确保有检测结果
        if not hasattr(detector, "_results") or not detector._results:
            return jsonify({
                "success": False,
                "error": "没有可保存的检测结果"
            }), 400

        # 确保有元数据
        if not hasattr(detector, "_enriched"):
            detector.add_metadata()

        # 保存到数据库
        run_id = save_results(detector, db_path=get_db_path())

        return jsonify({
            "success": True,
            "run_id": run_id,
            "message": "保存成功"
        })

    except Exception as e:
        return jsonify({
            "success": False,
            "error": str(e)
        }), 500


# ============== 静态文件路由 ==============

@app.route("/report")
def report_page():
    """报告页面"""
    return send_file(os.path.join(app.root_path, "..", "templates", "report.html"))


@app.route("/detail")
def detail_page():
    """详情页面"""
    return send_file(os.path.join(app.root_path, "..", "templates", "detail.html"))


@app.route("/compare")
def compare_page():
    """对比页面"""
    return send_file(os.path.join(app.root_path, "..", "templates", "compare.html"))


# ============== 错误处理 ==============

@app.errorhandler(404)
def not_found(e):
    return jsonify({"success": False, "error": "资源不存在"}), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({"success": False, "error": "服务器内部错误"}), 500


# ============== 启动应用 ==============

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="医嘱计费时空矛盾检测器 - Web服务")
    parser.add_argument("--host", default="127.0.0.1", help="监听地址")
    parser.add_argument("--port", type=int, default=5000, help="监听端口")
    parser.add_argument("--debug", action="store_true", help="调试模式")
    args = parser.parse_args()

    print(f"启动Web服务: http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=args.debug)
