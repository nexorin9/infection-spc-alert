"""
测试告警规则引擎
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from alert_engine import (
    AlertLevel, Alert, AlertRule,
    SinglePointViolationRule, ConsecutiveRiseRule, ConsecutiveFallRule,
    SustainedDeviationRule, AlertEngine
)
from spc_engine import SPCResult


def create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5):
    """创建模拟SPC结果"""
    return SPCResult(
        mean=mean,
        std=std,
        ucl=ucl,
        lcl=lcl,
        data_points=[mean],
        dates=['2026-01-01'],
        dept='ICU',
        indicator='CAUTI'
    )


def test_single_point_violation_above_ucl():
    """测试单点超出UCL触发CRITICAL告警"""
    rule = SinglePointViolationRule()
    spc = create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5)

    # 5.0 > UCL(4.5)，应该触发告警
    data = [2.0, 3.0, 5.0, 3.0]
    dates = ['2026-01-01', '2026-01-02', '2026-01-03', '2026-01-04']

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    assert len(alerts) == 1, f"Expected 1 alert, got {len(alerts)}"
    assert alerts[0].level == AlertLevel.CRITICAL
    assert alerts[0].alert_type == 'single_violation'
    assert '超出UCL' in alerts[0].description
    print("  [PASS] test_single_point_violation_above_ucl")


def test_single_point_violation_below_lcl():
    """测试单点低于LCL触发CRITICAL告警"""
    rule = SinglePointViolationRule()
    spc = create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5)

    # 1.0 < LCL(1.5)，应该触发告警
    data = [2.0, 3.0, 1.0, 3.0]
    dates = ['2026-01-01', '2026-01-02', '2026-01-03', '2026-01-04']

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    assert len(alerts) == 1, f"Expected 1 alert, got {len(alerts)}"
    assert alerts[0].level == AlertLevel.CRITICAL
    assert '低于LCL' in alerts[0].description
    print("  [PASS] test_single_point_violation_below_lcl")


def test_single_point_violation_no_violation():
    """测试所有点都在控制限内不触发告警"""
    rule = SinglePointViolationRule()
    spc = create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5)

    # 所有点都在控制限内
    data = [2.0, 3.0, 4.0, 3.0]
    dates = ['2026-01-01', '2026-01-02', '2026-01-03', '2026-01-04']

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    assert len(alerts) == 0, f"Expected 0 alerts, got {len(alerts)}"
    print("  [PASS] test_single_point_violation_no_violation")


def test_consecutive_rise_rule_trigger():
    """测试连续6点上升触发WARNING告警"""
    rule = ConsecutiveRiseRule(n=6)
    spc = create_mock_spc_result()

    # 连续6点上升
    data = [1.0, 1.5, 2.0, 2.5, 3.0, 3.5, 4.0, 4.5]
    dates = [f'2026-01-{i:02d}' for i in range(1, 9)]

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    assert len(alerts) >= 1, f"Expected at least 1 alert, got {len(alerts)}"
    # 找到第一个告警
    rise_alert = next((a for a in alerts if a.alert_type == 'consecutive_rise'), None)
    assert rise_alert is not None
    assert rise_alert.level == AlertLevel.WARNING
    print("  [PASS] test_consecutive_rise_rule_trigger")


def test_consecutive_rise_rule_no_trigger():
    """测试非连续上升不触发告警"""
    rule = ConsecutiveRiseRule(n=6)
    spc = create_mock_spc_result()

    # 非连续上升（有下降）
    data = [1.0, 1.5, 2.0, 1.8, 2.5, 3.0, 3.5, 4.0]
    dates = [f'2026-01-{i:02d}' for i in range(1, 9)]

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    # 没有连续6点上升，不应触发consecutive_rise告警
    rise_alerts = [a for a in alerts if a.alert_type == 'consecutive_rise']
    assert len(rise_alerts) == 0, f"Expected 0 consecutive_rise alerts, got {len(rise_alerts)}"
    print("  [PASS] test_consecutive_rise_rule_no_trigger")


def test_consecutive_fall_rule_trigger():
    """测试连续6点下降触发INFO告警"""
    rule = ConsecutiveFallRule(n=6)
    spc = create_mock_spc_result()

    # 连续6点下降
    data = [4.5, 4.0, 3.5, 3.0, 2.5, 2.0, 1.5, 1.0]
    dates = [f'2026-01-{i:02d}' for i in range(1, 9)]

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    fall_alert = next((a for a in alerts if a.alert_type == 'consecutive_fall'), None)
    assert fall_alert is not None
    assert fall_alert.level == AlertLevel.INFO
    print("  [PASS] test_consecutive_fall_rule_trigger")


def test_sustained_deviation_rule_high_trigger():
    """测试连续8点持续高于均值触发WARNING告警"""
    rule = SustainedDeviationRule(n=8)
    spc = create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5)

    # 连续8点都高于均值
    data = [3.5, 3.8, 4.0, 4.2, 4.5, 4.8, 5.0, 5.2]
    dates = [f'2026-01-{i:02d}' for i in range(1, 9)]

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    sustained_high = next((a for a in alerts if a.alert_type == 'sustained_high'), None)
    assert sustained_high is not None
    assert sustained_high.level == AlertLevel.WARNING
    print("  [PASS] test_sustained_deviation_rule_high_trigger")


def test_sustained_deviation_rule_low_trigger():
    """测试连续8点持续低于均值触发WARNING告警"""
    rule = SustainedDeviationRule(n=8)
    spc = create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5)

    # 连续8点都低于均值
    data = [1.0, 1.2, 1.5, 1.8, 2.0, 2.2, 2.5, 2.8]
    dates = [f'2026-01-{i:02d}' for i in range(1, 9)]

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    sustained_low = next((a for a in alerts if a.alert_type == 'sustained_low'), None)
    assert sustained_low is not None
    assert sustained_low.level == AlertLevel.WARNING
    print("  [PASS] test_sustained_deviation_rule_low_trigger")


def test_sustained_deviation_rule_no_trigger():
    """测试没有连续8点在均值同侧不触发告警"""
    rule = SustainedDeviationRule(n=8)
    spc = create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5)

    # 上下波动，没有连续8点同侧
    data = [2.0, 3.5, 2.5, 3.8, 2.2, 3.6, 2.8, 3.9, 2.1, 3.5]
    dates = [f'2026-01-{i:02d}' for i in range(1, 11)]

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    assert len(alerts) == 0, f"Expected 0 alerts, got {len(alerts)}"
    print("  [PASS] test_sustained_deviation_rule_no_trigger")


def test_alert_engine_evaluate_all_rules():
    """测试AlertEngine评估所有规则"""
    engine = AlertEngine()
    spc = create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5)

    # 制造多种违规：1个超UCL + 连续6上升
    data = [2.0, 2.5, 3.0, 3.5, 4.0, 4.5, 5.0, 4.8]
    dates = [f'2026-01-{i:02d}' for i in range(1, 9)]

    alerts = engine.evaluate_all_rules(data, dates, spc, 'ICU', 'CAUTI')

    # 应该有单点超限（CRITICAL）和连续上升（WARNING）
    assert len(alerts) >= 2, f"Expected at least 2 alerts, got {len(alerts)}"

    levels = [a.level for a in alerts]
    assert AlertLevel.CRITICAL in levels, "Should have CRITICAL alert"
    assert AlertLevel.WARNING in levels, "Should have WARNING alert"
    print("  [PASS] test_alert_engine_evaluate_all_rules")


def test_alert_engine_evaluate_by_group():
    """测试AlertEngine按科室分组评估"""
    import pandas as pd

    engine = AlertEngine()
    spc = create_mock_spc_result(mean=3.0, std=0.5, ucl=4.5, lcl=1.5)
    spc_results = {'ICU_CAUTI': spc}

    # 创建测试数据
    data = {
        'date': ['2026-01-01', '2026-01-02', '2026-01-03', '2026-01-04'],
        'indicator': ['CAUTI', 'CAUTI', 'CAUTI', 'CAUTI'],
        'dept': ['ICU', 'ICU', 'ICU', 'ICU'],
        'rate': [2.0, 5.0, 3.0, 4.0]  # 5.0超出UCL
    }
    df = pd.DataFrame(data)

    alerts = engine.evaluate_by_group(df, spc_results)

    # 应该检测到ICU的CAUTI有超限告警
    assert len(alerts) >= 1, f"Expected at least 1 alert, got {len(alerts)}"
    assert all(a.dept == 'ICU' for a in alerts)
    assert all(a.indicator == 'CAUTI' for a in alerts)
    print("  [PASS] test_alert_engine_evaluate_by_group")


def test_custom_n_for_consecutive_rules():
    """测试自定义连续点数"""
    # 测试n=3的连续上升规则
    rule = ConsecutiveRiseRule(n=3)
    spc = create_mock_spc_result()

    data = [1.0, 2.0, 3.0, 4.0]
    dates = ['2026-01-01', '2026-01-02', '2026-01-03', '2026-01-04']

    alerts = rule.evaluate(data, dates, spc, 'ICU', 'CAUTI')

    assert len(alerts) >= 1, f"Expected at least 1 alert for n=3, got {len(alerts)}"
    print("  [PASS] test_custom_n_for_consecutive_rules")


if __name__ == '__main__':
    print("运行 AlertEngine 测试...")

    test_single_point_violation_above_ucl()
    test_single_point_violation_below_lcl()
    test_single_point_violation_no_violation()
    test_consecutive_rise_rule_trigger()
    test_consecutive_rise_rule_no_trigger()
    test_consecutive_fall_rule_trigger()
    test_sustained_deviation_rule_high_trigger()
    test_sustained_deviation_rule_low_trigger()
    test_sustained_deviation_rule_no_trigger()
    test_alert_engine_evaluate_all_rules()
    test_alert_engine_evaluate_by_group()
    test_custom_n_for_consecutive_rules()

    print("\n所有测试通过！")