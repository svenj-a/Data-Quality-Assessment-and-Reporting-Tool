import pandas as pd

from reporting.datetime_format_utils import format_local_timestamp, format_duration, format_interval


def quantity(timeseries_df, scope):
    num_rows = len(timeseries_df)
    num_series = timeseries_df["Generic_Name"].nunique()

    start = format_local_timestamp(scope.start)
    stop = format_local_timestamp(scope.stop)

    return {
        "check_name": "timeseries_quantity",
        "scope": "timeseries",
        "status": "INFO",
        "items_checked": num_rows,
        "issues_found": None,
        "score_percent": None,
        "message": (
            f"Data points: {num_rows:,}\n"
            f"Time series represented: {num_series:,}\n"
            f"Assessed time span: {start} – {stop}"
        ),
        "details": [],
    }


def uniqueness(timeseries_df, timestamp_col="_time"):
    # Find duplicate timestamps within each time series
    duplicates = timeseries_df[
        timeseries_df.duplicated(
            subset=["Generic_Name", timestamp_col],
            keep=False,
        )
    ].sort_values(["Generic_Name", timestamp_col])

    # Count duplicate rows and keep the first occurence for reporting
    duplicate_mask = timeseries_df.duplicated(
        subset=["Generic_Name", timestamp_col],
        keep="first",
    )
    duplicate_rows = int(duplicate_mask.sum())

    # List each duplicated combination of time series and timestamp
    duplicate_groups = duplicates.drop_duplicates(
        subset=["Generic_Name", timestamp_col]
    )

    details = [
        f"{row['Generic_Name']} at {row[timestamp_col]}"
        for _, row in duplicate_groups.iterrows()
    ]

    total = len(timeseries_df)
    if total == 0:
        score = None
        status = ""
        message = "No data points available to assess."
    else:
        score = round(100.0 * (total - duplicate_rows) / total, 2)
        status = "FAIL" if duplicate_rows else "PASS"
        message = (
            f"{duplicate_rows} excess duplicate data points found "
            f"across {len(duplicate_groups)} duplicated "
            f"time-series/timestamp combinations."
            if duplicate_rows
            else None
        )

    return {
        "check_name": "timeseries_uniqueness",
        "scope": "timeseries",
        "status": status,
        "items_checked": total,
        "issues_found": duplicate_rows,
        "score_percent": score,
        "empty_details_message": "All data points are unique.",
        "message": message,
        "details": details,
    }


def completeness(
    timeseries_df,
    on_change=True,
    poll_interval="60s",
    support_interval="15min"
):
    df = timeseries_df[["Generic_Name", "_time"]].copy()
    df["_time"] = pd.to_datetime(df["_time"])
    
    df = df.dropna(subset=["Generic_Name", "_time"])
    
    poll_time = pd.Timedelta(poll_interval)
    support_time = pd.Timedelta(support_interval) + poll_time  # poll interval as tolerance

    total_intervals = 0
    invalid_intervals = 0
    series_with_invalid_intervals = 0
    details = []

    for name, series in df.groupby("Generic_Name"):
        series = series.sort_values("_time")
        time_differences = series["_time"].diff()

        series_invalid = []
        series_total_intervals = len(series) - 1

        for i in range(1, len(series)):
            difference = time_differences.iloc[i]

            total_intervals += 1

            if on_change:
                valid = difference <= support_time
            else:
                valid = difference == poll_time

            if not valid:
                invalid_intervals += 1
                series_invalid.append(f"({format_interval(difference)})")

        if series_invalid:
            series_with_invalid_intervals += 1

            details.append((
                len(series_invalid),
                f"{name}: {len(series_invalid)} invalid intervals (total: {series_total_intervals})"
            ))

    # Sort timeseries by number of invalid intervals
    details.sort(key=lambda item: item[0], reverse=True)

    # Remove the counts used for sorting and keep only the report text
    details = [detail for _, detail in details]

    if total_intervals == 0:
        score = None
        status = ""
        message = "No consecutive data point intervals available to assess."
    else:
        score = round(
            100 * (total_intervals - invalid_intervals)
            / total_intervals,
            2,
        )
        status = "PASS" if invalid_intervals == 0 else "FAIL"

        message = (
            f"Configuration: {'on_change' if on_change else 'fixed interval'} "
            f"(poll interval: {poll_interval}, support interval: {support_interval})"
        )

    return {
        "check_name": "timeseries_completeness",
        "scope": "timeseries",
        "status": status,
        "items_checked": total_intervals,
        "issues_found": invalid_intervals,
        "score_percent": score,
        "message": message,
        "details_heading": (f"{series_with_invalid_intervals:,} time series containing invalid intervals"),
        "details": details,
    }


