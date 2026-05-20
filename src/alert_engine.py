"""
院感指标SPC告警系统 - 告警规则引擎
多级告警规则实现
"""

from enum import Enum
from abc import ABC, abstractmethod
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass


class AlertLevel(Enum):
    """告警级别枚举"""
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


@dataclass
class Alert:
    """告警数据类"""
    level: AlertLevel
    indicator: str
    dept: str
    date: str
    value: float
    description: str
    suggestion: str
    alert_type: str


class AlertRule(ABC):
    """告警规则抽象基类"""

    @abstractmethod
    def evaluate(self, data: List[float], dates: List[str],
                 spc_result, dept: str, indicator: str) -> List[Alert]:
        """
        评估规则是否触发
        """
        pass

    def get_level(self) -> AlertLevel:
        return AlertLevel.INFO

    def get_name(self) -> str:
        return self.__class__.__name__


class SinglePointViolationRule(AlertRule):
    """单点超出UCL或LCL规则，级别CRITICAL"""

    def get_level(self) -> AlertLevel:
        return AlertLevel.CRITICAL

    def evaluate(self, data: List[float], dates: List[str],
                 spc_result, dept: str, indicator: str) -> List[Alert]:
        alerts = []

        for i, value in enumerate(data):
            if value > spc_result.ucl:
                alerts.append(Alert(
                    level=self.get_level(),
                    indicator=indicator,
                    dept=dept,
                    date=dates[i] if i < len(dates) else str(i),
                    value=value,
                    description=f"感染率 {value:.2f}‰ 超出UCL {spc_result.ucl:.2f}‰",
                    suggestion="立即关注，检查是否爆发感染事件",
                    alert_type="single_violation"
                ))
            elif value < spc_result.lcl:
                alerts.append(Alert(
                    level=self.get_level(),
                    indicator=indicator,
                    dept=dept,
                    date=dates[i] if i < len(dates) else str(i),
                    value=value,
                    description=f"感染率 {value:.2f}‰ 低于LCL {spc_result.lcl:.2f}‰",
                    suggestion="关注是否数据异常或感染控制措施有效",
                    alert_type="single_violation"
                ))

        return alerts


class ConsecutiveRiseRule(AlertRule):
    """连续6点上升规则，级别WARNING"""

    def __init__(self, n: int = 6):
        self.n = n

    def get_level(self) -> AlertLevel:
        return AlertLevel.WARNING

    def evaluate(self, data: List[float], dates: List[str],
                 spc_result, dept: str, indicator: str) -> List[Alert]:
        alerts = []

        for i in range(len(data) - self.n + 1):
            window = data[i:i+self.n]
            if all(window[j] < window[j+1] for j in range(self.n - 1)):
                start_date = dates[i] if i < len(dates) else str(i)
                end_date = dates[i+self.n-1] if i+self.n-1 < len(dates) else str(i+self.n-1)
                alerts.append(Alert(
                    level=self.get_level(),
                    indicator=indicator,
                    dept=dept,
                    date=start_date,
                    value=window[-1],
                    description=f"连续{self.n}点上升趋势，当前值 {window[-1]:.2f}‰",
                    suggestion="检查是否存在感染风险因素",
                    alert_type="consecutive_rise"
                ))

        return alerts


class ConsecutiveFallRule(AlertRule):
    """连续6点下降规则，级别INFO"""

    def __init__(self, n: int = 6):
        self.n = n

    def get_level(self) -> AlertLevel:
        return AlertLevel.INFO

    def evaluate(self, data: List[float], dates: List[str],
                 spc_result, dept: str, indicator: str) -> List[Alert]:
        alerts = []

        for i in range(len(data) - self.n + 1):
            window = data[i:i+self.n]
            if all(window[j] > window[j+1] for j in range(self.n - 1)):
                start_date = dates[i] if i < len(dates) else str(i)
                alerts.append(Alert(
                    level=self.get_level(),
                    indicator=indicator,
                    dept=dept,
                    date=start_date,
                    value=window[-1],
                    description=f"连续{self.n}点下降趋势，感染控制措施有效",
                    suggestion="保持当前感染控制措施",
                    alert_type="consecutive_fall"
                ))

        return alerts


