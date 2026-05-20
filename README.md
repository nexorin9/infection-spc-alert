# 院感指标SPC告警系统

医院感染指标统计过程控制（Statistical Process Control, SPC）告警系统 — 读取院感科历史感染率数据（CSV/Excel），自动计算SPC控制图参数，对超出控制限的情况实时告警，提前3-5天发现感染率异常上升趋势，输出科室级告警清单。

## 项目背景

### 院感科痛点

医院感染管理科（院感科）是医疗质量与患者安全的核心保障部门。日常工作中面临以下挑战：

- **数据分散**：感染率数据来自HIS、LIS、PACS等多个系统，汇总困难
- **手工分析**：需人工统计各科室、各指标的感染率，计算量大且易出错
- **发现滞后**：感染率异常往往在发生数天后才发现，错过最佳干预时机
- **规则复杂**：国家卫健委对各类感染指标有明确控制标准，需对照检查

### SPC方法介绍

统计过程控制（SPC）是工业质量管理中成熟的方法，近年来引入医疗质量管理领域。其核心思想：

- **控制限**：基于历史数据计算均值±3σ作为控制限（UCL/LCL）
- **异常检测**：超出控制限的点视为异常，需立即关注
- **趋势分析**：连续上升或下降趋势即使未超限，也预示潜在风险
- **早期预警**：通过趋势检测，可在异常发生前3-5天发出预警

本系统将SPC方法应用于院感指标监控，实现：
- 自动计算各科室、各指标的控制限
- 多规则并行检测（单点超限、连升趋势、持续偏离）
- 分科室、分级别的告警清单输出

## 功能特性

- **数据导入**：支持 CSV/Excel 格式的院感指标数据，自动识别列名
- **自动SPC计算**：自动计算均值(X̄)、标准差(σ)、控制限(UCL/LCL)
- **多级告警规则**：
  - CRITICAL：单点超出UCL或LCL
  - WARNING：连续6点上升，或连续8点在均值同侧
  - INFO：连续6点下降
- **科室级告警**：按科室分组输出告警清单
- **多格式报告**：支持文本、CSV、Markdown、Excel、HTML格式
- **可视化图表**：生成SPC控制图，标注告警点
- **数据验证**：日期连续性、指标名称白名单、感染率范围检查
- **告警去重**：7天内同科室同指标同类型告警去重聚合
- **并行处理**：多指标并行计算，提升大数据处理性能
- **配置管理**：YAML配置文件，支持CLI参数覆盖
- **日志系统**：分级日志输出，文件轮转存档
- **单元测试**：各模块完整测试覆盖

## 快速开始

### 安装依赖

```bash
pip install -r requirements.txt
```

### 使用示例

```bash
# 基本使用
python run.py --data-file data/sample_history.csv

# 生成图表
python run.py --data-file data/sample_history.csv --chart

# 按科室分组
python run.py --data-file data/sample_history.csv --group-by 科室

# 输出Excel报告
python run.py --data-file data/sample_history.csv --format excel

# 输出Markdown报告
python run.py --data-file data/sample_history.csv --format markdown

# 生成HTML可视化报告
python run.py --data-file data/sample_history.csv --format html

# 查看详细日志
python run.py --data-file data/sample_history.csv --verbose
```

### 输出示例

```
========== 院感指标SPC告警 ==========
数据文件: data/sample_history.csv
日期范围: 2025-07 至 2026-06
记录数: 108 条

分析结果:
  - 科室: ICU, 外科, 内科
  - 指标: CAUTI, VAP, CLABSI
  - 告警总数: 18 条

告警详情:
  [CRITICAL] VAP - ICU - 2026-03: 8.7‰ (超出UCL 7.0‰)
  [CRITICAL] CAUTI - 外科 - 2026-04: 6.8‰ (超出UCL 5.5‰)
  ...

报告已保存至: output/alerts_YYYYMMDD_HHMMSS.txt
```

