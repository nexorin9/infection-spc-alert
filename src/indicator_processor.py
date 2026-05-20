"""
多指标并行处理器
使用 concurrent.futures 实现多指标数据并行处理
"""

import logging
from typing import Dict, List, Any, Optional, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass

from data_loader import DataLoader
from spc_engine import SPCCalculator, SPCResult
from alert_engine import AlertEngine, Alert


logger = logging.getLogger("infection_spc.parallel")


@dataclass
class IndicatorProcessingResult:
    """单指标处理结果"""
    indicator: str
    dept: Optional[str]
    spc_result: Optional[SPCResult]
    alerts: List[Alert]
    success: bool
    error_message: Optional[str] = None


class IndicatorProcessor:
    """单指标处理流程封装"""

    def __init__(self, data_file: str, group_by: Optional[str] = None):
        self.data_file = data_file
        self.group_by = group_by

    def process_single(self, indicator: str, dept: Optional[str] = None) -> IndicatorProcessingResult:
        """
        处理单个指标的数据

        Args:
            indicator: 指标名称 (如 CAUTI, VAP, CLABSI)
            dept: 科室名称，如果为 None 则处理该指标所有科室

        Returns:
            IndicatorProcessingResult: 处理结果
        """
        try:
            loader = DataLoader()
            df = loader.load(self.data_file)

            # 筛选该指标数据
            if dept:
                filtered_df = df[(df['indicator'] == indicator) & (df['dept'] == dept)]
            else:
                filtered_df = df[df['indicator'] == indicator]

            if len(filtered_df) < 2:
                return IndicatorProcessingResult(
                    indicator=indicator,
                    dept=dept,
                    spc_result=None,
                    alerts=[],
                    success=True,
                    error_message="数据点不足，无法计算SPC"
                )

            # 提取数据
            rates = filtered_df['rate'].tolist()
            dates = filtered_df['date'].tolist() if 'date' in filtered_df.columns else [str(i) for i in range(len(rates))]

            # SPC计算
            calculator = SPCCalculator()
            spc_result = calculator.calculate(rates, dates, dept, indicator)

            # 告警评估
            alert_engine = AlertEngine()
            alerts = alert_engine.evaluate_all_rules(rates, dates, spc_result, dept, indicator)

            return IndicatorProcessingResult(
                indicator=indicator,
                dept=dept,
                spc_result=spc_result,
                alerts=alerts,
                success=True
            )

        except Exception as e:
            logger.error(f"处理指标 {indicator} ({dept}) 时出错: {str(e)}")
            return IndicatorProcessingResult(
                indicator=indicator,
                dept=dept,
                spc_result=None,
                alerts=[],
                success=False,
                error_message=str(e)
            )


def process_indicators_parallel(
    data_file: str,
    indicators_data: List[Tuple[str, Optional[str]]],
    max_workers: int = 4
) -> List[IndicatorProcessingResult]:
    """
    并行处理多指标数据

    Args:
        data_file: 数据文件路径
        indicators_data: [(indicator, dept), ...] 指标和科室列表
        max_workers: 最大并行工作线程数

    Returns:
        List[IndicatorProcessingResult]: 所有指标的处理结果
    """
    results = []

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # 提交所有任务
        future_to_indicator = {}
        for indicator, dept in indicators_data:
            processor = IndicatorProcessor(data_file)
            future = executor.submit(processor.process_single, indicator, dept)
            future_to_indicator[future] = (indicator, dept)

        # 收集结果
        for future in as_completed(future_to_indicator):
            indicator, dept = future_to_indicator[future]
            try:
                result = future.result()
                results.append(result)
                logger.info(f"完成: {indicator} ({dept}) - {len(result.alerts)} 条告警")
            except Exception as e:
                logger.error(f"处理 {indicator} ({dept}) 时捕获异常: {str(e)}")
                results.append(IndicatorProcessingResult(
                    indicator=indicator,
                    dept=dept,
                    spc_result=None,
                    alerts=[],
                    success=False,
                    error_message=str(e)
                ))

    return results


def merge_results(results: List[IndicatorProcessingResult]) -> Tuple[Dict[str, SPCResult], List[Alert]]:
    """
    合并所有处理结果

    Args:
        results: 所有 IndicatorProcessingResult 列表

    Returns:
        (spc_results_dict, all_alerts): SPC结果字典和所有告警列表
    """
    spc_results = {}
    all_alerts = []

    for result in results:
        if not result.success:
            continue

        if result.spc_result:
            key = f"{result.dept}_{result.indicator}" if result.dept else result.indicator
            spc_results[key] = result.spc_result

        all_alerts.extend(result.alerts)

    return spc_results, all_alerts


def get_indicator_dept_pairs(df, group_by: Optional[str] = None) -> List[Tuple[str, Optional[str]]]:
    """
    从数据中提取所有指标-科室组合

    Args:
        df: 加载后的数据 DataFrame
        group_by: 分组字段

    Returns:
        List[(indicator, dept)]: 指标-科室组合列表
    """
    if group_by == 'dept':
        # 按科室分组：所有指标 × 每个科室
        pairs = []
        for dept in df['dept'].unique():
            for indicator in df['indicator'].unique():
                pairs.append((indicator, dept))
        return pairs
    elif group_by == 'indicator':
        # 按指标分组：每个指标 × None(全局)
        return [(indicator, None) for indicator in df['indicator'].unique()]
    elif group_by == 'both':
        # 全部组合
        pairs = []
        for (dept, indicator) in df.groupby(['dept', 'indicator']).size().index:
            pairs.append((indicator, dept))
        return pairs
    else:
        # 全局：每个指标 × None
        return [(indicator, None) for indicator in df['indicator'].unique()]