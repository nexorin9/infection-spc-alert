"""
院感指标SPC告警系统 - 主程序
整合数据加载→SPC计算→告警评估→报告生成的完整流程
"""

import sys
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any, Tuple

# 添加src目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_loader import DataLoader
from spc_engine import SPCCalculator
from alert_engine import AlertEngine
from report_generator import ReportGenerator
from chart_generator import SPCChartGenerator
from indicator_processor import (
    get_indicator_dept_pairs,
    process_indicators_parallel,
    merge_results,
    IndicatorProcessor
)
from logger import setup_logger, get_logger


def print_progress(stage: int, total: int, message: str, logger=None) -> None:
    """打印带颜色的进度输出"""
    try:
        from rich.console import Console
        from rich.progress import Progress, SpinnerColumn, TextColumn
        from rich.panel import Panel
        from rich.text import Text

        console = Console()
        colors = ['cyan', 'yellow', 'green', 'magenta', 'blue']
        color = colors[(stage - 1) % len(colors)]

        panel = Panel(
            Text(f"[{stage}/{total}] {message}", style=color),
            title="院感SPC告警系统",
            border_style=color
        )
        console.print(panel)
    except ImportError:
        # 如果没有rich，直接打印
        print(f"\n[{stage}/{total}] {message}")


def print_error(message: str) -> None:
    """打印错误信息（红色）"""
    try:
        from rich.console import Console
        from rich.text import Text
        console = Console()
        console.print(f"[bold red]错误:[/bold red] {message}")
    except ImportError:
        print(f"\n错误: {message}")


def print_success(message: str) -> None:
    """打印成功信息（绿色）"""
    try:
        from rich.console import Console
        from rich.text import Text
        console = Console()
        console.print(f"[bold green]成功:[/bold green] {message}")
    except ImportError:
        print(f"\n成功: {message}")


def load_and_validate_data(data_file: str, logger=None) -> DataLoader:
    """加载并验证数据"""
    if logger:
        logger.info(f"开始加载数据文件: {data_file}")

    loader = DataLoader()
    try:
        df = loader.load(data_file)
        if logger:
            logger.info(f"数据加载成功，共 {len(df)} 条记录")
        return loader
    except ValueError as e:
        error_msg = f"数据加载失败: {e}"
        if logger:
            logger.error(error_msg)
        print_error(error_msg)
        raise


def calculate_spc_parallel(loader: DataLoader, group_by: Optional[str],
                           logger=None, max_workers: int = 4) -> Tuple[Dict[str, Any], List[Any]]:
    """
    使用并行处理器执行SPC计算和告警评估

    Args:
        loader: DataLoader实例
        group_by: 分组字段
        logger: 日志记录器
        max_workers: 最大并行工作线程数

    Returns:
        (spc_results, all_alerts): SPC结果字典和告警列表
    """
    if logger:
        logger.info("开始并行SPC计算和告警评估")

    df = loader.get_data()

    # 获取所有指标-科室组合
    indicator_pairs = get_indicator_dept_pairs(df, group_by)

    if logger:
        logger.info(f"共 {len(indicator_pairs)} 个指标-科室组合待处理")

    # 并行处理
    data_file = loader._last_loaded_file if hasattr(loader, '_last_loaded_file') else None
    if data_file is None:
        # 尝试从调用栈推断（不太可靠但作为后备）
        data_file = "data/sample_history.csv"

    results = process_indicators_parallel(
        data_file=data_file,
        indicators_data=indicator_pairs,
        max_workers=max_workers
    )

    # 合并结果
    spc_results, all_alerts = merge_results(results)

    if logger:
        logger.info(f"并行处理完成：{len(spc_results)} 个 SPC结果, {len(all_alerts)} 条告警")

    return spc_results, all_alerts


