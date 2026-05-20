"""
院感指标SPC告警系统 - 报告生成模块
支持生成文本/CSV/Markdown格式告警报告
"""

from typing import List, Dict, Union
from dataclasses import dataclass
from datetime import datetime
from src.alert_engine import AlertLevel
import csv
import json
import os


@dataclass
class AlertRecord:
    """告警记录数据类"""
    alert_level: AlertLevel
    indicator: str
    dept: str
    date: str
    value: float
    description: str
    suggestion: str


class ReportGenerator:
    """报告生成器类"""

    def __init__(self):
        self.level_priority = {
            'critical': 3,
            'warning': 2,
            'info': 1
        }

    def _get_level_value(self, alert) -> str:
        """从Alert或AlertRecord对象提取level值字符串"""
        if hasattr(alert, 'alert_level'):
            level = alert.alert_level
        elif hasattr(alert, 'level'):
            level = alert.level
        else:
            return 'info'
        return level.value if hasattr(level, 'value') else str(level)

    def _get_level_tag(self, level) -> str:
        """获取告警级别标签"""
        level_str = str(level.value) if hasattr(level, 'value') else str(level)
        tags = {
            'critical': '[严重]',
            'warning': '[警告]',
            'info': '[提示]'
        }
        return tags.get(level_str, '[未知]')

    def generate_text_report(self, alerts: List) -> str:
        """生成格式化的文本告警清单"""
        if not alerts:
            return "无告警记录"

        # 按级别排序
        sorted_alerts = sorted(
            alerts,
            key=lambda a: self.level_priority.get(self._get_level_value(a), 0),
            reverse=True
        )

        lines = []
        lines.append("=" * 60)
        lines.append("院感指标SPC告警报告")
        lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("=" * 60)
        lines.append("")

        # 按科室分组
        dept_groups = {}
        for alert in sorted_alerts:
            if alert.dept not in dept_groups:
                dept_groups[alert.dept] = []
            dept_groups[alert.dept].append(alert)

        for dept, dept_alerts in dept_groups.items():
            lines.append(f"\n【科室】{dept}")
            lines.append("-" * 40)

            for alert in dept_alerts:
                level_tag = self._get_level_tag(
                    alert.alert_level if hasattr(alert, 'alert_level') else alert.level
                )
                lines.append(f"{level_tag} [{alert.indicator}] {alert.date}")
                lines.append(f"  数值: {alert.value:.2f}‰")
                lines.append(f"  描述: {alert.description}")
                lines.append(f"  建议: {alert.suggestion}")
                lines.append("")

        lines.append("=" * 60)
        lines.append(f"共 {len(sorted_alerts)} 条告警")
        lines.append("=" * 60)

        return "\n".join(lines)

    def generate_csv_report(self, alerts: List, output_path: str) -> None:
        """导出CSV格式"""
        if not alerts:
            # 创建空文件
            with open(output_path, 'w', newline='', encoding='utf-8') as f:
                writer = csv.writer(f)
                writer.writerow(['level', 'indicator', 'dept', 'date', 'value', 'description', 'suggestion'])
            return

        with open(output_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow(['level', 'indicator', 'dept', 'date', 'value', 'description', 'suggestion'])

            for alert in alerts:
                level_str = self._get_level_value(alert)
                writer.writerow([
                    level_str,
                    alert.indicator,
                    alert.dept,
                    alert.date,
                    f"{alert.value:.2f}",
                    alert.description,
                    alert.suggestion
                ])

    def generate_markdown_report(self, alerts: List, output_path: str,
                                 comparison_data: Dict = None) -> None:
        """导出Markdown格式

        Args:
            alerts: 告警列表
            output_path: 输出路径
            comparison_data: 对比数据（Dict，包含 periods 和 changes）
        """
        if not alerts and not comparison_data:
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write("# 院感指标SPC告警报告\n\n无告警记录\n")
            return

        lines = []
        lines.append("# 院感指标SPC告警报告")
        lines.append("")
        lines.append(f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        lines.append("")

        # 如果有对比数据，先输出对比部分
        if comparison_data and comparison_data.get('changes'):
            lines.append("## 历史数据对比")
            lines.append("")
            lines.append(f"**本期**: {comparison_data.get('current_period', 'N/A')}  |  **上期**: {comparison_data.get('previous_period', 'N/A')}")
            lines.append("")
            lines.append("| 科室 | 指标 | 本期均值(‰) | 上期均值(‰) | 变化值 | 变化率(%) | 趋势 |")
            lines.append("|------|------|-------------|-------------|--------|-----------|------|")

            for change in comparison_data['changes']:
                trend = change.get('trend', '→')
                current_rate = change.get('avg_rate', 0)
                previous_rate = change.get('previous_rate', 0)
                change_val = change.get('change_value', 0)
                change_pct = change.get('change_percent', 0)
                lines.append(f"| {change.get('dept', '')} | {change.get('indicator', '')} | "
                           f"{current_rate:.2f} | {previous_rate:.2f} | {change_val:+.2f} | {change_pct:+.1f}% | {trend} |")
            lines.append("")

        # 告警部分
        if alerts:
            # 按级别分组
            level_groups = {'critical': [], 'warning': [], 'info': []}

            for alert in alerts:
                level_str = self._get_level_value(alert)
                if level_str in level_groups:
                    level_groups[level_str].append(alert)

            # 输出各级别告警
            for level_name in ['critical', 'warning', 'info']:
                alerts_in_level = level_groups[level_name]
                if not alerts_in_level:
                    continue

                level_title = {
                    'critical': '## 严重告警 (Critical)',
                    'warning': '## 警告告警 (Warning)',
                    'info': '## 提示信息 (Info)'
                }

                lines.append(level_title[level_name])
                lines.append("")
                lines.append("| 科室 | 指标 | 日期 | 数值 | 描述 | 建议 |")
                lines.append("|------|------|------|------|------|------|")

                for alert in alerts_in_level:
                    lines.append(f"| {alert.dept} | {alert.indicator} | {alert.date} | {alert.value:.2f}‰ | {alert.description} | {alert.suggestion} |")

                lines.append("")

            # 汇总
            lines.append("## 告警汇总")
            lines.append("")
            lines.append(f"- 严重告警: {len(level_groups['critical'])} 条")
            lines.append(f"- 警告告警: {len(level_groups['warning'])} 条")
            lines.append(f"- 提示信息: {len(level_groups['info'])} 条")
            lines.append(f"- **总计: {len(alerts)} 条**")
        else:
            lines.append("无告警记录")

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines))

    def generate_dept_summary(self, alerts: List) -> Dict[str, Dict]:
        """按科室汇总告警数量和级别"""
        summary = {}

        for alert in alerts:
            if alert.dept not in summary:
                summary[alert.dept] = {
                    'total': 0,
                    'critical': 0,
                    'warning': 0,
                    'info': 0
                }

            summary[alert.dept]['total'] += 1

            level_str = self._get_level_value(alert)
            if level_str == 'critical':
                summary[alert.dept]['critical'] += 1
            elif level_str == 'warning':
                summary[alert.dept]['warning'] += 1
            else:
                summary[alert.dept]['info'] += 1

        return summary

    def generate_comparison_report(self, data, current_period: str, previous_period: str) -> Dict:
        """
        生成历史数据对比报告
        计算环比变化

        Args:
            data: pandas DataFrame，包含 date, indicator, rate, dept 列
            current_period: 本期标识（如 '2026-06' 或 '6月'）
            previous_period: 上期标识（如 '2026-05' 或 '5月'）

        Returns:
            Dict: 包含对比数据的字典，包含 changes 列表（每项有 dept, indicator, current_rate, previous_rate, change_value, change_percent, trend）
        """
        import pandas as pd

        result = {
            'current_period': current_period,
            'previous_period': previous_period,
            'changes': [],
            'summary': {}
        }

        if data is None or data.empty:
            return result

        # 确保日期列是datetime类型
        if 'date' not in data.columns:
            return result

        df = data.copy()
        df['date'] = pd.to_datetime(df['date'], errors='coerce')
        df = df.dropna(subset=['date'])

        if df.empty:
            return result

        # 根据数据的时间范围自动分割为两个时期
        # 假设数据按时间顺序排列，后半部分为本期，前半部分为上期
        unique_dates = sorted(df['date'].unique())
        n = len(unique_dates)

        if n < 2:
            # 数据不足，无法比较，只返回当前数据统计
            grouped = df.groupby(['dept', 'indicator']).agg({'rate': 'mean'}).reset_index()
            changes = []
            for _, row in grouped.iterrows():
                changes.append({
                    'dept': row['dept'],
                    'indicator': row['indicator'],
                    'avg_rate': round(row['rate'], 4),
                    'previous_rate': 0,
                    'change_value': 0,
                    'change_percent': 0,
                    'trend': '→'
                })
            result['changes'] = changes
            return result

        # 将数据分成两部分
        mid = n // 2
        previous_dates = unique_dates[:mid]
        current_dates = unique_dates[mid:]

        # 过滤出两个时期的数据
        df_previous = df[df['date'].isin(previous_dates)]
        df_current = df[df['date'].isin(current_dates)]

        # 计算每个时期的均值
        if not df_previous.empty:
            grouped_previous = df_previous.groupby(['dept', 'indicator']).agg({'rate': 'mean'}).reset_index()
            grouped_previous.columns = ['dept', 'indicator', 'previous_rate']
        else:
            grouped_previous = pd.DataFrame(columns=['dept', 'indicator', 'previous_rate'])

        if not df_current.empty:
            grouped_current = df_current.groupby(['dept', 'indicator']).agg({'rate': 'mean'}).reset_index()
            grouped_current.columns = ['dept', 'indicator', 'current_rate']
        else:
            grouped_current = pd.DataFrame(columns=['dept', 'indicator', 'current_rate'])

        # 合并两期数据
        if grouped_previous.empty:
            grouped_previous = pd.DataFrame(columns=['dept', 'indicator', 'previous_rate'])
        if grouped_current.empty:
            grouped_current = pd.DataFrame(columns=['dept', 'indicator', 'current_rate'])

        # 合并
        merged = pd.merge(grouped_current, grouped_previous, on=['dept', 'indicator'], how='outer')
        merged = merged.fillna(0)

        # 计算变化
        changes = []
        for _, row in merged.iterrows():
            current_val = row.get('current_rate', 0) or 0
            previous_val = row.get('previous_rate', 0) or 0

            trend, change_val, change_pct = self._detect_trend(current_val, previous_val)

            changes.append({
                'dept': row['dept'],
                'indicator': row['indicator'],
                'avg_rate': round(current_val, 4),
                'previous_rate': round(previous_val, 4),
                'change_value': change_val,
                'change_percent': change_pct,
                'trend': trend
            })

        result['changes'] = changes

        # 计算汇总
        if changes:
            total_current = sum(c['avg_rate'] for c in changes) / len(changes) if changes else 0
            total_previous = sum(c['previous_rate'] for c in changes) / len(changes) if changes else 0
            overall_trend, overall_change, overall_pct = self._detect_trend(total_current, total_previous)

            result['summary'] = {
                'total_indicators': len(changes),
                'avg_rate': round(total_current, 4),
                'previous_avg_rate': round(total_previous, 4),
                'overall_change': overall_change,
                'overall_change_percent': overall_pct,
                'overall_trend': overall_trend,
                'depts': list(set(c['dept'] for c in changes)),
                'indicators': list(set(c['indicator'] for c in changes))
            }

        return result

    def _detect_trend(self, current: float, previous: float, threshold: float = 0.01) -> tuple:
        """
        检测趋势方向和幅度

        Args:
            current: 本期值
            previous: 上期值
            threshold: 变化阈值（默认1%）

        Returns:
            tuple: (趋势符号, 变化值, 变化百分比)
        """
        if previous == 0:
            return '→', 0.0, 0.0

        change_value = current - previous
        change_percent = (change_value / previous) * 100

        if change_percent > threshold:
            trend = '↑'  # 上升
        elif change_percent < -threshold:
            trend = '↓'  # 下降
        else:
            trend = '→'  # 持平

        return trend, round(change_value, 4), round(change_percent, 2)

    def generate_excel_report(self, alerts: List, output_path: str,
                              dept_summary: Dict = None, raw_data=None,
                              comparison_data: Dict = None) -> None:
        """导出Excel格式告警报告

        Args:
            alerts: 告警列表
            output_path: 输出路径
            dept_summary: 科室汇总数据
            raw_data: 原始数据（DataFrame）
            comparison_data: 对比数据（Dict，包含 periods 和 changes）
        """
        from openpyxl import Workbook
        from openpyxl.styles import Font, Alignment, PatternFill, Border, Side
        from openpyxl.utils import get_column_letter

        wb = Workbook()

        # Sheet1: 告警总表
        ws_alerts = wb.active
        ws_alerts.title = "告警总表"

        # 设置表头样式
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_font = Font(color="FFFFFF", bold=True)
        border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        headers = ['告警级别', '指标', '科室', '日期', '数值(‰)', '描述', '建议']
        for col, header in enumerate(headers, 1):
            cell = ws_alerts.cell(row=1, column=col, value=header)
            cell.fill = header_fill
            cell.font = header_font
            cell.border = border
            cell.alignment = Alignment(horizontal='center', vertical='center')

        # 填充数据
        level_fills = {
            'critical': PatternFill(start_color="FF0000", end_color="FF0000", fill_type="solid"),
            'warning': PatternFill(start_color="FFC000", end_color="FFC000", fill_type="solid"),
            'info': PatternFill(start_color="92D050", end_color="92D050", fill_type="solid")
        }

        for row, alert in enumerate(alerts, 2):
            level_str = self._get_level_value(alert)
            ws_alerts.cell(row=row, column=1, value=level_str).border = border
            ws_alerts.cell(row=row, column=2, value=alert.indicator).border = border
            ws_alerts.cell(row=row, column=3, value=alert.dept).border = border
            ws_alerts.cell(row=row, column=4, value=alert.date).border = border
            ws_alerts.cell(row=row, column=5, value=alert.value).border = border
            ws_alerts.cell(row=row, column=6, value=alert.description).border = border
            ws_alerts.cell(row=row, column=7, value=alert.suggestion).border = border

            # 按级别着色
            if level_str in level_fills:
                for col in range(1, 8):
                    ws_alerts.cell(row=row, column=col).fill = level_fills[level_str]

        # 设置列宽
        col_widths = [12, 10, 10, 12, 10, 40, 40]
        for col, width in enumerate(col_widths, 1):
            ws_alerts.column_dimensions[get_column_letter(col)].width = width

        # Sheet2: 分科室汇总
        if dept_summary:
            ws_summary = wb.create_sheet("分科室汇总")
            summary_headers = ['科室', '总计', '严重', '警告', '提示']
            for col, header in enumerate(summary_headers, 1):
                cell = ws_summary.cell(row=1, column=col, value=header)
                cell.fill = header_fill
                cell.font = header_font
                cell.border = border
                cell.alignment = Alignment(horizontal='center', vertical='center')

            for row, (dept, stats) in enumerate(dept_summary.items(), 2):
                ws_summary.cell(row=row, column=1, value=dept).border = border
                ws_summary.cell(row=row, column=2, value=stats['total']).border = border
                ws_summary.cell(row=row, column=3, value=stats['critical']).border = border
                ws_summary.cell(row=row, column=4, value=stats['warning']).border = border
                ws_summary.cell(row=row, column=5, value=stats['info']).border = border

            for col in range(1, 6):
                ws_summary.column_dimensions[get_column_letter(col)].width = 12

        # Sheet3: 原始数据
        if raw_data is not None:
            ws_raw = wb.create_sheet("原始数据")
            # 假设raw_data是pandas DataFrame或类似结构
            if hasattr(raw_data, 'columns'):
                # DataFrame
                for col, header in enumerate(raw_data.columns, 1):
                    cell = ws_raw.cell(row=1, column=col, value=str(header))
                    cell.fill = header_fill
                    cell.font = header_font
                    cell.border = border
                for row_idx, row_data in enumerate(raw_data.values, 2):
                    for col_idx, value in enumerate(row_data, 1):
                        ws_raw.cell(row=row_idx, column=col_idx, value=value).border = border
            elif isinstance(raw_data, list) and len(raw_data) > 0:
                # 列表数据
                first_row = raw_data[0]
                if isinstance(first_row, dict):
                    for col, header in enumerate(first_row.keys(), 1):
                        cell = ws_raw.cell(row=1, column=col, value=str(header))
                        cell.fill = header_fill
                        cell.font = header_font
                        cell.border = border
                    for row_idx, row_data in enumerate(raw_data, 2):
                        for col_idx, (key, value) in enumerate(row_data.items(), 1):
                            ws_raw.cell(row=row_idx, column=col_idx, value=value).border = border

        # Sheet4: 历史对比
        if comparison_data and comparison_data.get('changes'):
            ws_compare = wb.create_sheet("历史对比")

            # 表头
            compare_headers = ['科室', '指标', '本期均值(‰)', '上期均值(‰)', '变化值', '变化率(%)', '趋势']
            for col, header in enumerate(compare_headers, 1):
                cell = ws_compare.cell(row=1, column=col, value=header)
                cell.fill = header_fill
                cell.font = header_font
                cell.border = border
                cell.alignment = Alignment(horizontal='center', vertical='center')

            # 趋势样式
            trend_fills = {
                '↑': PatternFill(start_color="FF6B6B", end_color="FF6B6B", fill_type="solid"),  # 上升-红色
                '↓': PatternFill(start_color="4ECDC4", end_color="4ECDC4", fill_type="solid"),  # 下降-绿色
                '→': PatternFill(start_color="95A5A6", end_color="95A5A6", fill_type="solid")   # 持平-灰色
            }

            for row_idx, change in enumerate(comparison_data['changes'], 2):
                trend = change.get('trend', '→')
                ws_compare.cell(row=row_idx, column=1, value=change.get('dept', '')).border = border
                ws_compare.cell(row=row_idx, column=2, value=change.get('indicator', '')).border = border
                ws_compare.cell(row=row_idx, column=3, value=change.get('avg_rate', 0)).border = border
                ws_compare.cell(row=row_idx, column=4, value=change.get('previous_rate', 0)).border = border
                ws_compare.cell(row=row_idx, column=5, value=change.get('change_value', 0)).border = border
                ws_compare.cell(row=row_idx, column=6, value=change.get('change_percent', 0)).border = border
                cell = ws_compare.cell(row=row_idx, column=7, value=trend)
                cell.border = border
                cell.alignment = Alignment(horizontal='center')
                if trend in trend_fills:
                    cell.fill = trend_fills[trend]

            # 设置列宽
            col_widths = [12, 10, 14, 14, 10, 12, 8]
            for col, width in enumerate(col_widths, 1):
                ws_compare.column_dimensions[get_column_letter(col)].width = width

        # 确保目录存在
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)
        wb.save(output_path)

    def generate_suggestion(self, alert) -> str:
        """根据告警类型自动生成建议"""
        level_str = self._get_level_value(alert)
        alert_type = getattr(alert, 'alert_type', 'unknown')

        suggestions = {
            ('critical', 'single_violation'): '立即关注，检查是否爆发感染事件',
            ('critical', 'sustained_high'): '感染率持续偏高，建议深入分析原因',
            ('warning', 'consecutive_rise'): '检查是否存在感染风险因素',
            ('warning', 'sustained_low'): '关注感染率持续偏高低原因',
            ('info', 'consecutive_fall'): '保持当前感染控制措施',
            ('info', 'sustained_low'): '保持当前措施',
        }

        key = (level_str, alert_type)
        return suggestions.get(key, '持续监测感染率变化')