"""
院感指标SPC告警系统 - SPC引擎单元测试
测试控制限计算、均值计算、异常点检测、分组计算
"""

import pytest
import sys
from pathlib import Path

# 添加 src 目录到路径
sys.path.insert(0, str(Path(__file__).parent.parent / 'src'))

from spc_engine import SPCCalculator, SPCResult


class TestSPCCalculator:
    """测试SPCCalculator类"""

    def setup_method(self):
        self.calculator = SPCCalculator()

    def test_calculate_center_line(self):
        """测试均值计算"""
        data = [2.5, 2.8, 3.0, 2.7, 2.6, 3.1, 3.3, 2.9, 2.4, 2.6, 2.7, 3.0]
        mean = self.calculator.calculate_center_line(data)
        # 期望均值约 2.8
        assert abs(mean - 2.8) < 0.01

    def test_calculate_std(self):
        """测试标准差计算（样本标准差，ddof=1）"""
        data = [2.5, 2.8, 3.0, 2.7, 2.6, 3.1, 3.3, 2.9, 2.4, 2.6, 2.7, 3.0]
        std = self.calculator.calculate_std(data)
        # 期望标准差约 0.266 (样本标准差)
        assert abs(std - 0.266) < 0.01

    def test_calculate_control_limits(self):
        """测试UCL/LCL控制限计算（3σ原则）"""
        data = [2.5, 2.8, 3.0, 2.7, 2.6, 3.1, 3.3, 2.9, 2.4, 2.6, 2.7, 3.0]
        ucl, lcl = self.calculator.calculate_control_limits(data)
        # UCL = mean + 3*std = 2.8 + 3*0.266 = 3.598
        # LCL = mean - 3*std = 2.8 - 3*0.266 = 2.002
        assert abs(ucl - 3.598) < 0.01
        assert abs(lcl - 2.002) < 0.01

    def test_calculate_full_result(self):
        """测试完整SPC计算返回SPCResult"""
        data = [2.5, 2.8, 3.0, 2.7, 2.6, 3.1, 3.3, 2.9, 2.4, 2.6, 2.7, 3.0]
        result = self.calculator.calculate(
            data=data,
            dates=['2025-01', '2025-02', '2025-03', '2025-04', '2025-05', '2025-06',
                   '2025-07', '2025-08', '2025-09', '2025-10', '2025-11', '2025-12'],
            dept='ICU',
            indicator='CAUTI'
        )

        assert isinstance(result, SPCResult)
        assert result.dept == 'ICU'
        assert result.indicator == 'CAUTI'
        assert len(result.data_points) == 12
        assert abs(result.mean - 2.8) < 0.01
        assert abs(result.ucl - 3.598) < 0.01
        assert abs(result.lcl - 2.002) < 0.01

    def test_calculate_empty_data_raises(self):
        """测试空数据抛出异常"""
        with pytest.raises(ValueError, match="数据不能为空"):
            self.calculator.calculate_center_line([])

    def test_calculate_single_point_raises(self):
        """测试单数据点计算控制限抛出异常"""
        with pytest.raises(ValueError, match="数据点至少需要2个"):
            self.calculator.calculate_control_limits([1.0])

    def test_detect_violations_above_ucl(self):
        """测试检测超出UCL的异常点"""
        data = [2.5, 2.8, 4.5, 2.7, 2.6]  # 4.5 应该超出 UCL
        violations = self.calculator.detect_violations(data, ucl=3.0, lcl=1.5)
        assert len(violations) == 1
        assert violations[0] == (2, 4.5, 'above_ucl')

    def test_detect_violations_below_lcl(self):
        """测试检测超出LCL的异常点"""
        data = [2.5, 2.8, 1.0, 2.7, 2.6]  # 1.0 应该超出 LCL
        violations = self.calculator.detect_violations(data, ucl=3.0, lcl=1.5)
        assert len(violations) == 1
        assert violations[0] == (2, 1.0, 'below_lcl')

    def test_detect_violations_multiple(self):
        """测试检测多个异常点"""
        data = [4.5, 2.8, 1.0, 2.7, 4.2]  # 4.5 和 4.2 超出 UCL，1.0 超出 LCL
        violations = self.calculator.detect_violations(data, ucl=3.0, lcl=1.5)
        assert len(violations) == 3

    def test_detect_violations_none(self):
        """测试无异常点"""
        data = [2.5, 2.8, 2.0, 2.7, 2.6]
        violations = self.calculator.detect_violations(data, ucl=3.0, lcl=1.5)
        assert len(violations) == 0

    def test_detect_consecutive_rise(self):
        """测试检测连续上升趋势"""
        data = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
        rises = self.calculator.detect_consecutive_rise(data, n=6)
        assert len(rises) == 2
        assert 0 in rises or 1 in rises  # 索引0或1开始有6点连续上升

    def test_detect_consecutive_rise_no_rise(self):
        """测试无连续上升趋势"""
        data = [7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0]
        rises = self.calculator.detect_consecutive_rise(data, n=6)
        assert len(rises) == 0

    def test_detect_consecutive_rise_partial(self):
        """测试部分连续上升（不够6点）"""
        data = [1.0, 2.0, 3.0, 2.0, 4.0, 5.0]  # 只有3点连续上升
        rises = self.calculator.detect_consecutive_rise(data, n=6)
        assert len(rises) == 0

    def test_detect_consecutive_fall(self):
        """测试检测连续下降趋势"""
        data = [7.0, 6.0, 5.0, 4.0, 3.0, 2.0, 1.0]
        falls = self.calculator.detect_consecutive_fall(data, n=6)
        assert len(falls) == 2
        assert 0 in falls or 1 in falls  # 索引0或1开始有6点连续下降

    def test_detect_consecutive_fall_none(self):
        """测试无连续下降趋势"""
        data = [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0]
        falls = self.calculator.detect_consecutive_fall(data, n=6)
        assert len(falls) == 0

    def test_detect_sustained_deviation_above_mean(self):
        """测试检测持续偏离均值（在均值上方）"""
        data = [5.0, 5.5, 5.3, 5.8, 5.2, 5.6, 5.4, 5.1]
        mean = 3.0
        deviations = self.calculator.detect_sustained_deviation(data, mean, n=8)
        assert len(deviations) == 1
        assert deviations[0] == 0  # 从索引0开始有8点都在均值上方

    def test_detect_sustained_deviation_below_mean(self):
        """测试检测持续偏离均值（在均值下方）"""
        data = [1.0, 1.2, 1.1, 1.3, 1.0, 1.2, 1.1, 1.0]
        mean = 3.0
        deviations = self.calculator.detect_sustained_deviation(data, mean, n=8)
        assert len(deviations) == 1
        assert deviations[0] == 0  # 从索引0开始有8点都在均值下方

    def test_detect_sustained_deviation_mixed(self):
        """测试检测持续偏离均值（混合）"""
        data = [1.0, 1.2, 5.1, 5.3, 5.2, 5.5, 5.1, 5.4]  # 前2点在下方，后6点在上方
        mean = 3.0
        deviations = self.calculator.detect_sustained_deviation(data, mean, n=8)
        assert len(deviations) == 0  # 8点中有点在均值两侧，不构成持续偏离

    def test_detect_sustained_deviation_insufficient_data(self):
        """测试数据不足时返回空"""
        data = [5.0, 5.5, 5.3]
        mean = 3.0
        deviations = self.calculator.detect_sustained_deviation(data, mean, n=8)
        assert len(deviations) == 0

    def test_calculate_grouped_limits(self):
        """测试分组计算控制限"""
        import pandas as pd

        df = pd.DataFrame({
            'date': ['2025-01', '2025-02', '2025-03', '2025-04'],
            'rate': [2.5, 3.0, 3.5, 2.8],
            'dept': ['ICU', 'ICU', 'ICU', 'ICU']
        })

        results = self.calculator.calculate_grouped_limits(df, 'dept')

        assert 'ICU' in results
        assert isinstance(results['ICU'], SPCResult)
        assert results['ICU'].dept == 'ICU'


class TestSPCResultDataclass:
    """测试SPCResult数据类"""

    def test_spc_result_creation(self):
        """测试SPCResult创建"""
        result = SPCResult(
            mean=2.78,
            std=0.35,
            ucl=3.83,
            lcl=1.73,
            data_points=[2.5, 2.8, 3.0],
            dates=['2025-01', '2025-02', '2025-03'],
            dept='ICU',
            indicator='CAUTI'
        )

        assert result.mean == 2.78
        assert result.std == 0.35
        assert result.ucl == 3.83
        assert result.lcl == 1.73
        assert len(result.data_points) == 3
        assert result.dept == 'ICU'
        assert result.indicator == 'CAUTI'

    def test_spc_result_optional_fields(self):
        """测试SPCResult可选字段"""
        result = SPCResult(
            mean=2.78,
            std=0.35,
            ucl=3.83,
            lcl=1.73,
            data_points=[2.5, 2.8, 3.0]
        )

        assert result.dates is None
        assert result.dept is None
        assert result.indicator is None