import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import textwrap

from matplotlib.lines import Line2D


def _calculate_iqr_results(
    ref_df,
    timeseries_df,
    value_col="_value",
    time_col="_time",
    iqr_factor=1.5,
):
    """
    Calculate IQR limits and identify outliers for different measuring modes.
    For totalizers the first difference is evaluated.
    Direct and directflow series are directly analyzed.

    Returns:
        Dictionary containing:
            plot_data: DataFrame with values and outlier flags
            series_summary: DataFrame with IQR statistics per time series
            total_values: Number of valid values
            outlier_count: Total number of detected outliers
            details: List of per-series outlier details
    """

    required_reference_columns = {
        "Generic_Name",
        "measuring_mode",
    }
    required_timeseries_columns = {
        "Generic_Name",
        time_col,
        value_col,
    }

    if not required_reference_columns.issubset(ref_df.columns):
        raise ValueError(
            f"Reference DataFrame must contain columns: "
            f"{required_reference_columns}"
        )

    if not required_timeseries_columns.issubset(timeseries_df.columns):
        raise ValueError(
            f"Time series DataFrame must contain columns: "
            f"{required_timeseries_columns}"
        )

    # Normalize measuring modes
    mode_by_name = dict(zip(
        ref_df["Generic_Name"],
        ref_df["measuring_mode"].astype("string").str.strip().str.lower(),
    ))

    # Identify supported time series
    totalizer_names = {
        name for name, mode in mode_by_name.items()
        if mode == "totalizer"
    }

    direct_names = {
        name for name, mode in mode_by_name.items()
        if mode in {"direct", "directflow"}
    }

    supported_names = totalizer_names | direct_names

    # Keep only supported measurements
    plot_data = timeseries_df.loc[
        timeseries_df["Generic_Name"].isin(supported_names),
        ["Generic_Name", time_col, value_col],
    ].copy()

    plot_data["measuring_mode"] = plot_data["Generic_Name"].map(
        mode_by_name
    )

    # Sort each time series chronologically
    plot_data = plot_data.sort_values(
        ["Generic_Name", time_col],
        kind="stable",
    )

    # Calculate first differences for totalizers
    totalizer_mask = plot_data["measuring_mode"] == "totalizer"

    plot_data.loc[totalizer_mask, value_col] = (
        plot_data.loc[totalizer_mask]
        .groupby("Generic_Name")[value_col]
        .diff()
    )

    # Remove first totalizer readings and other missing values
    plot_data = plot_data.dropna(
        subset=[value_col]
    ).reset_index(drop=True)

    total_timeseries = plot_data["Generic_Name"].nunique()

    plot_data["is_outlier"] = False

    total_values = len(plot_data)
    outlier_count = 0

    details = []
    summaries = []

    # Calculate IQR limits for each time series
    for name, group in plot_data.groupby("Generic_Name"):

        values = group[value_col]

        # Calculate quartiles and IQR
        q1 = values.quantile(0.25)
        q2 = values.quantile(0.50)
        q3 = values.quantile(0.75)

        iqr = q3 - q1

        lower_limit = q1 - iqr_factor * iqr
        upper_limit = q3 + iqr_factor * iqr

        # Identify outliers
        outliers_mask = (
            (values < lower_limit)
            | (values > upper_limit)
        )

        series_outliers = int(outliers_mask.sum())
        outlier_count += series_outliers

        # Store outlier flags in the plot data
        plot_data.loc[
            group.index,
            "is_outlier",
        ] = outliers_mask.to_numpy()

        measuring_mode = group["measuring_mode"].iloc[0]

        value_label = (
            f"First difference of {value_col}"
            if measuring_mode == "totalizer"
            else value_col
        )

        # Store statistics for plotting
        summaries.append({
            "Generic_Name": name,
            "measuring_mode": measuring_mode,
            "value_label": value_label,
            "n_values": len(values),
            "q1": q1,
            "median": q2,
            "q3": q3,
            "iqr": iqr,
            "lower_limit": lower_limit,
            "upper_limit": upper_limit,
            "outlier_count": series_outliers,
        })

        # Create KPI details
        if series_outliers:

            details.append((
                series_outliers,
                f"{name}: {series_outliers} outliers"
            ))

    details.sort(key=lambda item: item[0], reverse=True)
    details = [detail for _, detail in details]

    series_summary = pd.DataFrame(summaries)

    return {
        "plot_data": plot_data,
        "series_summary": series_summary,
        "total_values": total_values,
        "total_timeseries": total_timeseries,
        "outlier_count": outlier_count,
        "details": details,
        "iqr_factor": iqr_factor,
        "value_col": value_col,
        "time_col": time_col,
    }