def coverage(
    ref_df,
    timeseries_df,
    assessment_days,
    on_change,
    poll_interval,
    support_interval,
    timestamp_col="_time",
):

    # Get all required time series from the DPM
    ref_names = ref_df["Generic_Name"].dropna().unique()

    df = timeseries_df[["Generic_Name", timestamp_col]].copy()
    df[timestamp_col] = pd.to_datetime(df[timestamp_col])
    df = df.dropna(subset=["Generic_Name", timestamp_col])

    queried_period = pd.Timedelta(days=assessment_days)

    # Determine allowed deviation from assessment period (2 * support_interval + 2 * poll interval as tolerance)
    if on_change:
        allowed_deviation = 2 * (pd.Timedelta(support_interval) + pd.Timedelta(poll_interval))
    else:
        allowed_deviation = 2 * pd.Timedelta(poll_interval)

    minimum_expected_duration = queried_period - allowed_deviation

    # Calculate AP duration for available time series
    series_durations = (
        df.groupby("Generic_Name")[timestamp_col]
        .agg(first_timestamp="min", last_timestamp="max")
    )

    series_durations["duration"] = (
        series_durations["last_timestamp"]
        - series_durations["first_timestamp"]
    )

    # Include time series missing from AP
    series_durations = series_durations.reindex(ref_names)
    series_durations = series_durations.sort_values("duration", na_position="first")

    # Identify missing (N/A) and short time series
    missing_series = series_durations[
        series_durations["duration"].isna()
    ]

    short_series = series_durations[
        series_durations["duration"].notna()
        & (series_durations["duration"] < minimum_expected_duration)
    ]

    issues = pd.concat([missing_series, short_series])
    issues = issues.sort_values("duration", na_position="first")

    details = [
        f"{name}: {'N/A' if pd.isna(row['duration']) else format_duration(row['duration'])}"
        for name, row in issues.iterrows()
    ]

    items_checked = len(series_durations)
    missing_count = len(missing_series)
    short_count = len(short_series)
    series_with_issues = missing_count + short_count

    if items_checked == 0:
        score = None
        status = ""
        message = "No time series available to assess."
    else:
        score = round(
            100 * (items_checked - series_with_issues) / items_checked,
            2,
        )

        status = "PASS" if series_with_issues == 0 else "FAIL"

        message = (
            f"Minimum expected duration: "
            f"{format_duration(minimum_expected_duration)}; "
            f"Configuration: "
            f"{'on_change' if on_change else 'fixed interval'} "
            f"(poll interval: {poll_interval}, support interval: {support_interval}, allowed deviation: {format_interval(allowed_deviation)})"
        )

    return {
        "check_name": "timeseries_coverage",
        "scope": "timeseries",
        "status": status,
        "items_checked": items_checked,
        "issues_found": series_with_issues,
        "score_percent": score,
        "message": message,
        "details_heading": (f"{missing_count} missing and {short_count} short time series"),
        "details": details,
    }


