"""
院感指标SPC告警系统 - HTML可视化报告生成器
生成带交互图表的HTML报告，支持导出PDF
"""

import os
import base64
from datetime import datetime
from typing import List, Dict, Optional
from io import BytesIO
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')  # Non-interactive backend

from src.alert_engine import AlertLevel
from src.spc_engine import SPCResult


class HTMLReportGenerator:
    """HTML报告生成器"""

    def __init__(self):
        self.css_styles = self._get_default_css()

    def _get_default_css(self) -> str:
        """获取默认CSS样式"""
        return """
        <style>
            * {
                margin: 0;
                padding: 0;
                box-sizing: border-box;
            }
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                background: #f5f7fa;
                color: #333;
                line-height: 1.6;
            }
            .container {
                max-width: 1200px;
                margin: 0 auto;
                padding: 20px;
            }
            .header {
                background: linear-gradient(135deg, #4472C4, #5B9BD5);
                color: white;
                padding: 30px;
                border-radius: 10px;
                margin-bottom: 20px;
            }
            .header h1 {
                font-size: 28px;
                margin-bottom: 10px;
            }
            .header .meta {
                opacity: 0.9;
                font-size: 14px;
            }
            .controls {
                background: white;
                padding: 20px;
                border-radius: 10px;
                margin-bottom: 20px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            .controls select {
                padding: 10px 15px;
                border: 1px solid #ddd;
                border-radius: 5px;
                font-size: 14px;
                min-width: 200px;
            }
            .summary-cards {
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
                gap: 15px;
                margin-bottom: 20px;
            }
            .card {
                background: white;
                padding: 20px;
                border-radius: 10px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            .card.critical { border-left: 4px solid #FF0000; }
            .card.warning { border-left: 4px solid #FFC000; }
            .card.info { border-left: 4px solid #92D050; }
            .card .count {
                font-size: 36px;
                font-weight: bold;
            }
            .card .label {
                color: #666;
                font-size: 14px;
            }
            .chart-section {
                background: white;
                padding: 20px;
                border-radius: 10px;
                margin-bottom: 20px;
                box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            }
            .chart-section h2 {
                color: #4472C4;
                margin-bottom: 15px;
            }
            .chart-container {
                text-align: center;
            }
            .chart-container img {
                max-width: 100%;
                height: auto;
            }
            table {
                width: 100%;
                border-collapse: collapse;
            }
            th {
                background: #4472C4;
                color: white;
                padding: 12px;
                text-align: left;
                cursor: pointer;
            }
            th:hover {
                background: #5B9BD5;
            }
            td {
                padding: 12px;
                border-bottom: 1px solid #eee;
            }
            tr:hover {
                background: #f5f7fa;
            }
            .level-badge {
                display: inline-block;
                padding: 4px 10px;
                border-radius: 15px;
                font-size: 12px;
                font-weight: bold;
                color: white;
            }
            .level-critical { background: #FF0000; }
            .level-warning { background: #FFC000; }
            .level-info { background: #92D050; }
            .footer {
                text-align: center;
                color: #666;
                font-size: 12px;
                margin-top: 30px;
                padding: 20px;
            }
            @media print {
                body { background: white; }
                .controls { display: none; }
                .card { box-shadow: none; border: 1px solid #ddd; }
                .chart-section { break-inside: avoid; }
            }
        </style>
        """

    def _get_level_badge_html(self, level_str: str) -> str:
        """获取告警级别徽章HTML"""
        level_classes = {
            'critical': 'level-critical',
            'warning': 'level-warning',
            'info': 'level-info'
        }
        level_labels = {
            'critical': '严重',
            'warning': '警告',
            'info': '提示'
        }
        class_name = level_classes.get(level_str, 'level-info')
        label = level_labels.get(level_str, level_str)
        return f'<span class="level-badge {class_name}">{label}</span>'

    def _get_level_value(self, alert) -> str:
        """从Alert或AlertRecord对象提取level值字符串"""
        if hasattr(alert, 'alert_level'):
            level = alert.alert_level
        elif hasattr(alert, 'level'):
            level = alert.level
        else:
            return 'info'
        return level.value if hasattr(level, 'value') else str(level)

    def _generate_summary_cards(self, alerts: List) -> str:
        """生成汇总卡片HTML"""
        counts = {'critical': 0, 'warning': 0, 'info': 0}
        for alert in alerts:
            level_str = self._get_level_value(alert)
            if level_str in counts:
                counts[level_str] += 1

        html = '<div class="summary-cards">'
        html += f'''
            <div class="card critical">
                <div class="count">{counts['critical']}</div>
                <div class="label">严重告警</div>
            </div>
            <div class="card warning">
                <div class="count">{counts['warning']}</div>
                <div class="label">警告告警</div>
            </div>
            <div class="card info">
                <div class="count">{counts['info']}</div>
                <div class="label">提示信息</div>
            </div>
        '''
        html += '</div>'
        return html

    def _generate_alerts_table(self, alerts: List) -> str:
        """生成告警表格HTML"""
        if not alerts:
            return '<p>无告警记录</p>'

        html = '''
        <table id="alertsTable">
            <thead>
                <tr>
                    <th onclick="sortTable(0)">告警级别</th>
                    <th onclick="sortTable(1)">指标</th>
                    <th onclick="sortTable(2)">科室</th>
                    <th onclick="sortTable(3)">日期</th>
                    <th onclick="sortTable(4)">数值(‰)</th>
                    <th onclick="sortTable(5)">描述</th>
                    <th onclick="sortTable(6)">建议</th>
                </tr>
            </thead>
            <tbody>
        '''

        for alert in alerts:
            level_str = self._get_level_value(alert)
            badge = self._get_level_badge_html(level_str)
            html += f'''
                <tr>
                    <td>{badge}</td>
                    <td>{alert.indicator}</td>
                    <td>{alert.dept}</td>
                    <td>{alert.date}</td>
                    <td>{alert.value:.2f}</td>
                    <td>{alert.description}</td>
                    <td>{alert.suggestion}</td>
                </tr>
            '''

        html += '</tbody></table>'
        return html

    def _generate_dept_selector(self, alerts: List) -> str:
        """生成科室选择下拉菜单"""
        depts = set(alert.dept for alert in alerts)
        options = '<option value="all">全部科室</option>'
        for dept in sorted(depts):
            options += f'<option value="{dept}">{dept}</option>'

        return f'''
        <select id="deptFilter" onchange="filterByDept(this.value)">
            {options}
        </select>
        '''

    def _generate_chart(self, spc_result: SPCResult, indicator: str, dept: str) -> str:
        """生成SPC控制图PNG并返回base64编码"""
        if not spc_result or not spc_result.data_points:
            return ''

        fig, ax = plt.subplots(figsize=(10, 5))

        # 绘制数据点
        ax.plot(range(len(spc_result.data_points)), spc_result.data_points,
                'b-', marker='o', markersize=4, label='数据')

        # 绘制均值线
        ax.axhline(y=spc_result.mean, color='green', linestyle='-', linewidth=2, label=f'均值 ({spc_result.mean:.2f})')

        # 绘制控制限
        ax.axhline(y=spc_result.ucl, color='red', linestyle='--', linewidth=1.5, label=f'UCL ({spc_result.ucl:.2f})')
        ax.axhline(y=spc_result.lcl, color='red', linestyle='--', linewidth=1.5, label=f'LCL ({spc_result.lcl:.2f})')

        # 标记超出控制限的点
        for i, (val, date) in enumerate(zip(spc_result.data_points, spc_result.dates or [])):
            if val > spc_result.ucl or val < spc_result.lcl:
                ax.scatter(i, val, color='red', s=100, marker='^', zorder=5)

        ax.set_xlabel('时间')
        ax.set_ylabel('感染率(‰)')
        ax.set_title(f'{indicator} - {dept} SPC控制图')
        ax.legend(loc='upper right')
        ax.grid(True, alpha=0.3)

        # 设置中文字体
        plt.rcParams['font.sans-serif'] = ['Microsoft YaHei', 'SimHei', 'Arial Unicode MS']
        plt.rcParams['axes.unicode_minus'] = False

        plt.tight_layout()

        # 保存到BytesIO
        buffer = BytesIO()
        plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight')
        plt.close(fig)

        buffer.seek(0)
        img_base64 = base64.b64encode(buffer.read()).decode('utf-8')
        return f'data:image/png;base64,{img_base64}'

    def generate_html(self, alerts: List, output_path: str,
                      charts: Dict = None, spc_results: Dict = None) -> None:
        """
        生成HTML报告

        Args:
            alerts: 告警列表
            output_path: 输出HTML文件路径
            charts: 图表字典 {f'{indicator}_{dept}': image_path}
            spc_results: SPC结果字典 {f'{indicator}_{dept}': SPCResult}
        """
        # 生成页面组件
        summary_cards = self._generate_summary_cards(alerts)
        alerts_table = self._generate_alerts_table(alerts)
        dept_selector = self._generate_dept_selector(alerts)

        # 生成图表HTML
        charts_html = ''
        if spc_results:
            charts_html = '<div class="chart-section"><h2>SPC控制图</h2><div class="chart-container">'
            for key, spc_result in spc_results.items():
                if spc_result and spc_result.data_points:
                    parts = key.split('_', 1)
                    indicator = parts[0] if parts else key
                    dept = parts[1] if len(parts) > 1 else ''
                    chart_img = self._generate_chart(spc_result, indicator, dept)
                    if chart_img:
                        charts_html += f'<img src="{chart_img}" alt="{key}控制图" style="margin:10px;"/>'
            charts_html += '</div></div>'

        # JavaScript
        js_code = '''
        <script>
        function sortTable(colIndex) {
            var table = document.getElementById('alertsTable');
            var tbody = table.querySelector('tbody');
            var rows = Array.from(tbody.querySelectorAll('tr'));

            var sortedRows = rows.sort(function(a, b) {
                var aVal = a.cells[colIndex].textContent.trim();
                var bVal = b.cells[colIndex].textContent.trim();
                return aVal.localeCompare(bVal);
            });

            // 反转排序
            if (table.dataset.sortDir === 'asc') {
                sortedRows.reverse();
                table.dataset.sortDir = 'desc';
            } else {
                table.dataset.sortDir = 'asc';
            }

            tbody.innerHTML = '';
            sortedRows.forEach(function(row) {
                tbody.appendChild(row);
            });
        }

        function filterByDept(dept) {
            var table = document.getElementById('alertsTable');
            var tbody = table.querySelector('tbody');
            var rows = tbody.querySelectorAll('tr');

            rows.forEach(function(row) {
                var rowDept = row.cells[2].textContent;
                if (dept === 'all' || rowDept === dept) {
                    row.style.display = '';
                } else {
                    row.style.display = 'none';
                }
            });
        }
        </script>
        '''

        # 组装完整HTML
        html = f'''<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>院感指标SPC告警报告</title>
    {self.css_styles}
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>院感指标SPC告警报告</h1>
            <div class="meta">
                生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
            </div>
        </div>

        <div class="controls">
            科室筛选: {dept_selector}
        </div>

        {summary_cards}

        {charts_html}

        <div class="chart-section">
            <h2>告警明细</h2>
            {alerts_table}
        </div>

        <div class="footer">
            <p>院感指标SPC告警系统 - 自动生成</p>
        </div>
    </div>

    {js_code}
</body>
</html>'''

        # 确保目录存在
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html)