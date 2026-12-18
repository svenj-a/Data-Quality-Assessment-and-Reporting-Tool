
import pandas as pd

from assessment.timeseries_assessment import completeness


def test_completeness_fixed_interval_all_valid():
    df = pd.DataFrame({
        "Generic_Name": ["Temperature"] * 3,
        "_time": pd.to_datetime([
            "2026-01-01 10:00:00",
            "2026-01-01 10:01:00",
            "2026-01-01 10:02:00",
        ]),
    })

    result = completeness(df, on_change=False)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_completeness_fixed_interval_invalid_gap():
    df = pd.DataFrame({
        "Generic_Name": ["Temperature"] * 3,
        "_time": pd.to_datetime([
            "2026-01-01 10:00:00",
            "2026-01-01 10:01:00",
            "2026-01-01 10:03:00",
        ]),
    })

    result = completeness(df, on_change=False)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 1
    assert result["score_percent"] == 50.0
    assert result["details"] == ["Temperature: 1 invalid intervals (total: 2)"]


def test_completeness_on_change_all_valid():
    df = pd.DataFrame({
        "Generic_Name": ["Temperature"] * 3,
        "_time": pd.to_datetime([
            "2026-01-01 10:00:00",
            "2026-01-01 10:05:00",
            "2026-01-01 10:20:00",
        ]),
    })

    result = completeness(df, on_change=True)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0


def test_completeness_on_change_invalid_gap():
    df = pd.DataFrame({
        "Generic_Name": ["Temperature"] * 2,
        "_time": pd.to_datetime([
            "2026-01-01 10:00:00",
            "2026-01-01 10:20:00",
        ]),
    })

    result = completeness(df, on_change=True)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 1
    assert result["score_percent"] == 0.0
    assert result["details"] == ["Temperature: 1 invalid intervals (total: 1)"]


def test_completeness_multiple_series_sorted_by_invalid_count():
    df = pd.DataFrame({
        "Generic_Name": [
            "Temperature", "Temperature", "Temperature",
            "Pressure", "Pressure", "Pressure",
        ],
        "_time": pd.to_datetime([
            "2026-01-01 10:00:00",
            "2026-01-01 10:03:00",
            "2026-01-01 10:06:00",
            "2026-01-01 10:00:00",
            "2026-01-01 10:01:00",
            "2026-01-01 10:03:00",
        ]),
    })

    result = completeness(df, on_change=False)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 4
    assert result["issues_found"] == 3
    assert result["score_percent"] == 25.0
    assert result["details"] == [
        "Temperature: 2 invalid intervals (total: 2)",
        "Pressure: 1 invalid intervals (total: 2)",
    ]


def test_completeness_ignores_missing_values():
    df = pd.DataFrame({
        "Generic_Name": [
            "Temperature", None, "Temperature", "Temperature"
        ],
        "_time": pd.to_datetime([
            "2026-01-01 10:00:00",
            "2026-01-01 10:01:00",
            "2026-01-01 10:01:00",
            "2026-01-01 10:02:00",
        ]),
    })

    result = completeness(df, on_change=False)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0


def test_completeness_no_intervals_available():
    df = pd.DataFrame({
        "Generic_Name": ["Temperature"],
        "_time": pd.to_datetime(["2026-01-01 10:00:00"]),
    })

    result = completeness(df)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["message"] == (
        "No consecutive data point intervals available to assess."
    )
    assert result["details"] == []