## 指标说明

| 指标 | 名称 | 默认均值 | UCL | 说明 |
|------|------|----------|-----|------|
| CAUTI | 导管相关尿路感染率‰ | 3.5‰ | 5.5‰ | 留置导尿患者感染率 |
| VAP | 呼吸机相关肺炎率‰ | 4.2‰ | 7.0‰ | 使用呼吸机患者感染率 |
| CLABSI | 中央导管相关血流感染率‰ | 2.1‰ | 4.0‰ | 中央静脉导管感染率 |
| SSI | 手术部位感染率‰ | - | - | 手术部位感染率 |

## 告警级别

- **CRITICAL（严重）**：单点超出UCL或LCL，需要立即关注
- **WARNING（警告）**：连续6点上升或连续8点在均值同侧，需加强监测
- **INFO（提示）**：连续6点下降，趋势向好

## 示例数据说明

示例数据 `data/sample_history.csv` 包含：

- **时间范围**：2025年7月至2026年6月（共12个月）
- **科室**：ICU、外科、内科
- **指标**：CAUTI、VAP、CLABSI
- **记录数**：108条（每月3科室×3指标）
- **异常植入**：
  - 部分月份数据超出UCL（如VAP-ICU-2026-03达8.7‰）
  - 部分指标存在连续上升趋势
  - 数据仅供参考，不代表真实医院数据

## 项目结构

```
infection-spc-alert/
├── .gitignore              # Git忽略配置
├── README.md               # 项目说明文档
├── README_EN.md            # 英文项目说明
├── buymeacoffee.png        # 打赏二维码
├── requirements.txt        # Python依赖
├── run.py                  # 便捷入口脚本
├── LICENSE                # MIT许可证
├── src/
│   ├── __init__.py
│   ├── main.py            # 主程序入口
│   ├── cli.py            # 命令行接口
│   ├── config.py         # 配置管理
│   ├── data_loader.py   # 数据加载模块
│   ├── spc_engine.py   # SPC计算引擎
│   ├── alert_engine.py # 告警规则引擎
│   ├── indicator_processor.py  # 多指标并行处理
│   ├── report_generator.py # 报告生成器
│   ├── chart_generator.py  # SPC图表生成
│   ├── html_report.py  # HTML报告生成
│   ├── validators.py   # 数据验证模块
│   └── logger.py       # 日志系统
├── data/
│   ├── sample_history.csv  # 示例数据
│   ├── sample_history.json # 示例数据元数据
│   └── config.yaml      # 配置文件
├── logs/                 # 日志目录
└── tests/
    ├── __init__.py
    ├── test_data_loader.py
    ├── test_spc_engine.py
    ├── test_alert_engine.py
    ├── test_integration.py
    └── fixtures/
        ├── test_data.csv
        ├── known_spc_data.csv
        ├── alert_test_data.csv
        └── dedup_test_data.csv
```

## 配置文件说明

`data/config.yaml` 配置项说明：

```yaml
indicators:
  CAUTI:
    default_mean: 3.5
    default_ucl: 5.5
  VAP:
    default_mean: 4.2
    default_ucl: 7.0
  CLABSI:
    default_mean: 2.1
    default_ucl: 4.0

alert_rules:
  consecutive_rise:
    n_points: 6
    level: WARNING
  consecutive_fall:
    n_points: 6
    level: INFO
  sustained_deviation:
    n_points: 8
    level: WARNING

departments:
  - ICU
  - 外科
  - 内科
```

## 技术栈

- **Python 3.10+**
- **pandas**：数据处理
- **matplotlib**：图表生成
- **scipy.stats**：统计计算
- **numpy**：数值计算
- **openpyxl**：Excel导出
- **rich**：彩色终端输出
- **pyyaml**：配置文件解析
- **pytest**：单元测试

## 许可证

MIT License

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAcqvbWW92zabJdCmN3CSwpsVM6sd` |