def iqr_outliers(iqr_analysis):
    """
    Create the standard KPI evaluation result from IQR analysis.
    """

    total_timeseries = iqr_analysis["total_timeseries"]
    total_values = iqr_analysis["total_values"]
    outlier_count = iqr_analysis["outlier_count"]
    iqr_factor = iqr_analysis["iqr_factor"]

    details = iqr_analysis["details"]

    # Calculate score
    score = (
        100 * (total_values - outlier_count) / total_values
        if total_values
        else None
    )

    if total_values == 0:
        status = ""
        message = "No data points available to assess."
    elif outlier_count == 0:
        status = "PASS"
        message = "No statistical outliers detected."
    else:
        status = "INFO"
        message = (
            f"Assessed {total_timeseries:,} time series "
            f"with IQR factor {iqr_factor}."
        )

    return {
        "check_name": "exploratory_iqr_outliers",
        "scope": "exploratory",
        "status": status,
        "items_checked": total_values,
        "issues_found": outlier_count,
        "score_percent": (
            round(score, 2)
            if score is not None
            else None
        ),
        "message": message,
        "details_heading": f"{len(details):,} time series containing outliers",
        "details": details,
    }


def iqr_outlier_plots(
    iqr_analysis,
    n_cols=2,
    n_rows=4,
    timezone="Europe/Berlin",
):
    """
    Plot IQR outliers for each time series.

    X-axis: Date (dd/mm)
    Y-axis: (First difference of) measurement values
    IQR limits are shown as horizontal lines.

    Returns:
        figures: List of Matplotlib figures
        axes_list: List of subplot axes for each figure
    """

    plot_data = iqr_analysis["plot_data"]
    series_summary = iqr_analysis["series_summary"]

    value_col = iqr_analysis["value_col"]
    time_col = iqr_analysis["time_col"]

    # Convert timestamps to local time
    plot_data = plot_data.copy()

    plot_data[time_col] = (
        pd.to_datetime(plot_data[time_col], utc=True)
        .dt.tz_convert(timezone)
    )

    local_timezone = plot_data[time_col].dt.tz

    # Determine number of plots per figure
    plots_per_figure = n_cols * n_rows

    figures = []
    axes_list = []

    # Retrieve series for which outliers were detected
    items = series_summary.loc[series_summary["outlier_count"] > 0].to_dict("records")
    n = len(items)

    # Split time series into batches
    for batch_start in range(0, n, plots_per_figure):

        batch = items[
            batch_start:batch_start + plots_per_figure
        ]

        batch_size = len(batch)

        # Create figure and grid
        fig = plt.figure(figsize=(16, 24))

        gs = fig.add_gridspec(
            n_rows,
            n_cols,
            hspace=0.40,
            wspace=0.20,
            left=0.08,
            right=0.98,
            top=0.94,
        )

        # Shared legend
        legend_elements = [
            Line2D(
                [0], [0],
                marker="o",
                color="#03256C",
                linestyle="None",
                markersize=6,
                label="Data points",
            ),
            Line2D(
                [0], [0],
                marker="x",
                color="#901C14",
                linestyle="None",
                markersize=7,
                label="Outliers",
            ),
            Line2D(
                [0], [0],
                color="#B8860B",
                linestyle="--",
                linewidth=1.2,
                label="IQR limits",
            ),
        ]

        fig.legend(
            handles=legend_elements,
            loc="upper left",
            bbox_to_anchor=(0.04, 1.0),
            ncol=3,
            fontsize=18,
            frameon=False,
            columnspacing=1.5,
            handletextpad=0.5,
        )

        axes = []

        # Plot individual time series
        for idx, summary in enumerate(batch):

            generic_name = summary["Generic_Name"]

            row = idx // n_cols
            col = idx % n_cols

            ax = fig.add_subplot(gs[row, col])
            axes.append(ax)

            # Select and sort time series data
            series_df = plot_data.loc[
                plot_data["Generic_Name"] == generic_name
            ].copy()

            series_df = series_df.sort_values(time_col)

            normal_points = series_df.loc[
                ~series_df["is_outlier"]
            ]

            outlier_points = series_df.loc[
                series_df["is_outlier"]
            ]

            # Plot regular measurements
            ax.scatter(
                normal_points[time_col],
                normal_points[value_col],
                s=12,
                color="#03256C",
                alpha=0.6,
            )

            # Highlight outliers
            ax.scatter(
                outlier_points[time_col],
                outlier_points[value_col],
                s=30,
                color="#901C14",
                marker="x",
                zorder=3,
            )

            # Plot IQR limits
            lower_limit = summary["lower_limit"]
            upper_limit = summary["upper_limit"]

            ax.axhline(
                lower_limit,
                linestyle="--",
                color="#B8860B",
                linewidth=1.2,
            )

            ax.axhline(
                upper_limit,
                linestyle="--",
                color="#B8860B",
                linewidth=1.2,
            )

            # Shade the range between IQR limits
            ax.axhspan(
                lower_limit,
                upper_limit,
                color="#B8860B",
                alpha=0.10,
            )

            # Formatting
            ax.set_title(
                "\n".join(
                    textwrap.wrap(generic_name, width=50)
                ),
                fontsize=16,
                loc="left",
            )

            ax.set_ylabel(summary["value_label"], fontsize=12)
            ax.tick_params(axis="both", labelsize=10)

            ax.grid(True, linestyle=":", alpha=0.4,)

            # Date axis formatting
            ax.xaxis.set_major_locator(
                mdates.DayLocator(tz=local_timezone)
            )

            ax.xaxis.set_major_formatter(
                mdates.DateFormatter(
                    "%d/%m",
                    tz=local_timezone,
                )
            )

        # Hide unused subplot positions
        for idx in range(batch_size, plots_per_figure):

            row = idx // n_cols
            col = idx % n_cols

            ax = fig.add_subplot(gs[row, col])
            ax.axis("off")

        figures.append(fig)
        axes_list.append(axes)

    return figures, axes_list


