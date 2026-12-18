# Data-Quality-Assessment-and-Reporting-Tool
In the scope of a bachelor thesis a prototype for a data quality assessment and reporting tool is developed to support PDCA-based data quality management systems.

## Project Structure
```
├── reports
│   ├── DQ_report_1_customer_1.pdf
│   └── DQ_report_2_customer_2.pdf
├── src
│   ├── assessment
│   │   ├── exploratory_assessment.py
│   │   ├── metadata_assessment.py
│   │   └── timeseries_assessment.py
│   ├── ingestion
│   │   ├── dataset_filtering.py
│   │   └── influx_loader.py
│   ├── reporting
│   │   ├── datetime_format_utils.py
│   │   ├── report_generation.py
│   │   └── report_radar_chart.py
│   ├── storage
│   │   └── result_storage.py
│   ├── testing                                             # unit tests for assessment functions
│   │   ├── test_exploratory_heatmap_plots.py
│   │   ├── test_exploratory_iqr_outliers.py
│   │   ├── test_exploratory_outlier_plots.py
│   │   ├── test_metadata_completeness_tags.py
│   │   ├── test_metadata_completeness_ts.py
│   │   ├── test_metadata_quantity.py
│   │   ├── test_metadata_uniqueness.py
│   │   ├── test_timeseries_completeness.py
│   │   ├── test_timeseries_coverage.py
│   │   ├── test_timeseries_historical_coverage.py
│   │   ├── test_timeseries_monotonicity.py
│   │   ├── test_timeseries_quantity.py
│   │   ├── test_timeseries_uniqueness.py
│   │   └── test_timeseries_validity.py
│   └── main.py
├── .coveragerc                                             # configuration for test coverage calculation
├── .gitignore
├── pytest.ini                                              # path configuration for unit tests
├── README.md
└── requirements.txt
```

The data flow through the application and interdenpency of modules is schematically depicted below:

![Schematic visualization of data flow and module interdependency](<Architecture Implementation.png>)

## Setup Instructions
The project is created in a virtual environment with all dependencies installed. After cloning the repository, create and activate the virtual environment. Enter the following commands in a bash terminal (Windows):
```
python -m venv .venv
source .venv\Scripts\activate
```
Install the requirements saved to requirements.txt:
```
pip install -r requirements.txt
```

## Test Suite
Unit tests cover all functions of the three assessment modules. To run the tests execute the following command:
```
pytest -v
```
To receive a test coverage report as html file run:
```
pytest --cov --cov-report=html --cov-report=term-missing -v
```
