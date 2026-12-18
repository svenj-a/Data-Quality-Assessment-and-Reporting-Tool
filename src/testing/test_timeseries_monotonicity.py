
import pandas as pd
import pytest

from assessment.timeseries_assessment import monotonicity


@pytest.fixture(autouse=True)
def mock_timestamp_formatter(monkeypatch):
    monkeypatch.setattr(
        "assessment.timeseries_assessment.format_local_timestamp",
        lambda timestamp: timestamp.strftime("%H:%M:%S")
    )


def create_ref_df(data):
    return pd.DataFrame(data, columns=["Generic_Name", "measuring_mode"])


def create_timeseries_df(data):
    df = pd.DataFrame(data, columns=["Generic_Name", "_time", "_value"])
    df["_time"] = pd.to_datetime(df["_time"])
    return df


def test_monotonicity_only_assesses_totalizers():
    ref_df = create_ref_df([
        ("Counter", "totalizer"),
        ("Temperature", "direct"),
    ])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:00:00", 10),
        ("Counter", "2026-01-01 10:01:00", 20),
        ("Temperature", "2026-01-01 10:00:00", 100),
        ("Temperature", "2026-01-01 10:01:00", 50),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_monotonicity_decreasing_values():
    ref_df = create_ref_df([("Counter", "totalizer")])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:00:00", 100),
        ("Counter", "2026-01-01 10:01:00", 50),
        ("Counter", "2026-01-01 10:02:00", 60),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 1
    assert result["score_percent"] == 0.0
    assert result["details"] == [
        "Counter: 1 decreasing values (10:01:00)"
    ]


def test_monotonicity_uses_configured_tolerance():
    ref_df = create_ref_df([("Counter", "totalizer")])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:00:00", 20),
        ("Counter", "2026-01-01 10:01:00", 14),
    ])

    strict_result = monotonicity(ref_df, timeseries_df, tolerance=5)
    relaxed_result = monotonicity(ref_df, timeseries_df, tolerance=6)

    assert strict_result["status"] == "FAIL"
    assert strict_result["issues_found"] == 1

    assert relaxed_result["status"] == "PASS"
    assert relaxed_result["issues_found"] == 0


def test_monotonicity_small_decrease_to_zero_is_ignored():
    ref_df = create_ref_df([("Counter", "totalizer")])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:00:00", 4),
        ("Counter", "2026-01-01 10:01:00", 0),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "PASS"
    assert result["issues_found"] == 0
    assert result["details"] == []


def test_monotonicity_confirmed_reset():
    ref_df = create_ref_df([("Counter", "totalizer")])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:00:00", 100),
        ("Counter", "2026-01-01 10:01:00", 0),
        ("Counter", "2026-01-01 10:02:00", 10),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "PASS"
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_monotonicity_rejects_reset_if_counter_exceeds_previous_value():
    ref_df = create_ref_df([("Counter", "totalizer")])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:00:00", 100),
        ("Counter", "2026-01-01 10:01:00", 0),
        ("Counter", "2026-01-01 10:02:00", 110),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "FAIL"
    assert result["issues_found"] == 1
    assert result["details"] == [
        "Counter: 1 decreasing values (10:01:00)"
    ]


def test_monotonicity_rejects_unexplained_decrease():
    ref_df = create_ref_df([("Counter", "totalizer")])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:00:00", 100),
        ("Counter", "2026-01-01 10:01:00", 80),
        ("Counter", "2026-01-01 10:02:00", 110),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "FAIL"
    assert result["issues_found"] == 1
    assert result["details"] == [
        "Counter: 1 decreasing values (10:01:00)"
    ]


def test_monotonicity_reset_at_end_of_series_is_accepted():
    ref_df = create_ref_df([("Counter", "totalizer")])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:00:00", 100),
        ("Counter", "2026-01-01 10:01:00", 120),
        ("Counter", "2026-01-01 10:02:00", 0),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_monotonicity_multiple_series_sorted_by_severity():
    ref_df = create_ref_df([
        ("Counter_A", "totalizer"),
        ("Counter_B", "totalizer"),
        ("Counter_C", "totalizer"),
    ])

    timeseries_df = create_timeseries_df([
        # Counter_A: one violation
        ("Counter_A", "2026-01-01 10:00:00", 100),
        ("Counter_A", "2026-01-01 10:01:00", 50),
        ("Counter_A", "2026-01-01 10:02:00", 60),

        # Counter_B: two violations
        ("Counter_B", "2026-01-01 10:00:00", 100),
        ("Counter_B", "2026-01-01 10:01:00", 50),
        ("Counter_B", "2026-01-01 10:02:00", 40),

        # Counter_C: no violations
        ("Counter_C", "2026-01-01 10:00:00", 10),
        ("Counter_C", "2026-01-01 10:01:00", 20),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 3
    assert result["issues_found"] == 2
    assert result["score_percent"] == 33.33
    assert len(result["details"]) == 2

    assert result["details"][0].startswith(
        "Counter_B: 2 decreasing values"
    )
    assert result["details"][1].startswith(
        "Counter_A: 1 decreasing values"
    )


def test_monotonicity_sorts_by_timestamp():
    ref_df = create_ref_df([("Counter", "totalizer")])

    timeseries_df = create_timeseries_df([
        ("Counter", "2026-01-01 10:02:00", 30),
        ("Counter", "2026-01-01 10:00:00", 10),
        ("Counter", "2026-01-01 10:01:00", 20),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == "PASS"
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0


def test_monotonicity_no_totalizer_series():
    ref_df = create_ref_df([
        ("Temperature", "instantaneous"),
        ("Pressure", "instantaneous"),
    ])

    timeseries_df = create_timeseries_df([
        ("Temperature", "2026-01-01 10:00:00", 100),
        ("Pressure", "2026-01-01 10:00:00", 200),
    ])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["details"] == []


def test_monotonicity_empty_timeseries():
    ref_df = create_ref_df([("Counter", "totalizer")])
    timeseries_df = create_timeseries_df([])

    result = monotonicity(ref_df, timeseries_df)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["details"] == []
