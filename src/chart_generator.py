"""
院感指标SPC告警系统 - SPC可视化图表生成
基于matplotlib生成控制图
"""

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import numpy as np
from typing import List, Optional, Dict, Any
from datetime import datetime
import os
import matplotlib

# 设置中文字体支持
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'DejaVu Sans', 'Arial Unicode MS']
plt.rcParams['axes.unicode_minus'] = False


class SPCChartGenerator:
    """SPC控制图生成器"""

    def __init__(self, figsize: tuple = (12, 6), dpi: int = 100,
                 style_config: Optional[Dict[str, Any]] = None):
        self.figsize = figsize
        self.dpi = dpi
        self.style_config = style_config or {}
        self.colors = {
            'mean_line': self.style_config.get('mean_line', '#2196F3'),
            'ucl_line': self.style_config.get('ucl_line', '#F44336'),
            'lcl_line': self.style_config.get('lcl_line', '#F44336'),
            'data_line': self.style_config.get('data_line', '#333333'),
            'alert_above': self.style_config.get('alert_above', '#F44336'),
            'alert_below': self.style_config.get('alert_below', '#9C27B0'),
            'consecutive_rise': self.style_config.get('consecutive_rise', '#FF9800'),
            'consecutive_fall': self.style_config.get('consecutive_fall', '#4CAF50'),
            'sustained': self.style_config.get('sustained', '#FF5722'),
            'background': self.style_config.get('background', '#FAFAFA'),
            'trend_line': self.style_config.get('trend_line', '#607D8B'),
        }

    def generate_chart(self, data: List[float], spc_result, alerts: List[Any],
                       title: str, dates: Optional[List[str]] = None,
                       output_path: Optional[str] = None,
                       show_trend: bool = False,
                       show_annotation: bool = False) -> plt.Figure:
        """
        生成SPC控制图

        Args:
            data: 数据点列表
            spc_result: SPCResult对象，包含mean, std, ucl, lcl
            alerts: 告警列表
            title: 图表标题
            dates: 日期列表（可选）
            output_path: 输出路径（可选）
        """
        fig, ax = plt.subplots(figsize=self.figsize, dpi=self.dpi)
        fig.patch.set_facecolor(self.colors['background'])
        ax.set_facecolor(self.colors['background'])

        # 生成x轴索引
        x = np.arange(len(data))

        # 处理日期标签
        if dates:
            date_labels = dates
        else:
            date_labels = [str(i + 1) for i in range(len(data))]

        # 绘制数据折线
        ax.plot(x, data, color=self.colors['data_line'],
                linewidth=1.5, marker='o', markersize=4,
                label='感染率‰', zorder=5)

        # 绘制均值线
        ax.axhline(y=spc_result.mean, color=self.colors['mean_line'],
                   linestyle='-', linewidth=2, label=f'均值 ({spc_result.mean:.2f}‰)', zorder=4)

        # 绘制UCL控制限
        ax.axhline(y=spc_result.ucl, color=self.colors['ucl_line'],
                   linestyle='--', linewidth=1.5, label=f'UCL ({spc_result.ucl:.2f}‰)', zorder=4)

        # 绘制LCL控制限
        ax.axhline(y=spc_result.lcl, color=self.colors['lcl_line'],
                   linestyle='--', linewidth=1.5, label=f'LCL ({spc_result.lcl:.2f}‰)', zorder=4)

        # 高亮告警点
        self._highlight_alerts(ax, data, alerts, x)

        # 填充控制区域背景
        ax.fill_between(x, spc_result.lcl, spc_result.ucl,
                        alpha=0.1, color=self.colors['mean_line'])

        # 添加趋势线
        if show_trend:
            self._add_trend_line(ax, data)

        # 添加告警标注框
        if show_annotation and alerts:
            self._add_alert_annotation(ax, data, alerts, x, dates)

        # 设置标题和标签
        ax.set_title(title, fontsize=14, fontweight='bold', pad=15)
        ax.set_xlabel('时间', fontsize=11)
        ax.set_ylabel('感染率‰', fontsize=11)

        # 设置x轴刻度
        step = max(1, len(date_labels) // 12)
        ax.set_xticks(x[::step])
        ax.set_xticklabels([date_labels[i] for i in range(0, len(date_labels), step)],
                          rotation=45, ha='right')

        # 添加网格
        ax.grid(True, alpha=0.3, linestyle=':')
        ax.set_axisbelow(True)

        # 添加图例
        self._add_legend(ax)

        # 调整布局
        plt.tight_layout()

        # 保存图表
        if output_path:
            self._save_chart(fig, output_path)

        return fig

    def generate_grouped_chart(self, df, spc_results: Dict[str, Any],
                                 alerts: List[Any], output_dir: str,
                                 chart_config: Optional[Dict] = None,
                                 show_trend: bool = False,
                                 show_annotation: bool = False):
        """
        生成按科室/指标分组的多个图表

        Args:
            df: 数据DataFrame
            spc_results: 按组分的SPC结果字典
            alerts: 告警列表
            output_dir: 输出目录
            chart_config: 图表配置（可选）
            show_trend: 是否显示趋势线
            show_annotation: 是否显示告警标注框
        """
        os.makedirs(output_dir, exist_ok=True)

        # 按科室和指标分组生成图表
        for (dept, indicator), group_df in df.groupby(['科室', '指标']):
            data = group_df['感染率‰'].tolist()
            dates = group_df['日期'].tolist()

            key = f"{dept}_{indicator}"
            spc_result = spc_results.get(key)

            if spc_result is None:
                continue

            # 筛选该组告警
            group_alerts = [a for a in alerts
                          if a.dept == dept and a.indicator == indicator]

            title = f'{indicator} - {dept} 感染率SPC控制图'
            filename = f'{indicator}_{dept}.png'.replace('/', '_')
            output_path = os.path.join(output_dir, filename)

            self.generate_chart(
                data=data,
                spc_result=spc_result,
                alerts=group_alerts,
                title=title,
                dates=dates,
                output_path=output_path,
                show_trend=show_trend,
                show_annotation=show_annotation
            )

    def _highlight_alerts(self, ax, data: List[float], alerts: List[Any],
                          x: np.ndarray):
        """高亮告警点"""
        if not alerts:
            return

        # 创建索引到告警类型的映射
        alert_positions = {}
        for alert in alerts:
            if hasattr(alert, 'date'):
                # 尝试通过日期匹配索引
                continue
            else:
                # 假设alert对象有date属性，格式为字符串
                for i, val in enumerate(data):
                    if i not in alert_positions:
                        alert_positions[i] = []
                    alert_positions[i].append(alert)

        # 通过日期列表匹配（简单匹配最后一个匹配的告警）
        for i, val in enumerate(data):
            for alert in alerts:
                if not hasattr(alert, 'date'):
                    continue
                # 简化处理：使用告警的date属性进行简单匹配
                alert_type = getattr(alert, 'alert_type', 'unknown')
                level = getattr(alert, 'level', None)

                if alert_type == 'single_violation':
                    if val > getattr(alert, 'value', val):
                        ax.scatter(i, val, color=self.colors['alert_above'],
                                  marker='v', s=150, zorder=10, edgecolors='black', linewidths=1)
                    elif val < getattr(alert, 'value', val):
                        ax.scatter(i, val, color=self.colors['alert_below'],
                                  marker='^', s=150, zorder=10, edgecolors='black', linewidths=1)
                elif alert_type == 'consecutive_rise':
                    ax.scatter(i, val, color=self.colors['consecutive_rise'],
                              marker='^', s=150, zorder=10, edgecolors='black', linewidths=1)
                elif alert_type == 'consecutive_fall':
                    ax.scatter(i, val, color=self.colors['consecutive_fall'],
                              marker='v', s=150, zorder=10, edgecolors='black', linewidths=1)
                elif 'sustained' in alert_type:
                    ax.scatter(i, val, color=self.colors['sustained'],
                              marker='s', s=150, zorder=10, edgecolors='black', linewidths=1)

    def _add_trend_line(self, ax, data: List[float]):
        """添加线性回归趋势线"""
        x = np.arange(len(data))
        # 使用numpy polyfit进行线性拟合
        coeffs = np.polyfit(x, data, 1)
        trend_line = np.polyval(coeffs, x)

        # 绘制趋势线
        ax.plot(x, trend_line, color=self.colors['trend_line'],
                linestyle='-.', linewidth=2, alpha=0.8,
                label=f'趋势线 (斜率={coeffs[0]:.4f})', zorder=3)

    def _add_alert_annotation(self, ax, data: List[float], alerts: List[Any],
                               x: np.ndarray, dates: Optional[List[str]] = None):
        """添加告警标注框"""
        if not alerts:
            return

        # 对每个告警添加标注
        for alert in alerts:
            if not hasattr(alert, 'date') or not hasattr(alert, 'value'):
                continue

            # 找到对应的索引
            alert_date = getattr(alert, 'date', None)
            alert_value = getattr(alert, 'value', None)
            alert_type = getattr(alert, 'alert_type', 'unknown')
            alert_level = getattr(alert, 'level', None)

            # 找到匹配的索引
            idx = None
            for i, val in enumerate(data):
                if alert_date and dates and i < len(dates):
                    if str(dates[i]) == str(alert_date):
                        idx = i
                        break
                elif alert_value and abs(val - alert_value) < 0.01:
                    idx = i
                    break

            if idx is None:
                continue

            # 确定标注颜色和文本
            if 'violation' in alert_type:
                color = self.colors['alert_above']
                prefix = '超限'
            elif 'rise' in alert_type:
                color = self.colors['consecutive_rise']
                prefix = '连升'
            elif 'fall' in alert_type:
                color = self.colors['consecutive_fall']
                prefix = '连降'
            elif 'sustained' in alert_type:
                color = self.colors['sustained']
                prefix = '持续'
            else:
                color = self.colors['mean_line']
                prefix = '告警'

            # 添加标注框
            date_str = alert_date if alert_date else f'点{idx+1}'
            annotation_text = f'{prefix}\n{date_str}\n{alert_value:.2f}‰'

            ax.annotate(annotation_text,
                       xy=(idx, data[idx] if idx < len(data) else alert_value),
                       xytext=(10, 30),
                       textcoords='offset points',
                       fontsize=8,
                       color=color,
                       bbox=dict(boxstyle='round,pad=0.3',
                                facecolor='white',
                                edgecolor=color,
                                alpha=0.9),
                       arrowprops=dict(arrowstyle='->',
                                     color=color,
                                     connectionstyle='arc3,rad=0.2'),
                       zorder=11)

    def _add_legend(self, ax):
        """添加图例"""
        legend_elements = [
            Line2D([0], [0], color=self.colors['data_line'], marker='o',
                   label='感染率‰', linewidth=1.5),
            Line2D([0], [0], color=self.colors['mean_line'], linestyle='-',
                   label='均值', linewidth=2),
            Line2D([0], [0], color=self.colors['ucl_line'], linestyle='--',
                   label='UCL/LCL', linewidth=1.5),
            Line2D([0], [0], color=self.colors['alert_above'], marker='v',
                   linestyle='None', label='超出UCL', markersize=10),
            Line2D([0], [0], color=self.colors['consecutive_rise'], marker='^',
                   linestyle='None', label='连升趋势', markersize=10),
            Line2D([0], [0], color=self.colors['sustained'], marker='s',
                   linestyle='None', label='持续偏离', markersize=10),
            Patch(facecolor=self.colors['mean_line'], alpha=0.1, label='控制区域')
        ]
        ax.legend(handles=legend_elements, loc='upper right', fontsize=9,
                 framealpha=0.9)

    def _save_chart(self, fig: plt.Figure, output_path: str):
        """保存图表到文件"""
        # 确保目录存在
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else '.', exist_ok=True)

        # 根据扩展名确定格式
        ext = os.path.splitext(output_path)[1].lower()
        if ext == '.svg':
            fig.savefig(output_path, format='svg', bbox_inches='tight',
                       facecolor=self.colors['background'])
        elif ext == '.pdf':
            fig.savefig(output_path, format='pdf', bbox_inches='tight',
                       facecolor=self.colors['background'])
        else:
            # 默认PNG
            fig.savefig(output_path, format='png', bbox_inches='tight',
                       facecolor=self.colors['background'], dpi=self.dpi)
        plt.close(fig)

    def generate_multi_indicator_chart(self, data_dict: Dict[str, List[float]],
                                       spc_results: Dict[str, Any],
                                       title: str,
                                       output_path: Optional[str] = None) -> plt.Figure:
        """
        生成多指标对比图表（同一图中多个指标）

        Args:
            data_dict: 指标名称 -> 数据列表的字典
            spc_results: 指标名称 -> SPCResult的字典
            title: 图表标题
            output_path: 输出路径
        """
        fig, ax = plt.subplots(figsize=(14, 7), dpi=self.dpi)
        fig.patch.set_facecolor(self.colors['background'])
        ax.set_facecolor(self.colors['background'])

        colors = ['#2196F3', '#4CAF50', '#FF9800', '#9C27B0', '#F44336']
        x = np.arange(max(len(d) for d in data_dict.values()))

        for idx, (indicator, data) in enumerate(data_dict.items()):
            color = colors[idx % len(colors)]
            ax.plot(x[:len(data)], data, color=color, linewidth=1.5,
                   marker='o', markersize=4, label=indicator, zorder=5)

            # 添加该指标的UCL/LCL
            spc_result = spc_results.get(indicator)
            if spc_result:
                ax.axhline(y=spc_result.ucl, color=color, linestyle='--',
                          linewidth=1, alpha=0.5)
                ax.axhline(y=spc_result.lcl, color=color, linestyle=':',
                          linewidth=1, alpha=0.5)

        ax.set_title(title, fontsize=14, fontweight='bold', pad=15)
        ax.set_xlabel('时间序列', fontsize=11)
        ax.set_ylabel('感染率‰', fontsize=11)
        ax.grid(True, alpha=0.3, linestyle=':')
        ax.legend(loc='upper right', fontsize=10)
        ax.set_axisbelow(True)

        plt.tight_layout()

        if output_path:
            self._save_chart(fig, output_path)

        return fig


