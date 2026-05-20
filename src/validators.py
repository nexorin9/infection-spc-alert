"""
院感指标SPC告警系统 - 数据验证模块
数据质量验证：日期连续性、指标名称白名单、感染率范围
"""

from dataclasses import dataclass
from typing import List, Dict, Optional, Tuple
from datetime import datetime
import pandas as pd


@dataclass
class ValidationResult:
    """验证结果数据类"""
    is_valid: bool
    warnings: List[str]
    errors: List[str]
    validated_count: int
    skipped_count: int = 0


class DateRangeValidator:
    """日期范围验证器"""

    def __init__(self, allow_gaps: bool = True, max_gap_months: int = 3):
        self.allow_gaps = allow_gaps
        self.max_gap_months = max_gap_months

    def validate(self, df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """
        检查日期范围是否连续
        返回: (is_valid, warnings)
        """
        if 'date' not in df.columns:
            return False, ["缺少日期列"]

        warnings = []
        dates = pd.to_datetime(df['date'], errors='coerce')

        if dates.isna().any():
            warnings.append(f"存在 {dates.isna().sum()} 个无效日期")
            return False, warnings

        dates = dates.sort_values()
        date_diffs = dates.diff().dropna()

        if len(date_diffs) == 0:
            warnings.append("数据只有一行，无法验证连续性")
            return True, warnings

        # 检查最大间隔
        max_diff = date_diffs.max()
        max_diff_days = max_diff.days

        if max_diff_days > self.max_gap_months * 30:
            warnings.append(
                f"日期跨度存在异常间隔: 最大间隔 {max_diff_days} 天 "
                f"(超过 {self.max_gap_months} 个月)"
            )

        # 检查是否跨越多个年份但缺少月份数据
        unique_years = dates.dt.year.unique()
        if len(unique_years) > 1:
            for year in unique_years:
                year_data = dates[dates.dt.year == year]
                expected_months = 12
                actual_months = year_data.dt.month.nunique()
                if actual_months < expected_months:
                    warnings.append(
                        f"{year} 年数据不完整: 仅有 {actual_months} 个月数据 "
                        f"(预期 {expected_months} 个月)"
                    )

        return True, warnings


class IndicatorNameValidator:
    """指标名称验证器"""

    # 院感指标白名单
    DEFAULT_WHITELIST = {
        'CAUTI',      # 导管相关尿路感染
        'VAP',        # 呼吸机相关肺炎
        'CLABSI',     # 中央导管相关血流感染
        'SSI',        # 手术部位感染
        'NI',         # 器械相关感染
        'BSI',        # 血流感染
        'UTI',        # 尿路感染
        'MRSA',       # MRSA感染
        'CRE',        # CRE感染
    }

    def __init__(self, whitelist: Optional[set] = None, case_sensitive: bool = False):
        self.whitelist = whitelist or self.DEFAULT_WHITELIST
        self.case_sensitive = case_sensitive

    def validate(self, df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """
        白名单验证指标名称
        返回: (is_valid, warnings)
        """
        if 'indicator' not in df.columns:
            return False, ["缺少指标列"]

        warnings = []
        indicators = df['indicator'].astype(str).str.strip()

        if not self.case_sensitive:
            indicators_upper = indicators.str.upper()
            whitelist_upper = {ind.upper() for ind in self.whitelist}
        else:
            indicators_upper = indicators
            whitelist_upper = self.whitelist

        valid_mask = indicators_upper.isin(whitelist_upper)
        invalid_count = (~valid_mask).sum()

        if invalid_count > 0:
            invalid_values = indicators[~valid_mask].unique()
            warnings.append(
                f"发现 {invalid_count} 个未知指标: {', '.join(invalid_values[:5])}"
            )
            if len(invalid_values) > 5:
                warnings.append(f"... 还有 {len(invalid_values) - 5} 个其他未知指标")

        return invalid_count == 0, warnings


class RateRangeValidator:
    """感染率范围验证器"""

    def __init__(self, min_rate: float = 0.0, max_rate: float = 100.0):
        self.min_rate = min_rate
        self.max_rate = max_rate

    def validate(self, df: pd.DataFrame) -> Tuple[bool, List[str]]:
        """
        感染率范围验证（0-100‰）
        返回: (is_valid, warnings)
        """
        if 'rate' not in df.columns:
            return False, ["缺少感染率列"]

        warnings = []
        rates = pd.to_numeric(df['rate'], errors='coerce')

        # 检查无效值
        invalid_count = rates.isna().sum()
        if invalid_count > 0:
            warnings.append(f"存在 {invalid_count} 个无效感染率值（无法转换为数值）")

        # 检查范围
        out_of_range_count = ((rates < self.min_rate) | (rates > self.max_rate)).sum()
        if out_of_range_count > 0:
            warnings.append(
                f"发现 {out_of_range_count} 个感染率超出范围 "
                f"({self.min_rate}-{self.max_rate}‰)"
            )

            out_of_range_values = rates[(rates < self.min_rate) | (rates > self.max_rate)]
            if len(out_of_range_values) <= 5:
                warnings.append(f"超范围值: {out_of_range_values.tolist()}")

        return invalid_count == 0 and out_of_range_count == 0, warnings


class DataValidator:
    """数据验证聚合类"""

    def __init__(
        self,
        date_validator: Optional[DateRangeValidator] = None,
        indicator_validator: Optional[IndicatorNameValidator] = None,
        rate_validator: Optional[RateRangeValidator] = None
    ):
        self.date_validator = date_validator or DateRangeValidator()
        self.indicator_validator = indicator_validator or IndicatorNameValidator()
        self.rate_validator = rate_validator or RateRangeValidator()

    def validate(self, df: pd.DataFrame) -> ValidationResult:
        """
        执行所有验证
        返回: ValidationResult
        """
        all_warnings = []
        all_errors = []
        validated_count = len(df)
        skipped_count = 0

        # 日期验证
        date_valid, date_warnings = self.date_validator.validate(df)
        all_warnings.extend(date_warnings)
        if not date_valid:
            all_errors.extend(date_warnings)

        # 指标名称验证
        indicator_valid, indicator_warnings = self.indicator_validator.validate(df)
        all_warnings.extend(indicator_warnings)
        if not indicator_valid:
            all_errors.append("存在未知指标名称")

        # 感染率范围验证
        rate_valid, rate_warnings = self.rate_validator.validate(df)
        all_warnings.extend(rate_warnings)
        if not rate_valid:
            all_errors.append("存在超出范围的感染率值")

        is_valid = len(all_errors) == 0

        return ValidationResult(
            is_valid=is_valid,
            warnings=all_warnings,
            errors=all_errors,
            validated_count=validated_count,
            skipped_count=skipped_count
        )

    def validate_and_report(self, df: pd.DataFrame) -> str:
        """
        验证并生成报告文本
        """
        result = self.validate(df)

        lines = []
        lines.append("=" * 50)
        lines.append("数据验证报告")
        lines.append("=" * 50)
        lines.append(f"验证记录数: {result.validated_count}")
        lines.append(f"跳过记录数: {result.skipped_count}")
        lines.append(f"验证结果: {'通过' if result.is_valid else '未通过'}")
        lines.append("")

        if result.errors:
            lines.append("【错误】")
            for error in result.errors:
                lines.append(f"  - {error}")
            lines.append("")

        if result.warnings:
            lines.append("【警告】")
            for warning in result.warnings:
                lines.append(f"  - {warning}")
            lines.append("")

        lines.append("=" * 50)

        return "\n".join(lines)