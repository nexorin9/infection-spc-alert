"""
院感指标SPC告警系统 - 配置管理模块
从 config.yaml 读取控制限计算参数、告警阈值、指标白名单
支持 CLI 参数覆盖配置文件
"""

import os
import sys
from pathlib import Path
from typing import Dict, Any, Optional, List
import yaml


class ConfigManager:
    """配置管理器"""

    DEFAULT_CONFIG_PATH = "data/config.yaml"

    def __init__(self, config_path: Optional[str] = None):
        """
        初始化配置管理器

        Args:
            config_path: 配置文件路径，默认使用 data/config.yaml
        """
        self.config_path = config_path or self.DEFAULT_CONFIG_PATH
        self._config: Dict[str, Any] = {}
        self._loaded = False

    def load_config(self, config_path: Optional[str] = None) -> Dict[str, Any]:
        """
        从 YAML 文件加载配置

        Args:
            config_path: 配置文件路径，如果为 None 则使用初始化时的路径

        Returns:
            配置字典
        """
        path = config_path or self.config_path

        # 如果是相对路径，尝试相对于当前工作目录
        config_file = Path(path)
        if not config_file.is_absolute():
            # 尝试项目根目录（当前工作目录）
            if not config_file.exists():
                # 尝试相对于此文件的目录
                base_dir = Path(__file__).parent.parent
                config_file = base_dir / path

        if not config_file.exists():
            # 返回默认配置
            return self._get_default_config()

        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                self._config = yaml.safe_load(f) or {}
            self._loaded = True
            return self._config
        except Exception as e:
            print(f"警告: 加载配置文件失败: {e}")
            return self._get_default_config()

    def _get_default_config(self) -> Dict[str, Any]:
        """获取默认配置"""
        return {
            'control_limits': {
                'sigma_level': 3.0,
                'indicators': {
                    'CAUTI': {'default_mean': 3.5, 'default_ucl': 5.5, 'default_lcl': 1.5},
                    'VAP': {'default_mean': 4.2, 'default_ucl': 7.0, 'default_lcl': 1.4},
                    'CLABSI': {'default_mean': 2.1, 'default_ucl': 4.0, 'default_lcl': 0.2},
                    'SSI': {'default_mean': 2.5, 'default_ucl': 5.0, 'default_lcl': 0.0},
                }
            },
            'alert_rules': {
                'single_violation': {'level': 'CRITICAL'},
                'consecutive_rise': {'n': 6, 'level': 'WARNING'},
                'consecutive_fall': {'n': 6, 'level': 'INFO'},
                'sustained_deviation': {'n': 8, 'level': 'WARNING'},
            },
            'indicators': {
                'whitelist': ['CAUTI', 'VAP', 'CLABSI', 'SSI', 'CRBSI', 'UTI'],
            },
            'depts': {
                'whitelist': ['ICU', '外科', '内科', '儿科', '妇产科', '急诊'],
            },
            'chart': {
                'figsize': [12, 6],
                'dpi': 100,
            }
        }

    def get_control_limits_config(self) -> Dict[str, Any]:
        """
        获取控制限配置

        Returns:
            控制限配置字典，包含 sigma_level 和各指标默认控制限
        """
        if not self._loaded:
            self.load_config()

        control_config = self._config.get('control_limits', {})
        return {
            'sigma_level': control_config.get('sigma_level', 3.0),
            'indicators': control_config.get('indicators', self._get_default_config()['control_limits']['indicators'])
        }

    def get_alert_rules_config(self) -> Dict[str, Any]:
        """
        获取告警规则配置

        Returns:
            告警规则配置字典
        """
        if not self._loaded:
            self.load_config()

        return self._config.get('alert_rules', self._get_default_config()['alert_rules'])

    def get_indicators_config(self) -> List[str]:
        """
        获取指标白名单

        Returns:
            指标名称列表
        """
        if not self._loaded:
            self.load_config()

        return self._config.get('indicators', {}).get('whitelist',
                                                       self._get_default_config()['indicators']['whitelist'])

    def get_depts_config(self) -> List[str]:
        """
        获取科室白名单

        Returns:
            科室名称列表
        """
        if not self._loaded:
            self.load_config()

        return self._config.get('depts', {}).get('whitelist',
                                                  self._get_default_config()['depts']['whitelist'])

    def get_chart_config(self) -> Dict[str, Any]:
        """
        获取图表配置

        Returns:
            图表配置字典
        """
        if not self._loaded:
            self.load_config()

        return self._config.get('chart', self._get_default_config()['chart'])

    def get_indicator_control_limits(self, indicator: str) -> Optional[Dict[str, float]]:
        """
        获取特定指标的控制限配置

        Args:
            indicator: 指标名称 (如 CAUTI, VAP, CLABSI)

        Returns:
            包含 default_mean, default_ucl, default_lcl 的字典，如果指标不存在返回 None
        """
        config = self.get_control_limits_config()
        return config['indicators'].get(indicator)

    def get_alert_rule_param(self, rule_name: str, param: str) -> Any:
        """
        获取特定告警规则的参数

        Args:
            rule_name: 规则名称 (如 consecutive_rise, sustained_deviation)
            param: 参数名 (如 n, level)

        Returns:
            参数值
        """
        rules_config = self.get_alert_rules_config()
        rule_config = rules_config.get(rule_name, {})
        return rule_config.get(param)

    def merge_cli_args(self, cli_args: Dict[str, Any]) -> Dict[str, Any]:
        """
        将 CLI 参数合并到配置中，CLI 参数优先

        Args:
            cli_args: CLI 参数字典

        Returns:
            合并后的配置
        """
        if not self._loaded:
            self.load_config()

        merged = self._config.copy()

        # CLI 参数可以覆盖配置文件中的值
        # 例如：cli_args 中的 sigma_level 会覆盖 config 中的值
        if 'sigma_level' in cli_args:
            if 'control_limits' not in merged:
                merged['control_limits'] = {}
            merged['control_limits']['sigma_level'] = cli_args['sigma_level']

        if 'indicator_params' in cli_args:
            if 'control_limits' not in merged:
                merged['control_limits'] = {}
            if 'indicators' not in merged['control_limits']:
                merged['control_limits']['indicators'] = {}
            for indicator, params in cli_args['indicator_params'].items():
                if indicator not in merged['control_limits']['indicators']:
                    merged['control_limits']['indicators'][indicator] = {}
                merged['control_limits']['indicators'][indicator].update(params)

        return merged

    def is_indicator_valid(self, indicator: str) -> bool:
        """
        检查指标是否在白名单中

        Args:
            indicator: 指标名称

        Returns:
            是否有效
        """
        whitelist = self.get_indicators_config()
        return indicator in whitelist

    def is_dept_valid(self, dept: str) -> bool:
        """
        检查科室是否在白名单中

        Args:
            dept: 科室名称

        Returns:
            是否有效
        """
        whitelist = self.get_depts_config()
        return dept in whitelist

    def reload(self) -> Dict[str, Any]:
        """重新加载配置"""
        self._loaded = False
        return self.load_config()

    def get_raw_config(self) -> Dict[str, Any]:
        """获取原始配置字典"""
        if not self._loaded:
            self.load_config()
        return self._config