def load_chart_config(config_path: str) -> Dict[str, Any]:
    """加载图表配置"""
    import yaml
    if os.path.exists(config_path):
        with open(config_path, 'r', encoding='utf-8') as f:
            return yaml.safe_load(f) or {}
    return {}


if __name__ == '__main__':
    # 简单测试
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    from src.spc_engine import SPCCalculator, SPCResult

    # 测试数据
    test_data = [2.8, 3.1, 3.5, 3.8, 4.2, 4.8, 5.5, 3.5, 3.2, 3.0, 3.3, 3.4]

    calculator = SPCCalculator()
    spc_result = calculator.calculate(test_data)

    print(f"Mean: {spc_result.mean:.4f}")
    print(f"Std: {spc_result.std:.4f}")
    print(f"UCL: {spc_result.ucl:.4f}")
    print(f"LCL: {spc_result.lcl:.4f}")

    generator = SPCChartGenerator()
    fig = generator.generate_chart(
        data=test_data,
        spc_result=spc_result,
        alerts=[],
        title='CAUTI - ICU 感染率SPC控制图',
        dates=['2025-07', '2025-08', '2025-09', '2025-10', '2025-11', '2025-12',
               '2026-01', '2026-02', '2026-03', '2026-04', '2026-05', '2026-06']
    )
    plt.show()