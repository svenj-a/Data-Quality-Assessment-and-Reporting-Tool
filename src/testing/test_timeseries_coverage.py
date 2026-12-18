
import pandas as pd

from assessment.timeseries_assessment import coverage


def create_dataframes(data, ref_names=None):
    timeseries_df = pd.DataFrame(
        data, columns=["Generic_Name", "_time"]
    )
    timeseries_df["_time"] = pd.to_datetime(timeseries_df["_time"])

    if ref_names is None:
        ref_names = timeseries_df["Generic_Name"].dropna().unique()

    ref_df = pd.DataFrame({"Generic_Name": ref_names})

    return ref_df, timeseries_df


def test_coverage_on_change_sufficient_duration():
    ref_df, timeseries_df = create_dataframes([
        ("Temperature", "2026-01-01 10:00:00"),
        ("Temperature", "2026-01-01 10:30:00"),
    ])

    result = coverage(ref_df, timeseries_df, assessment_days=1/24, on_change=True, poll_interval="60s", support_interval="15min")

    assert result["status"] == "PASS"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_coverage_on_change_insufficient_duration():
    ref_df, timeseries_df = create_dataframes([
        ("Temperature", "2026-01-01 10:00:00"),
        ("Temperature", "2026-01-01 10:20:00"),
    ])

    result = coverage(ref_df, timeseries_df, assessment_days=1/24, on_change=True, poll_interval="60s", support_interval="15min")

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 1
    assert result["score_percent"] == 0.0
    assert len(result["details"]) == 1
    assert result["details"][0].startswith("Temperature:")


def test_coverage_fixed_interval_sufficient_duration():
    ref_df, timeseries_df = create_dataframes([
        ("Temperature", "2026-01-01 10:00:00"),
        ("Temperature", "2026-01-01 10:59:00"),
    ])

    result = coverage(ref_df, timeseries_df, assessment_days=1/24, on_change=False, poll_interval="60s", support_interval="15min")

    assert result["status"] == "PASS"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0


def test_coverage_fixed_interval_insufficient_duration():
    ref_df, timeseries_df = create_dataframes([
        ("Temperature", "2026-01-01 10:00:00"),
        ("Temperature", "2026-01-01 10:50:00"),
    ])

    result = coverage(ref_df, timeseries_df, assessment_days=1/24, on_change=False, poll_interval="60s", support_interval="15min")

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 1
    assert result["score_percent"] == 0.0
    assert result["details"][0].startswith("Temperature:")


def test_coverage_multiple_series_sorted_by_duration():
    ref_df, timeseries_df = create_dataframes([
        ("Long", "2026-01-01 10:00:00"),
        ("Long", "2026-01-01 10:40:00"),
        ("Medium", "2026-01-01 10:00:00"),
        ("Medium", "2026-01-01 10:20:00"),
        ("Short", "2026-01-01 10:00:00"),
        ("Short", "2026-01-01 10:10:00"),
    ])

    result = coverage(ref_df, timeseries_df, assessment_days=1/24, on_change=True, poll_interval="60s", support_interval="15min")

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 3
    assert result["issues_found"] == 2
    assert result["score_percent"] == 33.33
    assert len(result["details"]) == 2
    assert result["details"][0].startswith("Short:")
    assert result["details"][1].startswith("Medium:")


def test_coverage_missing_time_series():
    ref_df = pd.DataFrame({
        "Generic_Name": ["Temperature", "Pressure"]
    })

    timeseries_df = pd.DataFrame({
        "Generic_Name": ["Temperature", "Temperature"],
        "_time": pd.to_datetime([
            "2026-01-01 10:00:00",
            "2026-01-01 10:59:00",
        ]),
    })

    result = coverage(ref_df, timeseries_df, assessment_days=1/24, on_change=False, poll_interval="60s", support_interval="15min")

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 1
    assert result["score_percent"] == 50.0
    assert result["details"] == ["Pressure: N/A"]


def test_coverage_no_time_series_available():
    ref_df = pd.DataFrame({
        "Generic_Name": []
    })

    timeseries_df = pd.DataFrame({
        "Generic_Name": [],
        "_time": [],
        "_value": [],
    })

    result = coverage(ref_df, timeseries_df, assessment_days=1/24, on_change=False, poll_interval="60s", support_interval="15min")

    assert result["items_checked"] == 0
    assert result["score_percent"] is None
    assert result["status"] == ""
    assert result["message"] == "No time series available to assess."
    assert result["issues_found"] == 0