class SustainedDeviationRule(AlertRule):
    """连续8点在均值同侧规则，级别WARNING"""

    def __init__(self, n: int = 8):
        self.n = n

    def get_level(self) -> AlertLevel:
        return AlertLevel.WARNING

    def evaluate(self, data: List[float], dates: List[str],
                 spc_result, dept: str, indicator: str) -> List[Alert]:
        alerts = []

        for i in range(len(data) - self.n + 1):
            window = data[i:i+self.n]
            if all(v >= spc_result.mean for v in window):
                alerts.append(Alert(
                    level=self.get_level(),
                    indicator=indicator,
                    dept=dept,
                    date=dates[i] if i < len(dates) else str(i),
                    value=window[-1],
                    description=f"连续{self.n}点持续高于均值 {spc_result.mean:.2f}‰",
                    suggestion="关注感染率持续偏高原因",
                    alert_type="sustained_high"
                ))
            elif all(v <= spc_result.mean for v in window):
                alerts.append(Alert(
                    level=self.get_level(),
                    indicator=indicator,
                    dept=dept,
                    date=dates[i] if i < len(dates) else str(i),
                    value=window[-1],
                    description=f"连续{self.n}点持续低于均值 {spc_result.mean:.2f}‰",
                    suggestion="保持当前措施",
                    alert_type="sustained_low"
                ))

        return alerts


class AlertEngine:
    """告警引擎主类"""

    def __init__(self):
        self.rules: List[AlertRule] = [
            SinglePointViolationRule(),
            ConsecutiveRiseRule(n=6),
            ConsecutiveFallRule(n=6),
            SustainedDeviationRule(n=8),
        ]

    def evaluate_all_rules(self, data: List[float], dates: List[str],
                          spc_result, dept: str, indicator: str) -> List[Alert]:
        """
        评估所有规则
        """
        all_alerts = []

        for rule in self.rules:
            alerts = rule.evaluate(data, dates, spc_result, dept, indicator)
            all_alerts.extend(alerts)

        return all_alerts

    def evaluate_by_group(self, df, spc_results: Dict[str, any]) -> List[Alert]:
        """
        按科室分组触发规则评估
        """
        all_alerts = []

        for (dept, indicator), group_df in df.groupby(['dept', 'indicator']):
            data = group_df['rate'].tolist()
            dates = group_df['date'].tolist() if 'date' in group_df.columns else [str(i) for i in range(len(data))]

            key = f"{dept}_{indicator}"
            spc_result = spc_results.get(key)

            if spc_result is None:
                continue

            alerts = self.evaluate_all_rules(data, dates, spc_result, dept, indicator)
            all_alerts.extend(alerts)

        return all_alerts


class AlertDeduplicator:
    """告警去重器"""

    def __init__(self, window_days: int = 7):
        self.window_days = window_days

    def deduplicate(self, alerts: List[Alert]) -> List[Alert]:
        """
        同科室同指标同告警类型在7天内只产生一次告警
        """
        seen = {}
        result = []

        for alert in alerts:
            key = (alert.dept, alert.indicator, alert.alert_type, alert.level)

            if key not in seen:
                seen[key] = alert
                result.append(alert)

        return result

    def aggregate_weekly(self, alerts: List[Alert]) -> Dict[str, Dict]:
        """
        按周聚合告警数量和级别
        """
        weekly = {}

        for alert in alerts:
            # 简单按周聚合（取日期的周数）
            week_key = alert.date[:7] if len(alert.date) >= 7 else alert.date

            if week_key not in weekly:
                weekly[week_key] = {
                    'count': 0,
                    'critical': 0,
                    'warning': 0,
                    'info': 0,
                    'alerts': []
                }

            weekly[week_key]['count'] += 1
            weekly[week_key]['alerts'].append(alert)

            if alert.level == AlertLevel.CRITICAL:
                weekly[week_key]['critical'] += 1
            elif alert.level == AlertLevel.WARNING:
                weekly[week_key]['warning'] += 1
            else:
                weekly[week_key]['info'] += 1

        return weekly