def calculate_spc(loader: DataLoader, group_by: Optional[str], logger=None) -> Dict[str, Any]:
    """执行SPC计算"""
    if logger:
        logger.info("开始SPC计算")

    df = loader.get_data()
    calculator = SPCCalculator()
    spc_results = {}

    if group_by == 'dept':
        for dept in df['dept'].unique():
            dept_data = df[df['dept'] == dept]
            for indicator in dept_data['indicator'].unique():
                ind_data = dept_data[dept_data['indicator'] == indicator]
                rates = ind_data['rate'].tolist()
                dates = ind_data['date'].tolist() if 'date' in ind_data.columns else [str(i) for i in range(len(rates))]
                if len(rates) >= 2:
                    spc_result = calculator.calculate(rates, dates, dept, indicator)
                    key = f"{dept}_{indicator}"
                    spc_results[key] = spc_result
    elif group_by == 'indicator':
        for indicator in df['indicator'].unique():
            ind_data = df[df['indicator'] == indicator]
            rates = ind_data['rate'].tolist()
            dates = ind_data['date'].tolist() if 'date' in ind_data.columns else [str(i) for i in range(len(rates))]
            if len(rates) >= 2:
                spc_result = calculator.calculate(rates, dates, None, indicator)
                spc_results[indicator] = spc_result
    elif group_by == 'both':
        for (dept, indicator), group_df in df.groupby(['dept', 'indicator']):
            rates = group_df['rate'].tolist()
            dates = group_df['date'].tolist() if 'date' in group_df.columns else [str(i) for i in range(len(rates))]
            if len(rates) >= 2:
                spc_result = calculator.calculate(rates, dates, dept, indicator)
                key = f"{dept}_{indicator}"
                spc_results[key] = spc_result
    else:
        rates = df['rate'].tolist()
        dates = df['date'].tolist() if 'date' in df.columns else [str(i) for i in range(len(rates))]
        if len(rates) >= 2:
            spc_result = calculator.calculate(rates, dates)
            spc_results['global'] = spc_result

    if logger:
        logger.info(f"SPC计算完成，共 {len(spc_results)} 个分组")

    return spc_results


def evaluate_alerts(loader: DataLoader, spc_results: Dict[str, Any],
                    logger=None) -> List[Any]:
    """评估告警规则"""
    if logger:
        logger.info("开始告警评估")

    df = loader.get_data()
    alert_engine = AlertEngine()
    all_alerts = []

    for (dept, indicator), group_df in df.groupby(['dept', 'indicator']):
        rates = group_df['rate'].tolist()
        dates = group_df['date'].tolist() if 'date' in group_df.columns else [str(i) for i in range(len(rates))]

        key = f"{dept}_{indicator}"
        spc_result = spc_results.get(key)

        if spc_result is None:
            continue

        alerts = alert_engine.evaluate_all_rules(rates, dates, spc_result, dept, indicator)
        all_alerts.extend(alerts)

    if logger:
        logger.info(f"告警评估完成，共发现 {len(all_alerts)} 条告警")

    return all_alerts


def generate_reports(all_alerts: List, output_dir: str, output_format: str,
                     logger=None) -> None:
    """生成报告"""
    if logger:
        logger.info(f"开始生成{output_format}格式报告")

    # 确保输出目录存在
    output_path_obj = Path(output_dir)
    output_path_obj.mkdir(parents=True, exist_ok=True)

    report_gen = ReportGenerator()
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    if output_format == 'text':
        output_path = Path(output_dir) / f"alerts_{timestamp}.txt"
        report_content = report_gen.generate_text_report(all_alerts)
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(report_content)
        if logger:
            logger.info(f"文本报告已保存到: {output_path}")

    elif output_format == 'csv':
        output_path = Path(output_dir) / f"alerts_{timestamp}.csv"
        report_gen.generate_csv_report(all_alerts, str(output_path))
        if logger:
            logger.info(f"CSV报告已保存到: {output_path}")

    elif output_format == 'markdown':
        output_path = Path(output_dir) / f"alerts_{timestamp}.md"
        report_gen.generate_markdown_report(all_alerts, str(output_path))
        if logger:
            logger.info(f"Markdown报告已保存到: {output_path}")

    elif output_format == 'excel':
        # 简化为CSV（Excel支持需要openpyxl）
        output_path = Path(output_dir) / f"alerts_{timestamp}.csv"
        report_gen.generate_csv_report(all_alerts, str(output_path))
        if logger:
            logger.info(f"Excel格式（CSV）已保存到: {output_path}")


