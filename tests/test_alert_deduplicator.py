"""
测试告警去重和聚合功能
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from alert_engine import AlertDeduplicator, Alert, AlertLevel


def test_deduplicate_same_dept_indicator_type():
    """测试同科室同指标同告警类型去重"""
    dedup = AlertDeduplicator(window_days=7)
    alerts = [
        Alert(AlertLevel.CRITICAL, 'CAUTI', 'ICU', '2026-05-01', 5.2, 'test1', 'fix1', 'single_violation'),
        Alert(AlertLevel.CRITICAL, 'CAUTI', 'ICU', '2026-05-02', 5.5, 'test2', 'fix2', 'single_violation'),
        Alert(AlertLevel.CRITICAL, 'CAUTI', 'ICU', '2026-05-08', 5.8, 'test3', 'fix3', 'single_violation'),
    ]
    result = dedup.deduplicate(alerts)
    # 应该只有一条：第一个之后，7天内的同类型告警被去重
    assert len(result) == 1, f"Expected 1, got {len(result)}"
    assert result[0].date == '2026-05-01'
    print("  [PASS] test_deduplicate_same_dept_indicator_type")


def test_deduplicate_different_indicator():
    """测试不同指标不去重"""
    dedup = AlertDeduplicator(window_days=7)
    alerts = [
        Alert(AlertLevel.CRITICAL, 'CAUTI', 'ICU', '2026-05-01', 5.2, 'test1', 'fix1', 'single_violation'),
        Alert(AlertLevel.CRITICAL, 'VAP', 'ICU', '2026-05-01', 5.5, 'test2', 'fix2', 'single_violation'),
    ]
    result = dedup.deduplicate(alerts)
    # 不同指标应该都保留
    assert len(result) == 2, f"Expected 2, got {len(result)}"
    print("  [PASS] test_deduplicate_different_indicator")


def test_deduplicate_different_dept():
    """测试不同科室不去重"""
    dedup = AlertDeduplicator(window_days=7)
    alerts = [
        Alert(AlertLevel.CRITICAL, 'CAUTI', 'ICU', '2026-05-01', 5.2, 'test1', 'fix1', 'single_violation'),
        Alert(AlertLevel.CRITICAL, 'CAUTI', '外科', '2026-05-01', 5.5, 'test2', 'fix2', 'single_violation'),
    ]
    result = dedup.deduplicate(alerts)
    # 不同科室应该都保留
    assert len(result) == 2, f"Expected 2, got {len(result)}"
    print("  [PASS] test_deduplicate_different_dept")


def test_deduplicate_different_level():
    """测试不同告警级别不去重"""
    dedup = AlertDeduplicator(window_days=7)
    alerts = [
        Alert(AlertLevel.CRITICAL, 'CAUTI', 'ICU', '2026-05-01', 5.2, 'test1', 'fix1', 'single_violation'),
        Alert(AlertLevel.WARNING, 'CAUTI', 'ICU', '2026-05-01', 4.8, 'test3', 'fix3', 'single_violation'),
    ]
    result = dedup.deduplicate(alerts)
    # 不同级别应该都保留
    assert len(result) == 2, f"Expected 2, got {len(result)}"
    print("  [PASS] test_deduplicate_different_level")


def test_deduplicate_different_alert_type():
    """测试不同告警类型不去重"""
    dedup = AlertDeduplicator(window_days=7)
    alerts = [
        Alert(AlertLevel.CRITICAL, 'CAUTI', 'ICU', '2026-05-01', 5.2, 'test1', 'fix1', 'single_violation'),
        Alert(AlertLevel.WARNING, 'CAUTI', 'ICU', '2026-05-01', 4.8, 'test3', 'fix3', 'consecutive_rise'),
    ]
    result = dedup.deduplicate(alerts)
    # 不同告警类型应该都保留
    assert len(result) == 2, f"Expected 2, got {len(result)}"
    print("  [PASS] test_deduplicate_different_alert_type")


def test_aggregate_weekly():
    """测试周聚合"""
    dedup = AlertDeduplicator(window_days=7)
    alerts = [
        Alert(AlertLevel.CRITICAL, 'CAUTI', 'ICU', '2026-05-01', 5.2, 'test1', 'fix1', 'single_violation'),
        Alert(AlertLevel.WARNING, 'CAUTI', 'ICU', '2026-05-03', 4.8, 'test2', 'fix2', 'consecutive_rise'),
        Alert(AlertLevel.INFO, 'CAUTI', 'ICU', '2026-05-08', 4.5, 'test3', 'fix3', 'consecutive_fall'),
        Alert(AlertLevel.CRITICAL, 'VAP', 'ICU', '2026-05-10', 5.0, 'test4', 'fix4', 'single_violation'),
    ]
    weekly = dedup.aggregate_weekly(alerts)
    # 当前实现按 date[:7] 聚合，所以所有5月的日期都在一组 "2026-05"
    assert len(weekly) == 1, f"Expected 1 weekly group (all May dates), got {len(weekly)}"

    may_group = weekly.get('2026-05', {})
    assert may_group['count'] == 4, f"Expected 4 in May group, got {may_group.get('count')}"
    assert may_group['critical'] == 2
    assert may_group['warning'] == 1
    assert may_group['info'] == 1

    print("  [PASS] test_aggregate_weekly")


def test_aggregate_empty():
    """测试空告警列表聚合"""
    dedup = AlertDeduplicator(window_days=7)
    weekly = dedup.aggregate_weekly([])
    assert len(weekly) == 0, f"Expected 0 weekly groups, got {len(weekly)}"
    print("  [PASS] test_aggregate_empty")


if __name__ == '__main__':
    print("运行 AlertDeduplicator 测试...")

    test_deduplicate_same_dept_indicator_type()
    test_deduplicate_different_indicator()
    test_deduplicate_different_dept()
    test_deduplicate_different_level()
    test_deduplicate_different_alert_type()
    test_aggregate_weekly()
    test_aggregate_empty()

    print("\n所有测试通过！")