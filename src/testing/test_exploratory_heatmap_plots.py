
import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from assessment.exploratory_assessment import temporal_resolution_heatmaps


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def create_assess_df(data):
    df = pd.DataFrame(
        data,
        columns=["Generic_Name", "_time"]
    )
    df["_time"] = pd.to_datetime(df["_time"], utc=True)
    return df


def test_heatmap_counts_points_per_support_interval():
    assess_df = create_assess_df([
        ("Temperature", "2026-01-01 09:02:00"),
        ("Temperature", "2026-01-01 09:10:00"),
        ("Temperature", "2026-01-01 09:16:00"),
    ])

    counts_dict, figures, axes_list = temporal_resolution_heatmaps(
        assess_df,
        timezone="UTC",
    )

    counts = counts_dict["Temperature"]

    assert counts.loc["09:00", pd.Timestamp("2026-01-01")] == 2
    assert counts.loc["09:15", pd.Timestamp("2026-01-01")] == 1
    assert counts.loc["09:30", pd.Timestamp("2026-01-01")] == 0
    assert len(figures) == 1
    assert len(axes_list[0]) == 1


def test_heatmap_fills_missing_intervals_with_zero():
    assess_df = create_assess_df([
        ("Temperature", "2026-01-01 09:02:00"),
        ("Temperature", "2026-01-01 11:02:00"),
    ])

    counts_dict, _, _ = temporal_resolution_heatmaps(
        assess_df,
        timezone="UTC",
    )

    counts = counts_dict["Temperature"]

    assert counts.loc["09:00", pd.Timestamp("2026-01-01")] == 1
    assert counts.loc["10:00", pd.Timestamp("2026-01-01")] == 0
    assert counts.loc["11:00", pd.Timestamp("2026-01-01")] == 1


def test_heatmap_separates_multiple_dates():
    assess_df = create_assess_df([
        ("Temperature", "2026-01-01 09:02:00"),
        ("Temperature", "2026-01-02 09:05:00"),
    ])

    counts_dict, _, _ = temporal_resolution_heatmaps(
        assess_df,
        timezone="UTC",
    )

    counts = counts_dict["Temperature"]

    assert counts.loc["09:00", pd.Timestamp("2026-01-01")] == 1
    assert counts.loc["09:00", pd.Timestamp("2026-01-02")] == 1
    assert counts.shape[1] == 2


def test_heatmap_separates_multiple_time_series():
    assess_df = create_assess_df([
        ("Temperature", "2026-01-01 09:02:00"),
        ("Temperature", "2026-01-01 09:05:00"),
        ("Pressure", "2026-01-01 09:10:00"),
    ])

    counts_dict, _, _ = temporal_resolution_heatmaps(
        assess_df,
        timezone="UTC",
    )

    assert set(counts_dict.keys()) == {"Temperature", "Pressure"}

    assert counts_dict["Temperature"].loc[
        "09:00", pd.Timestamp("2026-01-01")
    ] == 2

    assert counts_dict["Pressure"].loc[
        "09:00", pd.Timestamp("2026-01-01")
    ] == 1


def test_heatmap_converts_timestamps_to_local_timezone():
    assess_df = create_assess_df([
        ("Temperature", "2026-01-01 23:10:00"),
    ])

    counts_dict, _, _ = temporal_resolution_heatmaps(
        assess_df,
        timezone="Europe/Berlin",
    )

    counts = counts_dict["Temperature"]

    # 23:10 UTC corresponds to 00:10 on the next day in CET
    assert counts.loc["00:00", pd.Timestamp("2026-01-02")] == 1


def test_heatmap_supports_custom_interval():
    assess_df = create_assess_df([
        ("Temperature", "2026-01-01 09:02:00"),
        ("Temperature", "2026-01-01 09:10:00"),
        ("Temperature", "2026-01-01 09:16:00"),
    ])

    counts_dict, _, _ = temporal_resolution_heatmaps(
        assess_df,
        support_interval="30min",
        timezone="UTC",
    )

    counts = counts_dict["Temperature"]

    assert counts.loc["09:00", pd.Timestamp("2026-01-01")] == 3
    assert counts.loc["09:30", pd.Timestamp("2026-01-01")] == 0


def test_heatmap_creates_multiple_figures_when_needed():
    assess_df = create_assess_df([
        (f"Series_{i}", "2026-01-01 09:02:00")
        for i in range(5)
    ])

    counts_dict, figures, axes_list = temporal_resolution_heatmaps(
        assess_df,
        timezone="UTC",
        n_cols=2,
        n_rows=2,
    )

    assert len(counts_dict) == 5
    assert len(figures) == 2
    assert [len(axes) for axes in axes_list] == [4, 1]
    assert [len(fig.axes) for fig in figures] == [5, 5]


def test_heatmap_returns_correct_figure_structure():
    assess_df = create_assess_df([
        ("Temperature", "2026-01-01 09:02:00"),
        ("Pressure", "2026-01-01 09:10:00"),
    ])

    counts_dict, figures, axes_list = temporal_resolution_heatmaps(
        assess_df,
        timezone="UTC",
        n_cols=2,
        n_rows=2,
    )

    assert len(figures) == 1
    assert len(axes_list) == 1
    assert len(axes_list[0]) == 2

    assert axes_list[0][0].get_title(loc="left") == "Temperature"
    assert axes_list[0][1].get_title(loc="left") == "Pressure"

    # One shared colorbar plus four subplot positions
    assert len(figures[0].axes) == 5


def test_heatmap_raises_error_when_required_columns_are_missing():
    assess_df = pd.DataFrame({
        "Generic_Name": ["Temperature"],
    })

    with pytest.raises(ValueError):
        temporal_resolution_heatmaps(assess_df)


def test_heatmap_raises_error_when_no_time_series_are_available():
    assess_df = pd.DataFrame({
        "Generic_Name": [None, None],
        "_time": pd.to_datetime([
            "2026-01-01 09:00:00",
            "2026-01-01 10:00:00",
        ], utc=True),
    })

    with pytest.raises(ValueError, match="No time series found"):
        temporal_resolution_heatmaps(assess_df)
