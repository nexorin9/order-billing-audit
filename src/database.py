"""
数据库支持 - 医嘱计费时空矛盾检测器
使用SQLite存储检测历史，支持历史查询和结果对比
"""
import json
import os
import sqlite3
from datetime import datetime
from typing import Optional, List, Tuple

import pandas as pd


def get_db_path(db_dir: str = None) -> str:
    """获取数据库文件路径

    Args:
        db_dir: 数据库目录（默认使用项目 data/ 目录）

    Returns:
        数据库文件完整路径
    """
    if db_dir is None:
        db_dir = os.path.join(os.path.dirname(__file__), "..", "data")
    os.makedirs(db_dir, exist_ok=True)
    return os.path.join(db_dir, "audit_history.db")


def init_db(db_path: str = None) -> sqlite3.Connection:
    """创建SQLite数据库和表结构

    Args:
        db_path: 数据库文件路径（默认使用 data/audit_history.db）

    Returns:
        数据库连接对象
    """
    if db_path is None:
        db_path = get_db_path()

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # 创建检测记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS detection_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_time TEXT NOT NULL,
            total_conflicts INTEGER DEFAULT 0,
            t1_count INTEGER DEFAULT 0,
            t2_count INTEGER DEFAULT 0,
            t3_count INTEGER DEFAULT 0,
            t4_count INTEGER DEFAULT 0,
            t5_count INTEGER DEFAULT 0,
            high_count INTEGER DEFAULT 0,
            medium_count INTEGER DEFAULT 0,
            low_count INTEGER DEFAULT 0,
            data_source_dir TEXT,
            notes TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # 创建矛盾记录表
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conflict_records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            run_id INTEGER NOT NULL,
            conflict_type TEXT NOT NULL,
            description TEXT,
            severity TEXT,
            patient_id TEXT,
            visit_id TEXT,
            order_no TEXT,
            dept_code TEXT,
            doctor_code TEXT,
            charge_time TEXT,
            order_time TEXT,
            execute_time TEXT,
            dept_name TEXT,
            shift TEXT,
            is_weekend TEXT,
            charge_hour INTEGER,
            FOREIGN KEY (run_id) REFERENCES detection_runs(id)
        )
    """)

    # 创建索引以加速查询
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_conflict_run_id
        ON conflict_records(run_id)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_conflict_type
        ON conflict_records(conflict_type)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_conflict_order_no
        ON conflict_records(order_no)
    """)
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_conflict_dept
        ON conflict_records(dept_code)
    """)

    conn.commit()
    return conn


def save_results(
    detector,
    db_path: str = None,
    data_source_dir: str = None,
    notes: str = None
) -> int:
    """保存检测结果到数据库

    Args:
        detector: Detector 实例（需已运行 detect_all() 和 add_metadata()）
        db_path: 数据库文件路径
        data_source_dir: 数据来源目录
        notes: 备注信息

    Returns:
        检测记录的 run_id
    """
    if db_path is None:
        db_path = get_db_path()

    conn = init_db(db_path)
    cursor = conn.cursor()

    # 获取汇总统计
    summary = detector.get_summary()

    # 插入检测记录
    run_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cursor.execute("""
        INSERT INTO detection_runs (
            run_time, total_conflicts,
            t1_count, t2_count, t3_count, t4_count, t5_count,
            high_count, medium_count, low_count,
            data_source_dir, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        run_time,
        summary.get("total", 0),
        summary.get("T1", {}).get("count", 0),
        summary.get("T2", {}).get("count", 0),
        summary.get("T3", {}).get("count", 0),
        summary.get("T4", {}).get("count", 0),
        summary.get("T5", {}).get("count", 0),
        summary.get("T1", {}).get("high", 0) + summary.get("T2", {}).get("high", 0) +
        summary.get("T3", {}).get("high", 0) + summary.get("T4", {}).get("high", 0) +
        summary.get("T5", {}).get("high", 0),
        summary.get("T1", {}).get("medium", 0) + summary.get("T2", {}).get("medium", 0) +
        summary.get("T3", {}).get("medium", 0) + summary.get("T4", {}).get("medium", 0) +
        summary.get("T5", {}).get("medium", 0),
        summary.get("T1", {}).get("low", 0) + summary.get("T2", {}).get("low", 0) +
        summary.get("T3", {}).get("low", 0) + summary.get("T4", {}).get("low", 0) +
        summary.get("T5", {}).get("low", 0),
        data_source_dir,
        notes
    ))

    run_id = cursor.lastrowid

    # 获取带元数据的结果
    if hasattr(detector, "_enriched") and detector._enriched:
        results = detector._enriched
    else:
        results_df = detector.get_results()
        results = results_df.to_dict("records")

    # 插入矛盾记录
    for record in results:
        cursor.execute("""
            INSERT INTO conflict_records (
                run_id, conflict_type, description, severity,
                patient_id, visit_id, order_no, dept_code, doctor_code,
                charge_time, order_time, execute_time,
                dept_name, shift, is_weekend, charge_hour
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            run_id,
            record.get("conflict_type"),
            record.get("description"),
            record.get("severity"),
            record.get("patient_id"),
            record.get("visit_id"),
            record.get("order_no"),
            record.get("dept_code"),
            record.get("doctor_code"),
            _format_datetime(record.get("charge_time")),
            _format_datetime(record.get("order_time")),
            _format_datetime(record.get("execute_time")),
            record.get("dept_name"),
            record.get("shift"),
            record.get("is_weekend"),
            record.get("charge_hour")
        ))

    conn.commit()
    conn.close()

    return run_id


def _format_datetime(value) -> Optional[str]:
    """格式化日期时间为字符串"""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, pd.Timestamp):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, str):
        return value
    return str(value)


def load_history(
    db_path: str = None,
    limit: int = 10,
    conflict_type: str = None,
    dept_code: str = None,
    since: str = None
) -> Tuple[List[dict], List[dict]]:
    """查询历史检测记录

    Args:
        db_path: 数据库文件路径
        limit: 返回记录数量限制
        conflict_type: 按矛盾类型过滤
        dept_code: 按科室过滤
        since: 只返回指定时间之后的数据（格式：YYYY-MM-DD HH:MM:SS）

    Returns:
        (detection_runs, conflict_records) 元组
    """
    if db_path is None:
        db_path = get_db_path()

    if not os.path.exists(db_path):
        return [], []

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 查询检测记录
    query = "SELECT * FROM detection_runs"
    params = []

    if since:
        query += " WHERE run_time >= ?"
        params.append(since)

    query += " ORDER BY run_time DESC LIMIT ?"
    params.append(limit)

    cursor.execute(query, params)
    runs = [dict(row) for row in cursor.fetchall()]

    # 查询矛盾记录
    conflict_query = "SELECT * FROM conflict_records WHERE 1=1"
    conflict_params = []

    if conflict_type:
        conflict_query += " AND conflict_type = ?"
        conflict_params.append(conflict_type)

    if dept_code:
        conflict_query += " AND dept_code = ?"
        conflict_params.append(dept_code)

    if since:
        conflict_query += " AND run_id IN (SELECT id FROM detection_runs WHERE run_time >= ?)"
        conflict_params.append(since)

    conflict_query += " ORDER BY run_id DESC, id DESC"

    cursor.execute(conflict_query, conflict_params)
    conflicts = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return runs, conflicts


def get_comparison(
    run_id1: int,
    run_id2: int,
    db_path: str = None
) -> dict:
    """对比两次检测结果

    Args:
        run_id1: 第一次检测记录的 ID
        run_id2: 第二次检测记录的 ID
        db_path: 数据库文件路径

    Returns:
        包含对比结果的字典：
        {
            "run1": {...},  # 第一次检测的汇总信息
            "run2": {...},  # 第二次检测的汇总信息
            "new_conflicts": [...],  # 新发现的矛盾（在run2但不在run1）
            "resolved_conflicts": [...],  # 已解决的矛盾（在run1但不在run2）
            "unchanged_conflicts": [...],  # 持续存在的矛盾
            "summary": {
                "new_count": int,
                "resolved_count": int,
                "unchanged_count": int
            }
        }
    """
    if db_path is None:
        db_path = get_db_path()

    if not os.path.exists(db_path):
        return {"error": "数据库文件不存在"}

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    # 获取两次检测的信息
    cursor.execute("SELECT * FROM detection_runs WHERE id = ?", (run_id1,))
    run1_row = cursor.fetchone()
    cursor.execute("SELECT * FROM detection_runs WHERE id = ?", (run_id2,))
    run2_row = cursor.fetchone()

    if not run1_row or not run2_row:
        conn.close()
        return {"error": "指定的检测记录不存在"}

    run1 = dict(run1_row)
    run2 = dict(run2_row)

    # 获取两次检测的矛盾记录
    cursor.execute("""
        SELECT * FROM conflict_records
        WHERE run_id = ?
        ORDER BY order_no, conflict_type
    """, (run_id1,))
    conflicts1 = [dict(row) for row in cursor.fetchall()]

    cursor.execute("""
        SELECT * FROM conflict_records
        WHERE run_id = ?
        ORDER BY order_no, conflict_type
    """, (run_id2,))
    conflicts2 = [dict(row) for row in cursor.fetchall()]

    conn.close()

    # 构建矛盾签名用于比较（order_no + conflict_type 组合）
    def get_signature(c: dict) -> str:
        return f"{c.get('order_no')}|{c.get('conflict_type')}|{c.get('patient_id')}|{c.get('dept_code')}"

    sig1 = {get_signature(c): c for c in conflicts1}
    sig2 = {get_signature(c): c for c in conflicts2}

    sig1_keys = set(sig1.keys())
    sig2_keys = set(sig2.keys())

    # 新发现的矛盾
    new_keys = sig2_keys - sig1_keys
    new_conflicts = [sig2[k] for k in new_keys]

    # 已解决的矛盾
    resolved_keys = sig1_keys - sig2_keys
    resolved_conflicts = [sig1[k] for k in resolved_keys]

    # 持续存在的矛盾
    unchanged_keys = sig1_keys & sig2_keys
    unchanged_conflicts = [sig2[k] for k in unchanged_keys]

    return {
        "run1": run1,
        "run2": run2,
        "new_conflicts": new_conflicts,
        "resolved_conflicts": resolved_conflicts,
        "unchanged_conflicts": unchanged_conflicts,
        "summary": {
            "new_count": len(new_conflicts),
            "resolved_count": len(resolved_conflicts),
            "unchanged_count": len(unchanged_conflicts)
        }
    }


def get_run_details(run_id: int, db_path: str = None) -> dict:
    """获取指定检测记录的详细信息

    Args:
        run_id: 检测记录的 ID
        db_path: 数据库文件路径

    Returns:
        包含检测记录和矛盾详情的字典
    """
    if db_path is None:
        db_path = get_db_path()

    if not os.path.exists(db_path):
        return {"error": "数据库文件不存在"}

    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()

    cursor.execute("SELECT * FROM detection_runs WHERE id = ?", (run_id,))
    run = cursor.fetchone()

    if not run:
        conn.close()
        return {"error": "检测记录不存在"}

    run_dict = dict(run)

    cursor.execute("""
        SELECT * FROM conflict_records
        WHERE run_id = ?
        ORDER BY conflict_type, id
    """, (run_id,))
    conflicts = [dict(row) for row in cursor.fetchall()]

    conn.close()

    return {
        "run": run_dict,
        "conflicts": conflicts
    }


def delete_run(run_id: int, db_path: str = None) -> bool:
    """删除指定的检测记录及其矛盾记录

    Args:
        run_id: 检测记录的 ID
        db_path: 数据库文件路径

    Returns:
        是否删除成功
    """
    if db_path is None:
        db_path = get_db_path()

    if not os.path.exists(db_path):
        return False

    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()

    # 先删除矛盾记录
    cursor.execute("DELETE FROM conflict_records WHERE run_id = ?", (run_id,))
    # 再删除检测记录
    cursor.execute("DELETE FROM detection_runs WHERE id = ?", (run_id,))

    conn.commit()
    deleted = cursor.rowcount > 0
    conn.close()

    return deleted
