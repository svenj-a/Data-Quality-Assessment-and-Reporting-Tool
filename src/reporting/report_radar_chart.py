import numpy as np
import matplotlib.pyplot as plt

from matplotlib.path import Path
from matplotlib.patches import PathPatch

from reporting.datetime_format_utils import get_score_color


# The order determines the order of the axes around the radar chart
RADAR_DIMENSIONS = {
    "metadata_uniqueness": "Time Series\nUniqueness",
    "timeseries_uniqueness": "Data Point\nUniqueness",
    "metadata_completeness_tags": "Tag\nCompleteness",
    "metadata_completeness_ts": "Time Series\nCompleteness",
    "timeseries_completeness": "Data Point\nCompleteness",
    "timeseries_coverage": "Coverage",
    "timeseries_validity": "Data Type\nValidity",
    "timeseries_monotonicity": "Monotonicity",
    "exploratory_iqr_outliers": "Outliers",
}


def create_radar_chart(scores):
    """
    Create radar chart for the calculated percentage scores.

    Parameters:
        scores:
            Mapping of database check_name values to scores (0–100%).
            Missing checks and None scores are excluded.

    Returns:
        matplotlib.figure.Figure
    """

    # Check for unknown assessment dimensions
    unknown_checks = set(scores) - set(RADAR_DIMENSIONS)

    if unknown_checks:
        unknown = ", ".join(sorted(unknown_checks))
        raise ValueError(f"Unknown radar check name(s): {unknown}")

    # Select available scores in the predefined dimension order
    selected = []

    for check_name, label in RADAR_DIMENSIONS.items():
        score = scores.get(check_name)

        if score is None:
            continue

        selected.append((label, float(score)))

    # Create Matplotlib figure
    fig = plt.figure(figsize=(12, 12))

    # A radar must have a leat three dimensions
    if len(selected) < 3:
        ax = fig.add_subplot(111)
        ax.axis("off")

        if selected:
            message = (
                "At least three scored dimensions are needed\n"
                "to display a meaningful radar chart."
            )
        else:
            message = (
                "No scored dimensions are available "
                "for this assessment."
            )

        ax.text(
            0.5,
            0.5,
            message,
            ha="center",
            va="center",
            fontsize=20
        )

        fig.tight_layout()
        return fig

    # Add the score to each dimension label
    labels = [
        f"{label}\n{score:g}%"
        for label, score in selected
    ]

    values = [score for _, score in selected]

    # Calculate the angles for each dimension
    angles = np.linspace(
        0,
        2 * np.pi,
        len(labels),
        endpoint=False,
    ).tolist()

    # Close the polygon
    closed_angles = angles + angles[:1]
    closed_values = values + values[:1]

    # Create radar chart
    ax = fig.add_subplot(111, polar=True)

    ax.set_theta_offset(np.pi / 2)
    ax.set_theta_direction(-1)

    # Remove outer circular border
    ax.spines["polar"].set_visible(False)

    # Add dimension labels
    ax.set_xticks(angles)
    ax.set_xticklabels(
        labels,
        fontsize=16,
    )

    # Increase the distance between axis labels and radar chart
    ax.tick_params(
        axis="x",
        pad=48,
    )

    # Percentage scale
    ax.set_ylim(0, 100)

    ax.set_yticks([20, 40, 60, 80, 100])
    ax.set_yticklabels(
        ["20%", "40%", "60%", "80%", "100%"],
        fontsize=14,
    )

    ax.set_rlabel_position(22.5)
    ax.grid(True, color="#999999", linewidth=0.9, alpha=0.9)

    # Create a clipping path from the radar polygon
    polygon_vertices = np.column_stack((closed_angles, closed_values))

    clip_path = PathPatch(
        Path(polygon_vertices, closed=True),
        transform=ax.transData,
    )

    # Fill each radar sector up to its respective score
    sector_width = 2 * np.pi / len(values)

    for angle, score in zip(angles, values):

        bars = ax.bar(
            angle,
            score,
            width=sector_width,
            bottom=0,
            color=get_score_color(score),
            alpha=0.2,
            edgecolor="none",
            align="center",
            zorder=1,
        )

        # Clip the sector to the radar polygon
        for bar in bars:
            bar.set_clip_path(clip_path)

    # Draw additional gridlines halfway between dimension axes
    for angle in angles:
        boundary_angle = angle + sector_width / 2

        line, = ax.plot(
            [boundary_angle, boundary_angle],
            [0, 100],
            color="#999999",
            alpha=0.5,
            linewidth=0.6,
            zorder=3,
        )

        # Clip the gridline to the radar polygon
        line.set_clip_path(clip_path)

    # Draw the radar polygon in black
    ax.plot(
        closed_angles,
        closed_values,
        color="black",
        linewidth=1.8,
        marker="o",
        markersize=6,
        markerfacecolor="black",
        markeredgecolor="black",
        zorder=4,
    )

    fig.tight_layout()

    return fig