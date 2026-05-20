# Infection SPC Alert System

Hospital Infection Indicators Statistical Process Control (SPC) Alert System — reads historical infection rate data from the infection control department (CSV/Excel), automatically calculates SPC control chart parameters, provides real-time alerts when values exceed control limits, detects abnormal infection rate trends 3-5 days in advance, and outputs department-level alert lists.

## Project Background

### Pain Points of the Infection Control Department

The Hospital Infection Control Department is a core safeguard for medical quality and patient safety. Daily operations face the following challenges:

- **Fragmented Data**: Infection rate data comes from multiple systems including HIS, LIS, and PACS, making aggregation difficult
- **Manual Analysis**: Requires manual calculation of infection rates across departments and indicators, which is labor-intensive and error-prone
- **Delayed Detection**: Infection rate anomalies are often discovered days after occurrence, missing the optimal intervention window
- **Complex Rules**: The National Health Commission has clear control standards for various infection indicators that require compliance checking

### Introduction to SPC Methodology

Statistical Process Control (SPC) is a mature method from industrial quality management that has been increasingly adopted in healthcare quality management. Its core principles:

- **Control Limits**: Calculate mean ± 3σ as control limits (UCL/LCL) based on historical data
- **Anomaly Detection**: Points exceeding control limits are flagged as anomalies requiring immediate attention
- **Trend Analysis**: Continuous upward or downward trends, even within limits, indicate potential risks
- **Early Warning**: Through trend detection, warnings can be issued 3-5 days before anomalies occur

This system applies SPC methodology to infection indicator monitoring, achieving:
- Automatic calculation of control limits for each department and indicator
- Multi-rule parallel detection (single point exceedance, consecutive rise, sustained deviation)
- Department-grouped alert output with severity levels

## Features

- **Data Import**: Supports CSV/Excel format infection indicator data with automatic column name recognition
- **Automatic SPC Calculation**: Automatically calculates mean (X̄), standard deviation (σ), and control limits (UCL/LCL)
- **Multi-level Alert Rules**:
  - CRITICAL: Single point exceeds UCL or LCL
  - WARNING: 6 consecutive rising points, or 8 consecutive points on the same side of the mean
  - INFO: 6 consecutive declining points
- **Department-level Alerts**: Alerts grouped and output by department
- **Multi-format Reports**: Supports text, CSV, Markdown, Excel, and HTML formats
- **Visual Charts**: Generates SPC control charts with alert points highlighted
- **Data Validation**: Date continuity checks, indicator name whitelist, infection rate range validation
- **Alert Deduplication**: 7-day deduplication and aggregation for same department/indicator/type alerts
- **Parallel Processing**: Multi-indicator parallel computation for improved performance with large datasets
- **Configuration Management**: YAML configuration file with CLI parameter override support
- **Logging System**: Level-based log output with file rotation and archival
- **Unit Tests**: Complete test coverage for all modules

## Quick Start

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Usage Examples

```bash
# Basic usage
python run.py --data-file data/sample_history.csv

# Generate charts
python run.py --data-file data/sample_history.csv --chart

# Group by department
python run.py --data-file data/sample_history.csv --group-by department

# Output Excel report
python run.py --data-file data/sample_history.csv --format excel

# Output Markdown report
python run.py --data-file data/sample_history.csv --format markdown

# Generate HTML visualization report
python run.py --data-file data/sample_history.csv --format html

# View detailed logs
python run.py --data-file data/sample_history.csv --verbose
```

### Sample Output

```
========== Infection SPC Alert ==========
Data File: data/sample_history.csv
Date Range: 2025-07 to 2026-06
Records: 108

Analysis Results:
  - Departments: ICU, Surgery, Internal Medicine
  - Indicators: CAUTI, VAP, CLABSI
  - Total Alerts: 18

Alert Details:
  [CRITICAL] VAP - ICU - 2026-03: 8.7‰ (exceeds UCL 7.0‰)
  [CRITICAL] CAUTI - Surgery - 2026-04: 6.8‰ (exceeds UCL 5.5‰)
  ...

Report saved to: output/alerts_YYYYMMDD_HHMMSS.txt
```

## Indicator Reference

| Indicator | Name | Default Mean | UCL | Description |
|------|------|----------|-----|------|
| CAUTI | Catheter-Associated UTI Rate‰ | 3.5‰ | 5.5‰ | Infection rate in patients with indwelling catheters |
| VAP | Ventilator-Associated Pneumonia Rate‰ | 4.2‰ | 7.0‰ | Infection rate in patients on ventilators |
| CLABSI | Central Line-Associated BSI Rate‰ | 2.1‰ | 4.0‰ | Infection rate with central venous catheters |
| SSI | Surgical Site Infection Rate‰ | - | - | Surgical site infection rate |

## Alert Levels

- **CRITICAL**: Single point exceeds UCL or LCL, requires immediate attention
- **WARNING**: 6 consecutive rising points or 8 consecutive points on the same side of the mean, requires enhanced monitoring
- **INFO**: 6 consecutive declining points, trend is improving

## Sample Data Description

The sample data `data/sample_history.csv` contains:

- **Time Range**: July 2025 to June 2026 (12 months total)
- **Departments**: ICU, Surgery, Internal Medicine
- **Indicators**: CAUTI, VAP, CLABSI
- **Records**: 108 entries (3 departments × 3 indicators per month)
- **Anomalies Injected**:
  - Some monthly data exceeds UCL (e.g., VAP-ICU-2026-03 reaches 8.7‰)
  - Some indicators show consecutive rising trends
  - Data is for reference only and does not represent real hospital data

## Project Structure

```
infection-spc-alert/
├── .gitignore              # Git ignore configuration
├── README.md               # Project documentation
├── README_EN.md            # English project documentation
├── buymeacoffee.png        # Donation QR code
├── requirements.txt        # Python dependencies
├── run.py                  # Convenience entry script
├── LICENSE                # MIT License
├── src/
│   ├── __init__.py
│   ├── main.py            # Main program entry
│   ├── cli.py            # Command-line interface
│   ├── config.py         # Configuration management
│   ├── data_loader.py   # Data loading module
│   ├── spc_engine.py   # SPC calculation engine
│   ├── alert_engine.py # Alert rule engine
│   ├── indicator_processor.py  # Multi-indicator parallel processing
│   ├── report_generator.py # Report generator
│   ├── chart_generator.py  # SPC chart generation
│   ├── html_report.py  # HTML report generation
│   ├── validators.py   # Data validation module
│   └── logger.py       # Logging system
├── data/
│   ├── sample_history.csv  # Sample data
│   ├── sample_history.json # Sample data metadata
│   └── config.yaml      # Configuration file
├── logs/                 # Log directory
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

## Configuration File Description

`data/config.yaml` configuration items:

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
  - Surgery
  - Internal Medicine
```

## Tech Stack

- **Python 3.10+**
- **pandas**: Data processing
- **matplotlib**: Chart generation
- **scipy.stats**: Statistical calculations
- **numpy**: Numerical computing
- **openpyxl**: Excel export
- **rich**: Colored terminal output
- **pyyaml**: Configuration file parsing
- **pytest**: Unit testing

## License

MIT License