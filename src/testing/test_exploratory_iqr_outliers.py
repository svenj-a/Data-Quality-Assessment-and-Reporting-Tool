
import pandas as pd
import pytest

from assessment.exploratory_assessment import (
    _calculate_iqr_results,
    iqr_outliers,
)


def create_ref_df(data):
    return pd.DataFrame(
        data,
        columns=["Generic_Name", "measuring_mode"]
    )


def create_timeseries_df(data):
    df = pd.DataFrame(
        data,
        columns=["Generic_Name", "_time", "_value"]
    )
    df["_time"] = pd.to_datetime(df["_time"])
    return df


def test_iqr_calculates_outliers_for_direct_measurements():
    ref_df = create_ref_df([
        ("Temperature", "direct"),
    ])

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 10),
        ("Temperature", "2026-01-01 10:01:00", 11),
        ("Temperature", "2026-01-01 10:02:00", 10),
        ("Temperature", "2026-01-01 10:03:00", 12),
        ("Temperature", "2026-01-01 10:04:00", 11),
        ("Temperature", "2026-01-01 10:05:00", 10),
        ("Temperature", "2026-01-01 10:06:00", 100),
    ])

    result = _calculate_iqr_results(ref_df, timeseries_df)

    assert result["total_values"] == 7
    assert result["total_timeseries"] == 1
    assert result["outlier_count"] == 1
    assert result["plot_data"]["is_outlier"].sum() == 1
    assert result["plot_data"].loc[
        result["plot_data"]["is_outlier"], "_value"
    ].iloc[0] == 100


def test_iqr_factor_changes_outlier_detection():
    ref_df = create_ref_df([
        ("Temperature", "direct"),
    ])

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 10),
        ("Temperature", "2026-01-01 10:01:00", 11),
        ("Temperature", "2026-01-01 10:02:00", 12),
        ("Temperature", "2026-01-01 10:03:00", 13),
        ("Temperature", "2026-01-01 10:04:00", 14),
        ("Temperature", "2026-01-01 10:05:00", 20),
    ])

    result_default = _calculate_iqr_results(
        ref_df, timeseries_df, iqr_factor=1.5
    )
    result_higher = _calculate_iqr_results(
        ref_df, timeseries_df, iqr_factor=3.0
    )

    assert result_default["outlier_count"] == 1
    assert result_higher["outlier_count"] == 0


def test_iqr_uses_first_differences_for_totalizers():
    ref_df = create_ref_df([
        ("Energy", "totalizer"),
    ])

    timeseries_df = create_timeseries_df([
        ("Energy", "2026-01-01 10:00:00", 100),
        ("Energy", "2026-01-01 10:01:00", 110),
        ("Energy", "2026-01-01 10:02:00", 120),
        ("Energy", "2026-01-01 10:03:00", 130),
        ("Energy", "2026-01-01 10:04:00", 140),
        ("Energy", "2026-01-01 10:05:00", 150),
        ("Energy", "2026-01-01 10:06:00", 240),
    ])

    result = _calculate_iqr_results(ref_df, timeseries_df)

    assert result["total_values"] == 6
    assert result["outlier_count"] == 1
    assert result["plot_data"]["_value"].tolist() == [
        10, 10, 10, 10, 10, 90
    ]
    assert result["plot_data"]["is_outlier"].sum() == 1
    assert result["series_summary"].iloc[0]["value_label"] == (
        "First difference of _value"
    )


def test_iqr_ignores_unsupported_measuring_modes():
    ref_df = create_ref_df([
        ("Temperature", "direct"),
        ("Pressure", "calculated"),
    ])

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 10),
        ("Pressure", "2026-01-01 10:00:00", 100),
    ])

    result = _calculate_iqr_results(ref_df, timeseries_df)

    assert result["total_timeseries"] == 1
    assert result["total_values"] == 1
    assert result["plot_data"]["Generic_Name"].unique().tolist() == [
        "Temperature"
    ]


def test_iqr_ignores_missing_values():
    ref_df = create_ref_df([
        ("Temperature", "direct"),
    ])

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 10),
        ("Temperature", "2026-01-01 10:01:00", 11),
        ("Temperature", "2026-01-01 10:02:00", None),
        ("Temperature", "2026-01-01 10:03:00", 12),
        ("Temperature", "2026-01-01 10:04:00", 11),
        ("Temperature", "2026-01-01 10:05:00", 10),
        ("Temperature", "2026-01-01 10:06:00", 100),
    ])

    result = _calculate_iqr_results(ref_df, timeseries_df)

    assert result["total_values"] == 6
    assert result["outlier_count"] == 1
    assert result["plot_data"]["_value"].isna().sum() == 0


