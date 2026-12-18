import pandas as pd

import ingestion.influx_loader as influx_loader
import assessment.metadata_assessment as metadata
import assessment.timeseries_assessment as time_series
import assessment.exploratory_assessment as exploratory
import ingestion.dataset_filtering as filtering

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from storage.result_storage import save_evaluation
from reporting.report_generation import generate_report


@dataclass(frozen=True)
class AssessmentScope:
    names: tuple[str, ...]
    start: datetime
    stop: datetime


def create_assessment_scope(ref_df, assessment_days=7, assessment_stop=None):
    if assessment_stop is None:
        stop = datetime.now(timezone.utc)
    else:
        stop = pd.Timestamp(assessment_stop)
        if stop.tzinfo is None:
            stop = stop.tz_localize("UTC")
        else:
            stop = stop.tz_convert("UTC")
        stop = stop.to_pydatetime()

    names = tuple(ref_df["Generic_Name"].dropna().astype(str).unique())

    return AssessmentScope(
        names=names,
        start=stop - timedelta(days=assessment_days),
        stop=stop
    )

# Assessment configuration
CUSTOMER = "Kunde_1"
REFERENCE_DATA = f"DPM/DPM_{CUSTOMER}.csv"
DAYS_SINCE_DATA_ACQUISITION = 365

ON_CHANGE = True
POLL_INTERVAL = "60s"
SUPPORT_INTERVAL = "15min"

ASSESSMENT_PERIOD_DAYS = 7
ASSESSMENT_STOP = None  # Set None to use now() as default and any timestamp in "YYYY-MM-DD HH:MM:SS" format (UTC) for custom assessment period

DIMENSIONS_TO_CHECK = [
    "quantity",
    "uniqueness",
    "completeness",
    "coverage",
    "type_validity",
    "plausibility",
    "outliers",
    "temporal_resolution"
]

# List all tags that might potentially exist in Influx
TAG_COLUMNS = [
    "Generic_Name",
    "ident",
    "Messgroesse",
    "unit",
    "messstelle",
    "unit_metric",
    "measuring_mode",
    "reference_timeframe",
    "interne_Zaehlernummer",
    "medium",
    "Kategorie",
    "in_pool",
    "out_pool",
    "interner_Hauptverbraucher",
    # Custom tags
    "messstelle_legacy",
    "Trafostation",
    "Gebaeudenummer",
    "Hauptverteilung",
    "Unterverteilung"
]

# Main function
def main():

    # Load reference data from DPM
    ref_df = pd.read_csv(REFERENCE_DATA, skiprows=1, header=0, sep=";", dtype="string")
    ref_df = filtering.remove_template_artifacts(ref_df)
    ref_df = filtering.exclude_inactive_ts(ref_df)  # Exclude time series for which no data acquistion is configured
    ref_df = filtering.exclude_preagg_ts(ref_df)  # Exclude preagg time series where no raw data is available
        
    print(f"\nReference DPM rows after cleanup: {len(ref_df)}")

    scope = create_assessment_scope(ref_df, assessment_days=ASSESSMENT_PERIOD_DAYS, assessment_stop=ASSESSMENT_STOP)
    
    # Load data from InfluxDB
    metadata_df = influx_loader.load_metadata(scope)

    timeseries_df = influx_loader.load_timeseries_data(scope)
    
    # Run selected checks
    results = []

    # Metadata checks
    if "quantity" in DIMENSIONS_TO_CHECK:
        results.append(metadata.quantity(metadata_df, scope))

    if "uniqueness" in DIMENSIONS_TO_CHECK:
        results.append(metadata.uniqueness(metadata_df))

    if "completeness" in DIMENSIONS_TO_CHECK:
        results.append(metadata.completeness_ts(ref_df, metadata_df))
        results.append(metadata.completeness_tags(ref_df, metadata_df, TAG_COLUMNS))

    if "coverage" in DIMENSIONS_TO_CHECK:
        hist_cov_df = influx_loader.load_historical_coverage_data(scope)
        results.append(metadata.historical_coverage(hist_cov_df=hist_cov_df, threshold_days=DAYS_SINCE_DATA_ACQUISITION))

    # Time series checks
    if "quantity" in DIMENSIONS_TO_CHECK:
        results.append(time_series.quantity(timeseries_df, scope))

    if "uniqueness" in DIMENSIONS_TO_CHECK:
        results.append(time_series.uniqueness(timeseries_df))

    if "completeness" in DIMENSIONS_TO_CHECK:
        results.append(time_series.completeness(timeseries_df, on_change=ON_CHANGE, poll_interval=POLL_INTERVAL, support_interval=SUPPORT_INTERVAL))

    if "coverage" in DIMENSIONS_TO_CHECK:
        results.append(time_series.coverage(ref_df, timeseries_df, assessment_days=ASSESSMENT_PERIOD_DAYS, on_change=ON_CHANGE, poll_interval=POLL_INTERVAL, support_interval=SUPPORT_INTERVAL))

    if "type_validity" in DIMENSIONS_TO_CHECK:
        types_df = influx_loader.load_timeseries_types(scope)
        results.append(time_series.type_validity(ref_df=ref_df, types_df=types_df))

    if "plausibility" in DIMENSIONS_TO_CHECK:
        results.append(time_series.monotonicity(metadata_df, timeseries_df))

    # Initialize result lists for exploratory visualizations
    iqr_figures = []
    heatmap_figures = []

    # Exploratory checks
    if "outliers" in DIMENSIONS_TO_CHECK:
        iqr_analysis = exploratory._calculate_iqr_results(ref_df, timeseries_df)

        results.append(exploratory.iqr_outliers(iqr_analysis))
        iqr_figures, _ = exploratory.iqr_outlier_plots(iqr_analysis)

    if "temporal_resolution" in DIMENSIONS_TO_CHECK:
        _, heatmap_figures, _ = exploratory.temporal_resolution_heatmaps(timeseries_df, support_interval=SUPPORT_INTERVAL)

    # Save results in SQLite
    run_id = save_evaluation(results, source_name=CUSTOMER, reference_name=REFERENCE_DATA)

    # Generate pdf report
    output_report = f"reports/DQ_report_{run_id}_{CUSTOMER}.pdf"

    generate_report(run_id=run_id, output_path=output_report, iqr_figures=iqr_figures, heatmap_figures=heatmap_figures)

    print(f"\nEvaluation run {run_id} completed.")
    print(f"Report generated: {output_report}\n")


if __name__ == "__main__":
    main()