def type_validity(ref_df, types_df):

    # Add target type from reference data
    assessment_df = types_df.merge(
        ref_df[["Generic_Name", "ZielDatentyp"]],
        on="Generic_Name",
        how="left"
    ).rename(columns={"ZielDatentyp": "target_type"})

    # Extract type suffix from _field
    assessment_df["field_type"] = (
        assessment_df["_field"].str.rsplit("_", n=1).str[-1]
    )

    # Identify time series with multiple type combinations (= inconsistent data types)
    assessment_df["consistent_type"] = ~assessment_df["Generic_Name"].duplicated(keep=False)

    # Identify time series with invalid types
    assessment_df["valid_type"] = (
        (assessment_df["actual_type"] == assessment_df["target_type"]) &
        (assessment_df["field_type"] == assessment_df["target_type"])
    )

    # Collect affected Generic_Names
    issues_df = assessment_df[~assessment_df['consistent_type'] | ~assessment_df["valid_type"]]

    details = []

    for name, group in issues_df.groupby("Generic_Name", sort=True):

        combinations = []

        for _, row in group.iterrows():
            combinations.append(
                f"(target_type: {row['target_type']}; "
                f"field_type: {row['field_type']}; "
                f"actual_type: {row['actual_type']})"
            )

        details.append(
            f"{name}:\n"
            f"  consistent = {str(group['consistent_type'].all()).lower()}, "
            f"  valid = {str(group['valid_type'].all()).lower()} "
            + "\n".join(f" {combination}" for combination in combinations)
        )

    total = assessment_df["Generic_Name"].nunique()
    issues = issues_df["Generic_Name"].nunique()

    if total:
        score = round(100.0 * (total - issues) / total, 2)
        status = "FAIL" if issues else "PASS"
    else:
        score = None
        status = ""

    return {
        "check_name": "timeseries_validity",
        "scope": "timeseries",
        "status": status,
        "items_checked": total,
        "issues_found": issues,
        "score_percent": score,
        "empty_details_message": "All time series have valid and consistent data types.",
        "message": None,
        "details": details,
    }


def monotonicity(
    ref_df,
    timeseries_df,
    value_col="_value",
    timestamp_col="_time",
    tolerance=5
):
    totalizer_names = set(
        ref_df.loc[
            ref_df["measuring_mode"] == "totalizer",
            "Generic_Name",
        ].dropna()
    )

    df = timeseries_df[
        timeseries_df["Generic_Name"].isin(totalizer_names)
    ].copy()

    df[timestamp_col] = pd.to_datetime(df[timestamp_col])

    df = df.dropna(subset=["Generic_Name", timestamp_col, value_col])

    total_series = 0
    invalid_series = 0
    details = []

    for name, series in df.groupby("Generic_Name"):
        series = series.sort_values(timestamp_col).reset_index(drop=True)

        values = series[value_col]
        diffs = values.diff()

        valid_resets = set()

        pending_reset = None

        for position in range(1, len(values)):

            # Check whether a potential reset has started counting again
            if pending_reset is not None and diffs.iloc[position] > 0:

                reset_position, previous_value = pending_reset

                if values.iloc[position] < previous_value:
                    valid_resets.add(reset_position)

                pending_reset = None

            # Identify a potential reset to zero
            if diffs.iloc[position] < -tolerance and values.iloc[position] == 0:
                pending_reset = (
                    position,
                    values.iloc[position - 1]
                )

        # Accept a potential reset if no subsequent increase was observed
        if pending_reset is not None:
            valid_resets.add(pending_reset[0])

        # All negative differences are violations except accepted resets
        violations = [
            position
            for position in range(1, len(values))
            if diffs.iloc[position] < -tolerance
            and position not in valid_resets
        ]

        total_series += 1

        if violations:
            invalid_series += 1

            timestamps = [
                format_local_timestamp(series[timestamp_col].iloc[position])
                for position in violations
            ]

            count = len(violations)
            details.append((
                count,
                f"{name}: {count} decreasing values "
                f"({', '.join(timestamps)})"
            ))

    details.sort(key=lambda item: item[0], reverse=True)
    details = [detail for _, detail in details]

    if total_series == 0:
        score = None
        status = ""
    else:
        score = round(
            100 * (total_series - invalid_series) / total_series,
            2,
        )
        status = "FAIL" if invalid_series > 0 else "PASS"

    return {
        "check_name": "timeseries_monotonicity",
        "scope": "timeseries",
        "status": status,
        "items_checked": total_series,
        "issues_found": invalid_series,
        "score_percent": score,
        "message": None,
        "empty_details_message": "No time series with constraint violations found.",
        "details_heading": "Constraint Violations",
        "details": details,
    }