def test_iqr_calculates_limits_independently_per_series():
    ref_df = create_ref_df([
        ("Temperature", "direct"),
        ("Pressure", "direct"),
    ])

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 10),
        ("Temperature", "2026-01-01 10:01:00", 11),
        ("Temperature", "2026-01-01 10:02:00", 10),
        ("Temperature", "2026-01-01 10:03:00", 12),
        ("Temperature", "2026-01-01 10:04:00", 11),
        ("Temperature", "2026-01-01 10:05:00", 10),
        ("Temperature", "2026-01-01 10:06:00", 100),

        ("Pressure", "2026-01-01 10:00:00", 1000),
        ("Pressure", "2026-01-01 10:01:00", 1001),
        ("Pressure", "2026-01-01 10:02:00", 1000),
        ("Pressure", "2026-01-01 10:03:00", 1002),
        ("Pressure", "2026-01-01 10:04:00", 1001),
        ("Pressure", "2026-01-01 10:05:00", 1000),
        ("Pressure", "2026-01-01 10:06:00", 1100),
    ])

    result = _calculate_iqr_results(ref_df, timeseries_df)

    assert result["total_timeseries"] == 2
    assert result["outlier_count"] == 2
    assert result["series_summary"]["outlier_count"].tolist() == [
        1, 1
    ]


def test_iqr_details_are_sorted_by_outlier_count():
    ref_df = create_ref_df([
        ("Series_A", "direct"),
        ("Series_B", "direct"),
    ])

    timeseries_df = create_timeseries_df([
        *[
            ("Series_A", f"2026-01-01 10:{i:02d}:00", 0)
            for i in range(8)
        ],
        ("Series_A", "2026-01-01 10:08:00", 100),

        *[
            ("Series_B", f"2026-01-01 11:{i:02d}:00", 0)
            for i in range(8)
        ],
        ("Series_B", "2026-01-01 11:08:00", 100),
        ("Series_B", "2026-01-01 11:09:00", 200),
    ])

    result = _calculate_iqr_results(ref_df, timeseries_df)

    assert result["outlier_count"] == 3
    assert "Series_B:" in result["details"][0]
    assert "2 outliers" in result["details"][0]
    assert "Series_A:" in result["details"][1]
    assert "1 outliers" in result["details"][1]


def test_iqr_outliers_returns_pass_when_no_outliers():
    ref_df = create_ref_df([
        ("Temperature", "direct"),
    ])

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 10),
        ("Temperature", "2026-01-01 10:01:00", 11),
        ("Temperature", "2026-01-01 10:02:00", 10),
        ("Temperature", "2026-01-01 10:03:00", 12),
        ("Temperature", "2026-01-01 10:04:00", 11),
    ])

    analysis = _calculate_iqr_results(ref_df, timeseries_df)
    result = iqr_outliers(analysis)

    assert result["check_name"] == "exploratory_iqr_outliers"
    assert result["scope"] == "exploratory"
    assert result["status"] == "PASS"
    assert result["items_checked"] == 5
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["message"] == "No statistical outliers detected."
    assert result["details"] == []


def test_iqr_outliers_returns_info_when_outliers_exist():
    ref_df = create_ref_df([
        ("Temperature", "direct"),
    ])

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 10),
        ("Temperature", "2026-01-01 10:01:00", 11),
        ("Temperature", "2026-01-01 10:02:00", 10),
        ("Temperature", "2026-01-01 10:03:00", 12),
        ("Temperature", "2026-01-01 10:04:00", 11),
        ("Temperature", "2026-01-01 10:05:00", 10),
        ("Temperature", "2026-01-01 10:06:00", 100),
    ])

    analysis = _calculate_iqr_results(ref_df, timeseries_df)
    result = iqr_outliers(analysis)

    assert result["status"] == "INFO"
    assert result["items_checked"] == 7
    assert result["issues_found"] == 1
    assert result["score_percent"] == 85.71
    assert result["message"] == (
        "Assessed 1 time series "
        "with IQR factor 1.5."
    )
    assert result["details"] == analysis["details"]


def test_iqr_outliers_returns_empty_status_when_no_data():
    ref_df = create_ref_df([
        ("Pressure", "calculated"),
    ])

    timeseries_df = create_timeseries_df([
        ("Pressure", "2026-01-01 10:00:00", 100),
    ])

    analysis = _calculate_iqr_results(ref_df, timeseries_df)
    result = iqr_outliers(analysis)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["message"] == "No data points available to assess."
    assert result["details"] == []


def test_iqr_raises_error_when_reference_columns_are_missing():
    ref_df = pd.DataFrame({
        "Generic_Name": ["Temperature"],
    })

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 10),
    ])

    with pytest.raises(ValueError):
        _calculate_iqr_results(ref_df, timeseries_df)


def test_iqr_raises_error_when_timeseries_columns_are_missing():
    ref_df = create_ref_df([
        ("Temperature", "direct"),
    ])

    timeseries_df = pd.DataFrame({
        "Generic_Name": ["Temperature"],
        "_time": pd.to_datetime(["2026-01-01 10:00:00"]),
    })

    with pytest.raises(ValueError):
        _calculate_iqr_results(ref_df, timeseries_df)
