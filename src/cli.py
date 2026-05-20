"""
院感指标SPC告警系统 - 命令行入口
"""

import argparse
import sys
import os
from pathlib import Path
from datetime import datetime
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn, BarColumn, TaskProgressColumn, TimeRemainingColumn
from rich.table import Table
from rich.panel import Panel

# 添加src目录到路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data_loader import DataLoader
from spc_engine import SPCCalculator
from alert_engine import AlertEngine
from report_generator import ReportGenerator
from chart_generator import SPCChartGenerator
from main import calculate_spc, evaluate_alerts

# 创建Rich控制台
console = Console()


def main():
    parser = argparse.ArgumentParser(
        description='院感指标SPC告警系统 - 医院感染指标统计过程控制告警',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python -m src.cli --data-file data/sample_history.csv
  python -m src.cli --data-file data/sample_history.csv --output-dir output/
  python -m src.cli --data-file data/sample_history.csv --group-by dept --chart
        """
    )

    parser.add_argument(
        '--data-file',
        required=True,
        help='数据文件路径 (CSV/Excel)'
    )

    parser.add_argument(
        '--output-dir',
        default='output/',
        help='输出目录，默认为 output/'
    )

    parser.add_argument(
        '--format',
        choices=['text', 'csv', 'markdown', 'excel', 'html'],
        default='text',
        help='输出格式，默认为 text'
    )

    parser.add_argument(
        '--group-by',
        choices=['dept', 'indicator', 'both'],
        default=None,
        help='分组字段（按科室或指标分组计算）'
    )

    parser.add_argument(
        '--chart',
        action='store_true',
        help='是否生成可视化图表'
    )

    parser.add_argument(
        '--trend',
        action='store_true',
        help='在图表中显示趋势线'
    )

    parser.add_argument(
        '--annotation',
        action='store_true',
        help='在图表中显示告警标注框'
    )

    parser.add_argument(
        '--verbose',
        action='store_true',
        help='是否打印详细日志'
    )

    parser.add_argument(
        '--config',
        default='data/config.yaml',
        help='配置文件路径'
    )

    parser.add_argument(
        '--anonymize',
        action='store_true',
        help='是否对科室名称脱敏'
    )

    parser.add_argument(
        '--monitor',
        action='store_true',
        help='持续监控模式'
    )

    parser.add_argument(
        '--interactive',
        action='store_true',
        help='交互式引导模式'
    )

    parser.add_argument(
        '--notify-email',
        action='store_true',
        help='发送告警邮件通知'
    )

    parser.add_argument(
        '--annual-report',
        action='store_true',
        help='生成年度报告（汇总全年数据并分析趋势）'
    )

    args = parser.parse_args()

    # 验证数据文件
    data_file = Path(args.data_file)
    if not data_file.exists():
        console.print(f"[bold red]错误:[/bold red] 数据文件不存在: {args.data_file}")
        sys.exit(1)

    # 创建输出目录
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 打印标题
    console.print(Panel.fit(
        "[bold cyan]院感指标SPC告警系统[/bold cyan]\n医院感染指标统计过程控制告警",
        border_style="cyan"
    ))

    # 打印参数
    if args.verbose:
        param_table = Table(title="运行参数", show_header=False, box=None)
        param_table.add_column("参数", style="cyan")
        param_table.add_column("值", style="white")
        param_table.add_row("数据文件", args.data_file)
        param_table.add_row("输出目录", str(output_dir))
        param_table.add_row("输出格式", args.format)
        param_table.add_row("分组方式", str(args.group_by))
        param_table.add_row("生成图表", "是" if args.chart else "否")
        console.print(param_table)
        console.print()

    # ========== 业务逻辑实现 ==========

    # 1. 加载数据
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console
    ) as progress:
        task1 = progress.add_task("[cyan]加载数据...", total=100)

        loader = DataLoader()
        try:
            df = loader.load(str(data_file))
        except ValueError as e:
            console.print(f"[bold red]数据加载失败:[/bold red] {e}")
            sys.exit(1)

        progress.update(task1, advance=100)
        console.print(f"  [green]✓[/green] 加载了 {len(df)} 条记录")

    # 2. SPC计算
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        task2 = progress.add_task("[cyan]执行SPC计算...", total=100)

        calculator = SPCCalculator()
        spc_results = {}

        # 计算总组数用于进度
        if args.group_by == 'both':
            total_groups = len(df.groupby(['dept', 'indicator']))
        elif args.group_by == 'dept':
            total_groups = sum(len(df[df['dept'] == d]['indicator'].unique()) for d in df['dept'].unique())
        elif args.group_by == 'indicator':
            total_groups = len(df['indicator'].unique())
        else:
            total_groups = 1

        completed = 0

        if args.group_by == 'dept':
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
                        completed += 1
                        progress.update(task2, advance=100/total_groups)
                        if args.verbose:
                            console.print(f"  - {dept}/{indicator}: Mean={spc_result.mean:.2f}, UCL={spc_result.ucl:.2f}, LCL={spc_result.lcl:.2f}")

        elif args.group_by == 'indicator':
            for indicator in df['indicator'].unique():
                ind_data = df[df['indicator'] == indicator]
                rates = ind_data['rate'].tolist()
                dates = ind_data['date'].tolist() if 'date' in ind_data.columns else [str(i) for i in range(len(rates))]
                if len(rates) >= 2:
                    spc_result = calculator.calculate(rates, dates, None, indicator)
                    spc_results[indicator] = spc_result
                    completed += 1
                    progress.update(task2, advance=100/total_groups)
                    if args.verbose:
                        console.print(f"  - {indicator}: Mean={spc_result.mean:.2f}, UCL={spc_result.ucl:.2f}, LCL={spc_result.lcl:.2f}")

        elif args.group_by == 'both':
            for (dept, indicator), group_df in df.groupby(['dept', 'indicator']):
                rates = group_df['rate'].tolist()
                dates = group_df['date'].tolist() if 'date' in group_df.columns else [str(i) for i in range(len(rates))]
                if len(rates) >= 2:
                    spc_result = calculator.calculate(rates, dates, dept, indicator)
                    key = f"{dept}_{indicator}"
                    spc_results[key] = spc_result
                    completed += 1
                    progress.update(task2, advance=100/total_groups)
                    if args.verbose:
                        console.print(f"  - {dept}/{indicator}: Mean={spc_result.mean:.2f}, UCL={spc_result.ucl:.2f}, LCL={spc_result.lcl:.2f}")

        else:
            rates = df['rate'].tolist()
            dates = df['date'].tolist() if 'date' in df.columns else [str(i) for i in range(len(rates))]
            if len(rates) >= 2:
                spc_result = calculator.calculate(rates, dates)
                spc_results['global'] = spc_result
                completed += 1
                progress.update(task2, advance=100)
                if args.verbose:
                    console.print(f"  - 全局: Mean={spc_result.mean:.2f}, UCL={spc_result.ucl:.2f}, LCL={spc_result.lcl:.2f}")

        console.print(f"  [green]✓[/green] SPC计算完成，共计算 {completed} 组")

    # 3. 告警评估
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console
    ) as progress:
        task3 = progress.add_task("[cyan]评估告警规则...", total=100)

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

        progress.update(task3, advance=100)
        console.print(f"  [green]✓[/green] 共发现 [bold]{len(all_alerts)}[/bold] 条告警")

    # 4. 生成报告
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        task4 = progress.add_task(f"[cyan]生成{args.format}格式报告...", total=100)

        report_gen = ReportGenerator()
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

        if args.format == 'text':
            output_path = output_dir / f"alerts_{timestamp}.txt"
            report_content = report_gen.generate_text_report(all_alerts)
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(report_content)
            console.print(f"  [green]✓[/green] 已保存到: {output_path}")

        elif args.format == 'csv':
            output_path = output_dir / f"alerts_{timestamp}.csv"
            report_gen.generate_csv_report(all_alerts, str(output_path))
            console.print(f"  [green]✓[/green] 已保存到: {output_path}")

        elif args.format == 'markdown':
            output_path = output_dir / f"alerts_{timestamp}.md"
            report_gen.generate_markdown_report(all_alerts, str(output_path))
            console.print(f"  [green]✓[/green] 已保存到: {output_path}")

        elif args.format == 'excel':
            output_path = output_dir / f"alerts_{timestamp}.xlsx"
            report_gen.generate_csv_report(all_alerts, str(output_path).replace('.xlsx', '.csv'))
            console.print(f"  [green]✓[/green] CSV已保存到: {output_path.with_suffix('.csv')}")
            console.print(f"  [yellow]![/yellow] Excel格式需后续支持")

        progress.update(task4, advance=100)

    # 5. 生成图表
    if args.chart:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            BarColumn(),
            TaskProgressColumn(),
            console=console
        ) as progress:
            task5 = progress.add_task("[cyan]生成SPC控制图...", total=100)

            chart_gen = SPCChartGenerator()
            chart_count = 0

            for (dept, indicator), group_df in df.groupby(['dept', 'indicator']):
                rates = group_df['rate'].tolist()
                dates = group_df['date'].tolist() if 'date' in group_df.columns else None

                key = f"{dept}_{indicator}"
                spc_result = spc_results.get(key)

                if spc_result is None:
                    continue

                group_alerts = [a for a in all_alerts if a.dept == dept and a.indicator == indicator]

                title = f'{indicator} - {dept} 感染率SPC控制图'
                safe_name = f"{indicator}_{dept}".replace('/', '_')
                chart_path = output_dir / f"{safe_name}_{timestamp}.png"

                chart_gen.generate_chart(
                    data=rates,
                    spc_result=spc_result,
                    alerts=group_alerts,
                    title=title,
                    dates=dates,
                    output_path=str(chart_path),
                    show_trend=args.trend,
                    show_annotation=args.annotation
                )
                chart_count += 1
                progress.update(task5, advance=100/total_groups)

            console.print(f"  [green]✓[/green] 已保存 {chart_count} 张图表")

    # 6. 发送邮件通知
    if args.notify_email and all_alerts:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task6 = progress.add_task("[cyan]发送告警邮件...", total=100)

            from notification import EmailNotifier
            notifier = EmailNotifier()

            # 获取CSV报告路径作为附件
            csv_report_path = str(output_dir / f"alerts_{timestamp}.csv")
            if Path(csv_report_path).exists():
                success = notifier.send_alert_email(
                    alerts=all_alerts,
                    report_attachment=csv_report_path
                )
                if success:
                    console.print(f"  [green]✓[/green] 邮件通知已发送")
                else:
                    console.print(f"  [yellow]![/yellow] 邮件通知发送失败（请检查SMTP配置）")
            else:
                # 先生成CSV再发送
                report_gen = ReportGenerator()
                report_gen.generate_csv_report(all_alerts, csv_report_path)
                success = notifier.send_alert_email(
                    alerts=all_alerts,
                    report_attachment=csv_report_path
                )
                if success:
                    console.print(f"  [green]✓[/green] 邮件通知已发送")
                else:
                    console.print(f"  [yellow]![/yellow] 邮件通知发送失败（请检查SMTP配置）")

            progress.update(task6, advance=100)

    # 7. 生成年度报告
    if args.annual_report:
        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            task7 = progress.add_task("[cyan]生成年度报告...", total=100)

            # 重新加载数据（因为之前的df在循环中被消费）
            annual_loader = DataLoader()
            try:
                annual_df = annual_loader.load(str(data_file))
            except ValueError as e:
                console.print(f"[bold red]年度报告数据加载失败:[/bold red] {e}")
                progress.update(task7, advance=100)
            else:
                # 检测全年数据范围
                dates = annual_df['date'].tolist() if 'date' in annual_df.columns else []
                if dates:
                    year_range = f"{dates[0]} 至 {dates[-1]}"
                else:
                    year_range = "未知"

                console.print(f"  [cyan]数据范围:[/cyan] {year_range}")

                # 计算全年SPC
                annual_calculator = SPCCalculator()
                annual_spcresults = calculate_spc(annual_loader, args.group_by)

                # 评估全年告警
                annual_alerts = evaluate_alerts(annual_loader, annual_spcresults)

                # 生成年度报告
                annual_report_gen = ReportGenerator()
                annual_timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')

                # 生成年度趋势分析（历史对比）
                comparison_data = annual_report_gen.generate_comparison_report(
                    annual_loader.get_data(),
                    current_period="本期",
                    previous_period="上期"
                )

                # 输出年度报告
                annual_output_path = output_dir / f"annual_report_{annual_timestamp}.md"
                annual_report_gen.generate_markdown_report(
                    annual_alerts,
                    str(annual_output_path),
                    comparison_data=comparison_data
                )

                # 生成年度汇总图表
                annual_chart_gen = SPCChartGenerator()
                for (dept, indicator), group_df in annual_df.groupby(['dept', 'indicator']):
                    rates = group_df['rate'].tolist()
                    group_dates = group_df['date'].tolist() if 'date' in group_df.columns else None

                    key = f"{dept}_{indicator}"
                    spc_result = annual_spcresults.get(key)
                    if spc_result is None:
                        continue

                    group_alerts = [a for a in annual_alerts if a.dept == dept and a.indicator == indicator]

                    title = f'{indicator} - {dept} 年度趋势分析'
                    safe_name = f"{indicator}_{dept}".replace('/', '_')
                    chart_path = output_dir / f"annual_{safe_name}_{annual_timestamp}.png"

                    annual_chart_gen.generate_chart(
                        data=rates,
                        spc_result=spc_result,
                        alerts=group_alerts,
                        title=title,
                        dates=group_dates,
                        output_path=str(chart_path),
                        show_trend=True,
                        show_annotation=args.verbose
                    )

                console.print(f"  [green]✓[/green] 年度报告已保存到: {annual_output_path}")
                console.print(f"  [green]✓[/green] 年度趋势图表已保存到: {output_dir}")

            progress.update(task7, advance=100)

    # 完成
    console.print()
    console.print(Panel.fit(
        f"[bold green]分析完成！[/bold green]\n"
        f"共发现告警: [bold cyan]{len(all_alerts)}[/bold cyan] 条\n"
        f"输出目录: [bold white]{output_dir.absolute()}[/bold white]",
        border_style="green"
    ))


if __name__ == '__main__':
    main()