def create_default_config_yaml(output_path: str = "data/config.yaml") -> None:
    """
    创建默认的 config.yaml 文件

    Args:
        output_path: 输出文件路径
    """
    default_config = {
        '# 院感指标SPC告警系统 - 配置文件': None,
        '# 控制限计算参数': None,
        'control_limits': {
            '# sigma_level: 控制限倍数，默认3σ': None,
            'sigma_level': 3.0,
            '# 各指标默认控制限（单位：‰）': None,
            'indicators': {
                'CAUTI': {
                    'description': '导管相关尿路感染率',
                    'default_mean': 3.5,
                    'default_ucl': 5.5,
                    'default_lcl': 1.5
                },
                'VAP': {
                    'description': '呼吸机相关肺炎率',
                    'default_mean': 4.2,
                    'default_ucl': 7.0,
                    'default_lcl': 1.4
                },
                'CLABSI': {
                    'description': '中央导管相关血流感染率',
                    'default_mean': 2.1,
                    'default_ucl': 4.0,
                    'default_lcl': 0.2
                },
                'SSI': {
                    'description': '手术部位感染率',
                    'default_mean': 2.5,
                    'default_ucl': 5.0,
                    'default_lcl': 0.0
                },
                'CRBSI': {
                    'description': '导管相关血流感染率',
                    'default_mean': 1.8,
                    'default_ucl': 3.5,
                    'default_lcl': 0.1
                },
                'UTI': {
                    'description': '导尿管相关尿路感染率',
                    'default_mean': 3.0,
                    'default_ucl': 5.0,
                    'default_lcl': 1.0
                }
            }
        },
        '# 告警规则参数': None,
        'alert_rules': {
            'single_violation': {
                'description': '单点超出控制限',
                'level': 'CRITICAL'
            },
            'consecutive_rise': {
                'description': '连续上升趋势',
                'n': 6,
                'level': 'WARNING'
            },
            'consecutive_fall': {
                'description': '连续下降趋势',
                'n': 6,
                'level': 'INFO'
            },
            'sustained_deviation': {
                'description': '持续偏离均值',
                'n': 8,
                'level': 'WARNING'
            }
        },
        '# 指标白名单': None,
        'indicators': {
            'whitelist': ['CAUTI', 'VAP', 'CLABSI', 'SSI', 'CRBSI', 'UTI']
        },
        '# 科室白名单': None,
        'depts': {
            'whitelist': ['ICU', '外科', '内科', '儿科', '妇产科', '急诊', '神外', '心外']
        },
        '# 图表配置': None,
        'chart': {
            'figsize': [12, 6],
            'dpi': 100,
            'colors': {
                'mean_line': '#2196F3',
                'ucl_line': '#F44336',
                'lcl_line': '#F44336',
                'data_line': '#333333',
                'alert_above': '#F44336',
                'consecutive_rise': '#FF9800'
            }
        }
    }

    # 清理 None 值（YAML 不允许 null 键）
    cleaned_config = _clean_config_for_yaml(default_config)

    output_file = Path(output_path)
    output_file.parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, 'w', encoding='utf-8') as f:
        yaml.dump(cleaned_config, f, allow_unicode=True, default_flow_style=False, sort_keys=False)


def _clean_config_for_yaml(config: Dict[str, Any]) -> Dict[str, Any]:
    """清理配置字典，移除 None 值用于 YAML 输出"""
    result = {}
    for key, value in config.items():
        if value is None:
            continue
        if isinstance(value, dict):
            cleaned = _clean_config_for_yaml(value)
            if cleaned:
                result[key] = cleaned
        else:
            result[key] = value
    return result


if __name__ == '__main__':
    # 创建默认配置文件
    create_default_config_yaml()
    print("默认配置文件已创建: data/config.yaml")