def temporal_resolution_heatmaps(
    assess_df,
    support_interval="15min",
    timezone="Europe/Berlin",
    n_cols=2,
    n_rows=4,
):
    """
    Plot the number of data points per support interval per time series.
    X-axis: Date (dd/mm)
    Y-axis: Time of day (support interval)
    Color scale: Number of data points in the interval

    Returns:
        counts_dict: Dictionary containing the interval counts
        figures: List of Matplotlib figures
        axes_list: List of subplot axes for each figure
    """

    required_columns = {"Generic_Name", "_time"}

    if not required_columns.issubset(assess_df.columns):
        raise ValueError(
            f"DataFrame must contain columns: {required_columns}"
        )

    generic_names = (
        assess_df["Generic_Name"]
        .dropna()
        .unique()
    )

    if len(generic_names) == 0:
        raise ValueError("No time series found in DataFrame.")

    # Create support interval grid
    interval_length = pd.Timedelta(support_interval)

    intervals_per_day = int(
        pd.Timedelta(days=1) / interval_length
    )

    times = pd.date_range(
        start="2020-01-01",
        periods=intervals_per_day,
        freq=support_interval,
    ).strftime("%H:%M")

    # Prepare count tables and determine shared color scale
    counts_dict = {}
    vmax = 15

    for generic_name in generic_names:

        # Select the requested time series
        series_df = assess_df.loc[
            assess_df["Generic_Name"] == generic_name,
            ["Generic_Name", "_time"],
        ].copy()

        # Convert timestamps to local time
        timestamps = pd.to_datetime(
            series_df["_time"],
            utc=True,
        ).dt.tz_convert(timezone).dt.tz_localize(None)

        # Assign each data point to its support interval
        series_df["interval_start"] = timestamps.dt.floor(
            support_interval
        )

        # Extract date and time of day
        series_df["date"] = (
            series_df["interval_start"].dt.normalize()
        )
        series_df["time"] = (
            series_df["interval_start"].dt.strftime("%H:%M")
        )

        # Count data points per date and support interval
        interval_counts = (
            series_df.groupby(["date", "time"])
            .size()
            .rename("count")
            .reset_index()
        )

        # Create date grid
        dates = pd.date_range(
            start=series_df["date"].min(),
            end=series_df["date"].max(),
            freq="D",
        )

        # Create pivot table and fill missing intervals with zero
        counts_df = (
            interval_counts.pivot(
                index="time",
                columns="date",
                values="count",
            )
            .reindex(index=times, columns=dates)
            .fillna(0)
            .astype(int)
        )

        counts_dict[generic_name] = counts_df

        # Update shared color scale maximum
        vmax = max(vmax, int(counts_df.to_numpy().max()))

    # Determine number of plots per figure
    plots_per_figure = n_cols * n_rows
    n = len(counts_dict)

    # Shared color scale
    cmap = plt.get_cmap("Blues")
    norm = plt.Normalize(vmin=0, vmax=vmax)

    # Store generated figures and axes
    figures = []
    axes_list = []

    # Split time series into batches
    items = list(counts_dict.items())

    for batch_start in range(0, n, plots_per_figure):

        batch = items[
            batch_start:batch_start + plots_per_figure
        ]

        batch_size = len(batch)

        # Create figure and grid
        fig = plt.figure(figsize=(16, 24))

        gs = fig.add_gridspec(
            n_rows + 1,
            n_cols,
            height_ratios=[0.1] + [1] * n_rows,
            hspace=0.4,
            wspace=0.2,
            left=0.08,
            right=0.98,
            top=0.97,
        )

        fig.suptitle(
            f"Number of data points per {support_interval} interval",
            fontsize=18,
            ha="left",
            x=0.08,
        )

        # Shared colorbar
        colorbar_ax = fig.add_subplot(gs[0, :])

        colorbar = fig.colorbar(
            plt.cm.ScalarMappable(norm=norm, cmap=cmap),
            cax=colorbar_ax,
            orientation="horizontal",
        )

        colorbar.ax.tick_params(labelsize=12)

        # Plot individual heatmaps
        axes = []

        for idx, (generic_name, counts_df) in enumerate(batch):

            row = idx // n_cols + 1
            col = idx % n_cols

            ax = fig.add_subplot(gs[row, col])
            axes.append(ax)

            ax.imshow(
                counts_df.to_numpy(),
                aspect="auto",
                origin="upper",
                interpolation="nearest",
                cmap=cmap,
                norm=norm,
            )

            # Configure x-axis with dates
            dates = counts_df.columns

            ax.set_xticks(range(len(dates)))
            ax.set_xticklabels(
                [date.strftime("%d/%m") for date in dates],
                ha="center",
                fontsize=12,
            )

            # Configure y-axis with support intervals
            hour_positions = list(
                range(
                    0,
                    intervals_per_day,
                    max(
                        1,
                        int(pd.Timedelta(hours=1) / interval_length),
                    ),
                )
            )

            ax.set_yticks(hour_positions)
            ax.set_yticklabels(
                [times[i] for i in hour_positions],
                fontsize=12,
            )

            ax.set_ylabel("Time of day", fontsize=14)
            ax.set_title(
                "\n".join(textwrap.wrap(generic_name, width=50)),
                fontsize=16,
                loc="left"
            )

        # Hide unused subplot positions
        for idx in range(batch_size, n_rows * n_cols):

            row = idx // n_cols + 1
            col = idx % n_cols

            ax = fig.add_subplot(gs[row, col])
            ax.axis("off")

        figures.append(fig)
        axes_list.append(axes)

    return counts_dict, figures, axes_list