def generate_charts(loader: DataLoader, spc_results: Dict[str, Any],
                    all_alerts: List, output_dir: str,
                    logger=None) -> None:
    """生成SPC控制图"""
    if logger:
        logger.info("开始生成SPC控制图")

    # 确保输出目录存在
    Path(output_dir).mkdir(parents=True, exist_ok=True)

    df = loader.get_data()
    chart_gen = SPCChartGenerator()
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

    for (dept, indicator), group_df in df.groupby(['dept', 'indicator']):
        rates = group_df['rate'].tolist()
        dates = group_df['date'].tolist() if 'date' in group_df.columns else None

        key = f"{dept}_{indicator}"
        spc_result = spc_results.get(key)

        if spc_result is None:
            continue

        # 筛选该组告警
        group_alerts = [a for a in all_alerts if a.dept == dept and a.indicator == indicator]

        title = f'{indicator} - {dept} 感染率SPC控制图'
        safe_name = f"{indicator}_{dept}".replace('/', '_')
        chart_path = Path(output_dir) / f"{safe_name}_{timestamp}.png"

        chart_gen.generate_chart(
            data=rates,
            spc_result=spc_result,
            alerts=group_alerts,
            title=title,
            dates=dates,
            output_path=str(chart_path)
        )

        if logger:
            logger.debug(f"图表已保存: {chart_path}")

    if logger:
        logger.info("SPC控制图生成完成")


def main(data_file: str, output_dir: str = "output/",
         output_format: str = "text", group_by: Optional[str] = None,
         generate_chart: bool = False, verbose: bool = False,
         log_level: str = "INFO") -> int:
    """
    主函数

    Args:
        data_file: 数据文件路径
        output_dir: 输出目录
        output_format: 输出格式 (text/csv/markdown/excel)
        group_by: 分组字段 (dept/indicator/both)
        generate_chart: 是否生成图表
        verbose: 是否打印详细日志
        log_level: 日志级别

    Returns:
        0: 成功
        1: 失败
    """
    # 配置日志
    setup_logger(name="infection_spc", level=log_level if verbose else "INFO")
    logger = get_logger("infection_spc")

    try:
        # 阶段1: 加载数据
        print_progress(1, 5, f"加载数据: {data_file}", logger)
        loader = load_and_validate_data(data_file, logger)

        # 阶段2: SPC计算（使用并行处理）
        print_progress(2, 5, "执行SPC计算（并行）", logger)
        spc_results, all_alerts = calculate_spc_parallel(loader, group_by, logger, max_workers=4)

        # 阶段3: 告警评估（已在并行处理中完成）
        print_progress(3, 5, "评估告警规则", logger)

        # 阶段4: 生成报告
        print_progress(4, 5, f"生成{output_format}格式报告", logger)
        generate_reports(all_alerts, output_dir, output_format, logger)

        # 阶段5: 生成图表
        if generate_chart:
            print_progress(5, 5, "生成SPC控制图", logger)
            generate_charts(loader, spc_results, all_alerts, output_dir, logger)
        else:
            print_progress(5, 5, "跳过图表生成", logger)

        # 完成
        print_success(f"分析完成！共发现 {len(all_alerts)} 条告警")
        print_success(f"输出目录: {Path(output_dir).absolute()}")
        logger.info(f"程序正常退出，告警数量: {len(all_alerts)}")
        return 0

    except Exception as e:
        error_msg = f"程序执行异常: {str(e)}"
        if logger:
            logger.exception(error_msg)
        print_error(error_msg)
        return 1


if __name__ == '__main__':
    import argparse

    parser = argparse.ArgumentParser(
        description='院感指标SPC告警系统 - 主程序入口',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )

    parser.add_argument('--data-file', required=True, help='数据文件路径')
    parser.add_argument('--output-dir', default='output/', help='输出目录')
    parser.add_argument('--format', choices=['text', 'csv', 'markdown', 'excel'],
                        default='text', help='输出格式')
    parser.add_argument('--group-by', choices=['dept', 'indicator', 'both'],
                        default=None, help='分组字段')
    parser.add_argument('--chart', action='store_true', help='生成图表')
    parser.add_argument('--verbose', action='store_true', help='详细输出')
    parser.add_argument('--log-level', default='INFO', help='日志级别')

    args = parser.parse_args()

    sys.exit(main(
        data_file=args.data_file,
        output_dir=args.output_dir,
        output_format=args.format,
        group_by=args.group_by,
        generate_chart=args.chart,
        verbose=args.verbose,
        log_level=args.log_level
    ))