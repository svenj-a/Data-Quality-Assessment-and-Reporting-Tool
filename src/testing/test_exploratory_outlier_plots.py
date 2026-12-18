
import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import pytest

from assessment.exploratory_assessment import iqr_outlier_plots


@pytest.fixture(autouse=True)
def close_figures():
    yield
    plt.close("all")


def create_iqr_analysis(series_data):
    """
    Create a minimal IQR analysis result for plotting tests.

    series_data is a list of dictionaries containing:
        name, values, outliers, lower_limit, upper_limit
    """

    plot_records = []
    summary_records = []

    for series in series_data:
        for i, (value, is_outlier) in enumerate(
            zip(series["values"], series["outliers"])
        ):
            plot_records.append({
                "Generic_Name": series["name"],
                "_time": pd.Timestamp("2026-01-01 10:00:00")
                         + pd.Timedelta(minutes=i),
                "_value": value,
                "is_outlier": is_outlier,
                "measuring_mode": "direct",
            })

        summary_records.append({
            "Generic_Name": series["name"],
            "measuring_mode": "direct",
            "value_label": "_value",
            "n_values": len(series["values"]),
            "q1": 10,
            "median": 11,
            "q3": 12,
            "iqr": 2,
            "lower_limit": series["lower_limit"],
            "upper_limit": series["upper_limit"],
            "outlier_count": sum(series["outliers"]),
        })

    plot_data = pd.DataFrame(plot_records)
    series_summary = pd.DataFrame(summary_records)

    return {
        "plot_data": plot_data,
        "series_summary": series_summary,
        "value_col": "_value",
        "time_col": "_time",
    }



def test_iqr_outlier_plots_creates_one_subplot_per_series():
    analysis = create_iqr_analysis([
        {
            "name": "Temperature",
            "values": [10, 11, 100],
            "outliers": [False, False, True],
            "lower_limit": 7,
            "upper_limit": 15,
        },
        {
            "name": "Pressure",
            "values": [10, 11],
            "outliers": [False, False],
            "lower_limit": 7,
            "upper_limit": 15,
        },
    ])

    figures, axes_list = iqr_outlier_plots(analysis)

    assert len(figures) == 1
    assert len(axes_list) == 1
    assert len(axes_list[0]) == 1

    ax = axes_list[0][0]

    assert ax.get_title(loc="left") == "Temperature"
    assert ax.get_ylabel() == "_value"

    assert len(ax.collections) == 2
    assert len(ax.collections[0].get_offsets()) == 2
    assert len(ax.collections[1].get_offsets()) == 1

    assert len(ax.lines) == 2
    assert len(ax.patches) == 1


def test_iqr_outlier_plots_creates_multiple_figures_when_needed():
    analysis = create_iqr_analysis([
        {
            "name": f"Series_{i}",
            "values": [10, 100],
            "outliers": [False, True],
            "lower_limit": 7,
            "upper_limit": 15,
        }
        for i in range(5)
    ])

    figures, axes_list = iqr_outlier_plots(
        analysis,
        n_cols=2,
        n_rows=2,
    )

    # Four plots fit on each figure, so five series require two figures
    assert len(figures) == 2

    # The first figure has four active plots, the second has one
    assert [len(axes) for axes in axes_list] == [4, 1]

    # Each figure contains four subplot positions (unused positions are created and hidden)
    assert [len(fig.axes) for fig in figures] == [4, 4]


def test_iqr_outlier_plots_respects_custom_grid_dimensions():
    analysis = create_iqr_analysis([
    {
        "name": f"Series_{i}",
        "values": [10, 100],
        "outliers": [False, True],
        "lower_limit": 7,
        "upper_limit": 15,
    }
        for i in range(3)
    ])

    figures, axes_list = iqr_outlier_plots(
        analysis,
        n_cols=3,
        n_rows=1,
    )

    assert len(figures) == 1
    assert len(axes_list) == 1
    assert len(axes_list[0]) == 3
    assert len(figures[0].axes) == 3


def test_iqr_outlier_plots_returns_empty_lists_when_no_series():
    analysis = {
        "plot_data": pd.DataFrame({
            "Generic_Name": pd.Series(dtype="object"),
            "_time": pd.Series(dtype="datetime64[ns]"),
            "_value": pd.Series(dtype="float64"),
            "is_outlier": pd.Series(dtype="bool"),
        }),
        "series_summary": pd.DataFrame(columns=[
            "Generic_Name",
            "outlier_count",
        ]),
        "value_col": "_value",
        "time_col": "_time",
    }

    figures, axes_list = iqr_outlier_plots(analysis)

    assert figures == []
    assert axes_list == []