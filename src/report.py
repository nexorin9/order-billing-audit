"""
报告生成器 - 医嘱计费时空矛盾检测器
将检测结果输出为 Ledger 式清单
"""
import csv
import json
import os
from datetime import datetime
from typing import Optional, List

import pandas as pd

from models import ConflictRecord, Severity


class ReportGenerator:
    """矛盾检测报告生成器"""

    # 科室名称映射
    DEPT_NAMES = {
        "D001": "内科", "D002": "外科", "D003": "儿科", "D004": "妇产科", "D005": "骨科",
        "D006": "神经科", "D007": "心内科", "D008": "呼吸科", "D009": "消化科", "D010": "ICU"
    }

    # 可疑等级色标
    SEVERITY_COLOR = {
        "high": "\033[91m",  # 红色
        "medium": "\033[93m",  # 黄色
        "low": "\033[92m"   # 绿色
    }
    SEVERITY_COLOR_RESET = "\033[0m"

    # 可疑等级 Emoji（用于 Web/CLI 输出）
    SEVERITY_EMOJI = {
        "high": "🔴",
        "medium": "🟡",
        "low": "🟢"
    }

    # 可疑等级文字
    SEVERITY_TEXT = {
        "high": "高危",
        "medium": "中危",
        "low": "低危"
    }

    # ASCII 饼图字符
    PIE_CHARS = ["●", "○"]

    def __init__(self, conflicts: List[ConflictRecord] = None, enriched_data: List[dict] = None):
        """初始化报告生成器

        Args:
            conflicts: 矛盾记录列表
            enriched_data: 带元数据的矛盾记录列表（来自 Detector.get_enriched_results()）
        """
        self.conflicts = conflicts or []
        self.enriched_data = enriched_data or []

    def _get_dept_name(self, dept_code: str) -> str:
        """获取科室名称"""
        return self.DEPT_NAMES.get(dept_code, dept_code)

    def _get_severity_display(self, severity: str) -> str:
        """获取可疑等级显示"""
        icon = self.SEVERITY_EMOJI.get(severity, "⚪")
        text = self.SEVERITY_TEXT.get(severity, "未知")
        return f"{icon} {text}"

    def _generate_pie_chart(self, data: dict, title: str = "分布图") -> str:
        """生成 ASCII 饼图

        Args:
            data: 字典，key 为标签，value 为数量
            title: 图表标题

        Returns:
            ASCII 饼图字符串
        """
        if not data or sum(data.values()) == 0:
            return f"\n{title}\n暂无数据\n"

        total = sum(data.values())
        lines = []
        lines.append(f"\n{title}")
        lines.append("=" * 40)

        # 计算每个分类的占比
        sorted_data = sorted(data.items(), key=lambda x: -x[1])
        percentage_data = [(k, v, v / total * 100) for k, v in sorted_data]

        # 饼图符号（可用 ● 和 ○ 表示）
        filled = "●"
        empty = "○"

        # 每个分类一行饼图
        for label, count, pct in percentage_data:
            # 计算填充的块数（最多10块）
            filled_blocks = int(pct / 10)
            empty_blocks = 10 - filled_blocks
            pie_bar = filled * filled_blocks + empty * empty_blocks
            lines.append(f"  {pie_bar} {pct:5.1f}%  {label} ({count})")

        # 图例
        lines.append("\n图例:")
        for label, count, pct in percentage_data:
            lines.append(f"  ● = 10%  ({label}: {count}条, {pct:.1f}%)")

        return "\n".join(lines)

    def _generate_bar_chart(self, data: dict, title: str = "柱状图", max_width: int = 40, max_items: int = 10) -> str:
        """生成 ASCII 水平柱状图

        Args:
            data: 字典，key 为标签，value 为数量
            title: 图表标题
            max_width: 最大柱长度
            max_items: 最多显示条目数

        Returns:
            ASCII 柱状图字符串
        """
        if not data or sum(data.values()) == 0:
            return f"\n{title}\n暂无数据\n"

        # 按数量排序，取前 max_items 项
        sorted_data = sorted(data.items(), key=lambda x: -x[1])[:max_items]
        max_val = max(d[1] for d in sorted_data)

        lines = []
        lines.append(f"\n{title}")
        lines.append("=" * 40)

        # 找到最大标签长度，用于对齐
        max_label_len = max(len(str(k)) for k, v in sorted_data)

        for label, value in sorted_data:
            # 计算柱的长度
            bar_len = int(value / max_val * max_width) if max_val > 0 else 0
            bar = "█" * bar_len
            # 对齐标签
            label_str = str(label).ljust(max_label_len)
            lines.append(f"  {label_str} │{bar} {value}")

        # 标注数量轴
        lines.append(f"  {' ' * max_label_len} │" + "─" * max_width)
        lines.append(f"  {' ' * max_label_len}  0" + f"{max_val:>{max_width - len(str(max_val))}}")

        return "\n".join(lines)

    def _generate_time_trend(self, summary: dict = None) -> str:
        """生成时间趋势图（按矛盾类型分布）

        Args:
            summary: 汇总统计字典

        Returns:
            ASCII 趋势图字符串
        """
        if summary is None:
            summary = self._calc_summary()

        lines = []
        lines.append("\n矛盾类型分布趋势")
        lines.append("=" * 40)

        # 按类型统计
        type_names = {
            "T1": "计费<医嘱",
            "T2": "计费<执行",
            "T3": "取消后计费",
            "T4": "24h重复",
            "T5": "项目不一致"
        }

        total = summary.get("total", 0)
        if total == 0:
            lines.append("暂无数据")
            return "\n".join(lines)

        # 排序（按数量降序）
        type_data = []
        for t in ["T1", "T2", "T3", "T4", "T5"]:
            if t in summary:
                count = summary[t].get("count", 0)
                type_data.append((t, type_names.get(t, t), count))

        type_data.sort(key=lambda x: -x[2])
        max_count = type_data[0][2] if type_data else 1

        lines.append("")
        for t, name, count in type_data:
            # 垂直柱状图
            pct = count / total * 100
            bar_height = int(pct / 5)  # 每5%一个字符高度
            # 简化：用一行水平柱表示
            bar_len = int(count / max_count * 30) if max_count > 0 else 0
            bar = "▓" * bar_len
            lines.append(f"  {t} {name:10s} │{bar} {count} ({pct:.1f}%)")

        lines.append("")
        lines.append("  ───────────────────────────────")
        lines.append(f"  总计: {total} 条矛盾记录")

        return "\n".join(lines)

    def _format_time(self, dt) -> str:
        """格式化时间"""
        if dt is None:
            return "N/A"
        if isinstance(dt, str):
            if dt == "N/A" or dt == "":
                return "N/A"
            dt = pd.to_datetime(dt)
        if isinstance(dt, datetime):
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        return str(dt)

    def _conflict_to_dict(self, conflict: ConflictRecord) -> dict:
        """将 ConflictRecord 转为字典"""
        return conflict.to_dict() if hasattr(conflict, 'to_dict') else conflict

    def generate_ledger(self, include_details: bool = True) -> str:
        """生成 Ledger 式矛盾清单（Markdown 格式）

        Args:
            include_details: 是否包含详情列

        Returns:
            Markdown 格式的 Ledger 报告
        """
        if not self.conflicts and not self.enriched_data:
            return "# 医嘱计费矛盾清单\n\n未发现矛盾记录。\n"

        lines = []
        lines.append("# 医嘱计费矛盾清单\n")
        lines.append(f"\n生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # 表头
        header = "| 序号 | 矛盾类型 | 描述 | 可疑等级 | 患者ID | 科室 | "
        if include_details:
            header += "医生 | 计费时间 | 医嘱时间 | 执行时间 |"
        lines.append(header)
        lines.append("|------|----------|------|----------|--------|------|")
        if include_details:
            lines[-1] = lines[-1][:-1] + "------|------|----------|----------|"

        # 数据行
        for idx, item in enumerate(self.enriched_data if self.enriched_data else self.conflicts, 1):
            if isinstance(item, dict):
                conflict_type = item.get("conflict_type", "N/A")
                description = item.get("description", "N/A")
                severity = item.get("severity", "low")
                patient_id = item.get("patient_id", "N/A")
                dept_code = item.get("dept_code", "N/A")
                dept_name = item.get("dept_name", self._get_dept_name(dept_code))
                doctor_code = item.get("doctor_code", "N/A")
                charge_time = item.get("charge_time", "N/A")
                order_time = item.get("order_time", "N/A")
                execute_time = item.get("execute_time", "N/A")

                if isinstance(charge_time, str) and charge_time != "N/A":
                    charge_time = pd.to_datetime(charge_time)
                if isinstance(order_time, str) and order_time != "N/A":
                    order_time = pd.to_datetime(order_time)
                if isinstance(execute_time, str) and execute_time != "N/A":
                    execute_time = pd.to_datetime(execute_time)

                charge_time_str = self._format_time(charge_time)
                order_time_str = self._format_time(order_time)
                execute_time_str = self._format_time(execute_time)
            else:
                c = self._conflict_to_dict(item)
                conflict_type = c.get("conflict_type", "N/A")
                description = c.get("description", "N/A")
                severity = c.get("severity", "low")
                patient_id = c.get("patient_id", "N/A")
                dept_code = c.get("dept_code", "N/A")
                dept_name = self._get_dept_name(dept_code)
                doctor_code = c.get("doctor_code", "N/A")
                charge_time = c.get("charge_time", "N/A")
                order_time = c.get("order_time", "N/A")
                execute_time = c.get("execute_time", "N/A")

                charge_time_str = self._format_time(charge_time)
                order_time_str = self._format_time(order_time)
                execute_time_str = self._format_time(execute_time)

            severity_display = self._get_severity_display(severity)

            row = f"| {idx} | {conflict_type} | {description} | {severity_display} | {patient_id} | {dept_name} |"
            if include_details:
                row = f"{row[:-1]} {doctor_code} | {charge_time_str} | {order_time_str} | {execute_time_str} |"
            lines.append(row)

        lines.append(f"\n\n**共 {len(self.enriched_data) if self.enriched_data else len(self.conflicts)} 条矛盾记录**")
        return "\n".join(lines)

    def generate_summary_report(self, summary: dict = None) -> str:
        """生成汇总统计报告

        Args:
            summary: 汇总统计字典（来自 Detector.get_summary()）

        Returns:
            Markdown 格式的汇总报告
        """
        if summary is None:
            # 从 conflicts 计算
            summary = self._calc_summary()

        lines = []
        lines.append("# 医嘱计费矛盾汇总统计\n")
        lines.append(f"\n生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # 总体统计
        total = summary.get("total", 0)
        lines.append(f"## 总体情况\n")
        lines.append(f"- **矛盾总数量**：{total} 条\n")

        # 按类型统计
        lines.append(f"\n## 按矛盾类型统计\n")
        lines.append("| 类型 | 数量 | 高危 | 中危 | 低危 |")
        lines.append("|------|------|------|------|------|")

        type_names = {
            "T1": "计费时间 < 医嘱时间",
            "T2": "计费时间 < 执行时间",
            "T3": "取消后24h内计费",
            "T4": "24h内重复计费",
            "T5": "项目编码不一致"
        }

        for t in ["T1", "T2", "T3", "T4", "T5"]:
            if t in summary:
                s = summary[t]
                name = type_names.get(t, t)
                lines.append(f"| {t} - {name} | {s['count']} | {s.get('high', 0)} | {s.get('medium', 0)} | {s.get('low', 0)} |")

        # ASCII 饼图：矛盾类型分布
        pie_data = {f"{t} - {type_names.get(t, t)}": summary.get(t, {}).get('count', 0) for t in ["T1", "T2", "T3", "T4", "T5"]}
        lines.append(self._generate_pie_chart(pie_data, "矛盾类型分布（饼图）"))

        # ASCII 柱状图：按严重等级
        severity_data = {
            "高危": sum(summary.get(t, {}).get('high', 0) for t in ["T1", "T2", "T3", "T4", "T5"]),
            "中危": sum(summary.get(t, {}).get('medium', 0) for t in ["T1", "T2", "T3", "T4", "T5"]),
            "低危": sum(summary.get(t, {}).get('low', 0) for t in ["T1", "T2", "T3", "T4", "T5"])
        }
        lines.append(self._generate_bar_chart(severity_data, "严重等级分布（柱状图）"))

        # 按科室统计
        if self.enriched_data:
            lines.append(f"\n## 按科室统计\n")
            lines.append("| 科室 | 数量 |")
            lines.append("|------|------|")

            dept_counts = {}
            for item in self.enriched_data:
                dept_code = item.get("dept_code", "Unknown")
                dept_name = item.get("dept_name", self._get_dept_name(dept_code))
                dept_counts[dept_name] = dept_counts.get(dept_name, 0) + 1

            for dept_name, count in sorted(dept_counts.items(), key=lambda x: -x[1]):
                lines.append(f"| {dept_name} | {count} |")

        # 按班次统计
        if self.enriched_data:
            lines.append(f"\n## 按时间段统计\n")

            shift_counts = {"白班": 0, "夜班": 0, "周末": 0, "工作日": 0, "未知": 0}
            for item in self.enriched_data:
                shift = item.get("shift", "未知")
                if shift in shift_counts:
                    shift_counts[shift] += 1
                is_weekend = item.get("is_weekend", "未知")
                if is_weekend in shift_counts:
                    shift_counts[is_weekend] += 1

            lines.append("| 时间段 | 数量 |")
            lines.append("|------|------|")
            for shift, count in sorted(shift_counts.items(), key=lambda x: -x[1]):
                if count > 0:
                    lines.append(f"| {shift} | {count} |")

        # ASCII 时间趋势图
        lines.append(self._generate_time_trend(summary))

        return "\n".join(lines)

    def _calc_summary(self) -> dict:
        """从 conflicts 计算汇总统计"""
        summary = {
            "T1": {"count": 0, "high": 0, "medium": 0, "low": 0},
            "T2": {"count": 0, "high": 0, "medium": 0, "low": 0},
            "T3": {"count": 0, "high": 0, "medium": 0, "low": 0},
            "T4": {"count": 0, "high": 0, "medium": 0, "low": 0},
            "T5": {"count": 0, "high": 0, "medium": 0, "low": 0},
            "total": 0
        }

        for c in (self.enriched_data if self.enriched_data else self.conflicts):
            if isinstance(c, dict):
                ct = c.get("conflict_type", "")
                sev = c.get("severity", "low")
            else:
                ct = c.conflict_type
                sev = c.severity

            if ct in summary:
                summary[ct]["count"] += 1
                if sev in summary[ct]:
                    summary[ct][sev] += 1
                summary["total"] += 1

        return summary

    def generate_dept_report(self) -> str:
        """按科室分组输出报告

        Returns:
            Markdown 格式的科室报告
        """
        if not self.enriched_data:
            return "# 科室矛盾报告\n\n无详细数据，请先使用 Detector.add_metadata() 附加元数据。\n"

        lines = []
        lines.append("# 科室矛盾报告\n")
        lines.append(f"\n生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # 按科室分组
        dept_data = {}
        for item in self.enriched_data:
            dept_code = item.get("dept_code", "Unknown")
            dept_name = item.get("dept_name", self._get_dept_name(dept_code))
            if dept_name not in dept_data:
                dept_data[dept_name] = []
            dept_data[dept_name].append(item)

        # ASCII 科室矛盾数量柱状图
        dept_counts = {name: len(items) for name, items in dept_data.items()}
        lines.append(self._generate_bar_chart(dept_counts, "科室矛盾数量分布（柱状图）", max_items=10))

        # 按数量排序
        for dept_name, items in sorted(dept_data.items(), key=lambda x: -len(x[1])):
            lines.append(f"\n## {dept_name}（{len(items)} 条矛盾）\n")

            # 表头
            lines.append("| 序号 | 矛盾类型 | 可疑等级 | 患者ID | 计费时间 | 描述 |")
            lines.append("|------|----------|----------|--------|----------|------|")

            for idx, item in enumerate(items, 1):
                conflict_type = item.get("conflict_type", "N/A")
                severity = item.get("severity", "low")
                patient_id = item.get("patient_id", "N/A")
                charge_time = item.get("charge_time", "N/A")
                description = item.get("description", "N/A")

                if isinstance(charge_time, str):
                    charge_time = pd.to_datetime(charge_time)
                charge_time_str = self._format_time(charge_time)

                severity_display = self._get_severity_display(severity)
                lines.append(f"| {idx} | {conflict_type} | {severity_display} | {patient_id} | {charge_time_str} | {description} |")

        return "\n".join(lines)

    def generate_time_report(self) -> str:
        """按时间段输出报告

        Returns:
            Markdown 格式的时间段报告
        """
        if not self.enriched_data:
            return "# 时间段矛盾报告\n\n无详细数据，请先使用 Detector.add_metadata() 附加元数据。\n"

        lines = []
        lines.append("# 时间段矛盾报告\n")
        lines.append(f"\n生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")

        # 按小时分组
        hour_data = {}
        for item in self.enriched_data:
            charge_hour = item.get("charge_hour")
            if charge_hour is None:
                hour_key = "未知"
            else:
                hour_key = int(charge_hour)
            if hour_key not in hour_data:
                hour_data[hour_key] = []
            hour_data[hour_key].append(item)

        lines.append("\n## 按小时统计\n")
        lines.append("| 小时 | 数量 |")
        lines.append("|------|------|")

        for hour in sorted([k for k in hour_data.keys() if k != "未知"], key=lambda x: (x // 6, x)):
            if hour == "未知":
                continue
            shift_name = "白班(8-18)" if 8 <= hour < 18 else "夜班(18-8)"
            lines.append(f"| {hour}:00 ({shift_name}) | {len(hour_data[hour])} |")

        if "未知" in hour_data:
            lines.append(f"| 未知 | {len(hour_data['未知'])} |")

        # 按班次分组
        lines.append("\n## 按班次统计\n")
        lines.append("| 班次 | 数量 |")
        lines.append("|------|------|")

        shift_data = {}
        for item in self.enriched_data:
            shift = item.get("shift", "未知")
            if shift not in shift_data:
                shift_data[shift] = []
            shift_data[shift].append(item)

        for shift, items in sorted(shift_data.items(), key=lambda x: -len(x[1])):
            lines.append(f"| {shift} | {len(items)} |")

        # 按工作日/周末分组
        lines.append("\n## 按工作日/周末统计\n")
        lines.append("| 类型 | 数量 |")
        lines.append("|------|------|")

        weekday_data = {}
        for item in self.enriched_data:
            is_weekend = item.get("is_weekend", "未知")
            if is_weekend not in weekday_data:
                weekday_data[is_weekend] = []
            weekday_data[is_weekend].append(item)

        for key, items in sorted(weekday_data.items(), key=lambda x: -len(x[1])):
            lines.append(f"| {key} | {len(items)} |")

        return "\n".join(lines)

    def to_csv(self, output_path: str = None) -> str:
        """导出为 CSV

        Args:
            output_path: 输出文件路径

        Returns:
            CSV 内容字符串
        """
        data = self.enriched_data if self.enriched_data else [c.to_dict() if hasattr(c, 'to_dict') else c for c in self.conflicts]

        if not data:
            return ""

        df = pd.DataFrame(data)

        # 格式化时间列
        for col in ["charge_time", "order_time", "execute_time"]:
            if col in df.columns:
                df[col] = df[col].apply(lambda x: self._format_time(x) if pd.notna(x) else "")

        if output_path:
            df.to_csv(output_path, index=False, encoding="utf-8-sig")
            return output_path

        return df.to_csv(index=False, encoding="utf-8-sig")

    def to_json(self, output_path: str = None) -> str:
        """导出为 JSON

        Args:
            output_path: 输出文件路径

        Returns:
            JSON 内容字符串
        """
        data = self.enriched_data if self.enriched_data else [c.to_dict() if hasattr(c, 'to_dict') else c for c in self.conflicts]

        if not data:
            return "{}"

        # 格式化时间
        for item in data:
            for col in ["charge_time", "order_time", "execute_time"]:
                if col in item and item[col] is not None:
                    if isinstance(item[col], (datetime, str)):
                        item[col] = self._format_time(item[col])

        json_str = json.dumps(data, ensure_ascii=False, indent=2, default=str)

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(json_str)
            return output_path

        return json_str

    def save_all_reports(self, output_dir: str) -> dict:
        """保存所有报告到指定目录

        Args:
            output_dir: 输出目录路径

        Returns:
            保存的文件路径字典
        """
        os.makedirs(output_dir, exist_ok=True)

        saved = {}

        # Ledger 报告
        ledger_path = os.path.join(output_dir, "ledger.md")
        with open(ledger_path, "w", encoding="utf-8") as f:
            f.write(self.generate_ledger())
        saved["ledger"] = ledger_path

        # 汇总报告
        summary_path = os.path.join(output_dir, "summary.md")
        with open(summary_path, "w", encoding="utf-8") as f:
            f.write(self.generate_summary_report())
        saved["summary"] = summary_path

        # 科室报告
        dept_path = os.path.join(output_dir, "dept_report.md")
        with open(dept_path, "w", encoding="utf-8") as f:
            f.write(self.generate_dept_report())
        saved["dept_report"] = dept_path

        # 时间段报告
        time_path = os.path.join(output_dir, "time_report.md")
        with open(time_path, "w", encoding="utf-8") as f:
            f.write(self.generate_time_report())
        saved["time_report"] = time_path

        # CSV 导出
        csv_path = os.path.join(output_dir, "conflicts.csv")
        self.to_csv(csv_path)
        saved["csv"] = csv_path

        # JSON 导出
        json_path = os.path.join(output_dir, "conflicts.json")
        self.to_json(json_path)
        saved["json"] = json_path

        return saved
