import pandas as pd

from reporting.datetime_format_utils import format_local_timestamp, format_duration


def quantity(metadata_df, scope):

    num_rows = len(metadata_df)

    tag_names = [
        col for col in metadata_df.columns
        if col not in ["_start", "_stop"]
    ]

    tag_list = ", ".join(f"{tag}" for tag in tag_names)

    # Count time series by measuring mode
    mode_counts = (metadata_df["measuring_mode"].value_counts())

    composition = "\n".join(f"> {mode}: {count}" for mode, count in mode_counts.items())

    # Read assessment stop from metadata_df
    stop = format_local_timestamp(scope.stop)

    return {
        "check_name": "metadata_quantity",
        "scope": "metadata",
        "status": "INFO",
        "items_checked": num_rows,
        "issues_found": None,
        "score_percent": None,
        "message": (
            f"Recorded time series: {num_rows:,}\n"
            f"{composition}\n"
            f"\nRecorded tags: {len(tag_names):,}\n"
            f"> {tag_list}\n"
            f"\nAssessment time: {stop}"
        ),
        "details": [],
    }


def uniqueness(metadata_df):
    names = metadata_df["Generic_Name"].dropna()

    duplicate_mask = names.duplicated(keep="first")
    duplicate_rows = int(duplicate_mask.sum())

    duplicate_names = sorted(
        names[names.duplicated(keep=False)].unique().tolist()
    )

    total = len(names)

    if total == 0:
        score = None
        status = ""
        message = "No non-empty Generic_Names available to assess."
    else:
        score = round(100.0 * (total - duplicate_rows) / total, 2)
        status = "FAIL" if duplicate_rows else "PASS"
        message = (
            f"{duplicate_rows} duplicate Generic_Names found across "
            f"{len(duplicate_names)} distinct names."
            if duplicate_rows
            else None
        )

    return {
        "check_name": "metadata_uniqueness",
        "scope": "metadata",
        "status": status,
        "items_checked": total,
        "issues_found": duplicate_rows,
        "score_percent": score,
        "empty_details_message": "All time series are unique.",
        "message": message,
        "details": duplicate_names,
    }


def completeness_tags(ref_df, metadata_df, tag_columns):
    normalize = lambda col: str(col).split(", ", 1)[0].strip().lower()

    ref_columns = [normalize(col) for col in ref_df.columns]

    required_columns = [
        normalize(col) for col in tag_columns
        if normalize(col) in ref_columns
    ]

    metadata_columns = [normalize(col) for col in metadata_df.columns]

    has_directflow = (metadata_df["measuring_mode"] == "directflow").any()

    if not has_directflow:
        required_columns = [
            col for col in required_columns
            if col != "reference_timeframe"
        ]

    missing_columns = [
        col for col in required_columns
        if col not in metadata_columns
    ]

    total = len(required_columns)
    missing_count = len(missing_columns)

    if total == 0:
        score = None
        status = ""
        message = "No required tag columns available to assess."
    else:
        score = round(100.0 * (total - missing_count) / total, 2)
        status = "FAIL" if missing_count else "PASS"
        message = (
            f"{missing_count} required tag columns are missing."
            if missing_count
            else None
        )

    return {
        "check_name": "metadata_completeness_tags",
        "scope": "metadata",
        "status": status,
        "items_checked": total,
        "issues_found": missing_count,
        "score_percent": score,
        "empty_details_message": "All required tag columns are present.",
        "message": message,
        "details": missing_columns,
    }

def completeness_ts(ref_df, metadata_df):
    ref_names = set(ref_df["Generic_Name"].dropna().unique())
    assess_names = set(metadata_df["Generic_Name"].dropna().unique())

    missing_names = sorted(ref_names - assess_names)

    total = len(ref_names)
    missing_count = len(missing_names)
    present_count = total - missing_count

    if total == 0:
        score = None
        status = ""
        message = "No time series specified for assessment."
    else:
        score = round(100.0 * present_count / total, 2)
        status = "FAIL" if missing_count else "PASS"
        message = (
            f"{missing_count} required time series missing from the assessed dataset."
            if missing_count
            else None
        )

    return {
        "check_name": "metadata_completeness_ts",
        "scope": "metadata",
        "status": status,
        "items_checked": total,
        "issues_found": missing_count,
        "score_percent": score,
        "empty_details_message": "All required time series are present in the data set.",
        "message": message,
        "details": missing_names,
    }


def historical_coverage(hist_cov_df, threshold_days):

    hist_cov_df = hist_cov_df.copy()

    # Convert timestamps to datetime
    hist_cov_df["first"] = pd.to_datetime(hist_cov_df["first"], utc=True)
    hist_cov_df["last"] = pd.to_datetime(hist_cov_df["last"], utc=True)

    # Calculate historical duration
    hist_cov_df["duration"] = hist_cov_df["last"] - hist_cov_df["first"]

    # Sort series by duration
    hist_cov_df = hist_cov_df.sort_values("duration")

    # Calculate summary statistics
    durations = hist_cov_df["duration"]

    if durations.empty:
        average_duration = "N/A"
        min_duration = "N/A"
        max_duration = "N/A"
    else:
        average_duration = format_duration(durations.mean())
        min_duration = format_duration(durations.min())
        max_duration = format_duration(durations.max())

    # Generate details
    details = []

    # Select all time series shorter than threshold
    threshold = pd.Timedelta(days=threshold_days)
    short_series = hist_cov_df[hist_cov_df["duration"] < threshold]

    for name, row in short_series.iterrows():
        details.append(
            f"{name}:\n"
            f"{format_duration(row['duration'])}"
        )

    return {
        "check_name": "metadata_historical_coverage",
        "scope": "metadata",
        "status": "INFO",
        "items_checked": len(hist_cov_df),
        "issues_found": None,
        "score_percent": None,
        "message": (
            f"Assessed time series: {len(hist_cov_df):,}; "
            f"Average duration: {average_duration}; "
            f"Shortest duration: {min_duration}; "
            f"Longest duration: {max_duration}"
        ),
        "empty_details_message": f"No time series shorter than {threshold_days} days.",
        "details_heading": f"{len(short_series):,} time series shorter than {threshold_days} days",
        "details": details,
    }