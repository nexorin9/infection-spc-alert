"""
院感指标SPC告警系统 - SPC计算引擎
统计过程控制核心计算
"""

from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
import pandas as pd
import numpy as np


@dataclass
class SPCResult:
    """SPC计算结果数据类"""
    mean: float
    std: float
    ucl: float
    lcl: float
    data_points: List[float]
    dates: Optional[List[str]] = None
    dept: Optional[str] = None
    indicator: Optional[str] = None


class SPCCalculator:
    """SPC计算器类"""

    def __init__(self, sigma_level: float = 3.0):
        self.sigma_level = sigma_level

    def calculate_center_line(self, data: List[float]) -> float:
        """计算均值X̄"""
        if not data:
            raise ValueError("数据不能为空")
        return np.mean(data)

    def calculate_std(self, data: List[float]) -> float:
        """计算标准差σ"""
        if len(data) < 2:
            raise ValueError("数据点至少需要2个")
        return np.std(data, ddof=1)  # 样本标准差

    def calculate_control_limits(self, data: List[float]) -> Tuple[float, float]:
        """
        基于正态分布3σ原则计算UCL/LCL
        UCL = X̄ + 3σ
        LCL = X̄ - 3σ
        """
        if len(data) < 2:
            raise ValueError("数据点至少需要2个来计算控制限")

        mean = self.calculate_center_line(data)
        std = self.calculate_std(data)

        ucl = mean + self.sigma_level * std
        lcl = mean - self.sigma_level * std

        return ucl, lcl

    def calculate(self, data: List[float],
                  dates: Optional[List[str]] = None,
                  dept: Optional[str] = None,
                  indicator: Optional[str] = None) -> SPCResult:
        """
        执行完整SPC计算
        """
        if len(data) < 2:
            raise ValueError("数据点至少需要2个来计算SPC")

        mean = self.calculate_center_line(data)
        std = self.calculate_std(data)
        ucl, lcl = self.calculate_control_limits(data)

        return SPCResult(
            mean=mean,
            std=std,
            ucl=ucl,
            lcl=lcl,
            data_points=data,
            dates=dates,
            dept=dept,
            indicator=indicator
        )

    def calculate_grouped_limits(self, df: pd.DataFrame,
                                  group_by_column: str) -> Dict[str, SPCResult]:
        """
        按科室/指标分组计算控制限
        """
        results = {}

        for group_value, group_df in df.groupby(group_by_column):
            data = group_df['rate'].tolist()
            dates = group_df['date'].tolist() if 'date' in group_df.columns else None

            try:
                result = self.calculate(
                    data=data,
                    dates=dates,
                    dept=group_value if group_by_column == 'dept' else None,
                    indicator=group_value if group_by_column == 'indicator' else None
                )
                results[group_value] = result
            except ValueError:
                # 分组数据不足，跳过
                continue

        return results

    def detect_violations(self, data: List[float],
                          ucl: float, lcl: float) -> List[Tuple[int, float, str]]:
        """
        检测超出控制限的点
        返回: [(index, value, violation_type), ...]
        """
        violations = []

        for i, value in enumerate(data):
            if value > ucl:
                violations.append((i, value, 'above_ucl'))
            elif value < lcl:
                violations.append((i, value, 'below_lcl'))

        return violations

    def detect_consecutive_rise(self, data: List[float], n: int = 6) -> List[int]:
        """
        检测连续N点上升趋势
        """
        if len(data) < n:
            return []

        rises = []
        for i in range(len(data) - n + 1):
            window = data[i:i+n]
            if all(window[j] < window[j+1] for j in range(n-1)):
                rises.append(i)

        return rises

    def detect_consecutive_fall(self, data: List[float], n: int = 6) -> List[int]:
        """
        检测连续N点下降趋势
        """
        if len(data) < n:
            return []

        falls = []
        for i in range(len(data) - n + 1):
            window = data[i:i+n]
            if all(window[j] > window[j+1] for j in range(n-1)):
                falls.append(i)

        return falls

    def detect_sustained_deviation(self, data: List[float],
                                    mean: float,
                                    n: int = 8) -> List[int]:
        """
        检测连续N点在均值同侧
        """
        if len(data) < n:
            return []

        deviations = []
        for i in range(len(data) - n + 1):
            window = data[i:i+n]
            if all(v >= mean for v in window) or all(v <= mean for v in window):
                deviations.append(i)

        return deviations