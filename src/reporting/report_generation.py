import json
import sqlite3
import matplotlib.pyplot as plt

from xml.sax.saxutils import escape
from io import BytesIO
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
    PageBreak,
    Image,
)

from storage.result_storage import DB_PATH
from reporting.report_radar_chart import create_radar_chart, RADAR_DIMENSIONS
from reporting.datetime_format_utils import format_local_timestamp, get_score_color


SECTION_ORDER = {
    "metadata_quantity": 0,
    "metadata_uniqueness": 1,
    "metadata_completeness_tags": 2,
    "metadata_completeness_ts": 3,
    "metadata_historical_coverage": 4,
    "timeseries_quantity": 5,
    "timeseries_uniqueness": 6,
    "timeseries_completeness": 7,
    "timeseries_coverage": 8,
    "timeseries_validity": 9,
    "timeseries_monotonicity": 10
}

CHECK_TITLES = {
    "metadata_quantity": "Quantity (informative)",
    "metadata_uniqueness": "Time Series Uniqueness",
    "metadata_completeness_tags": "Tag Completeness",
    "metadata_completeness_ts": "Time Series Completeness",
    "metadata_historical_coverage": "Historical Coverage (informative)",
    "timeseries_quantity": "Quantity (informative)",
    "timeseries_uniqueness": "Data Point Uniqueness",
    "timeseries_completeness": "Data Point Completeness",
    "timeseries_coverage": "Assessment Period Coverage",
    "timeseries_validity": "Data Type Validity",
    "timeseries_monotonicity": "Monotonicity",
    "exploratory_iqr_outliers": "Outliers",
}


class NumberedCanvas(canvas.Canvas):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._saved_page_states = []

    def showPage(self):
        self._saved_page_states.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        total_pages = len(self._saved_page_states)

        for state in self._saved_page_states:
            self.__dict__.update(state)
            self.draw_page_number(total_pages)
            super().showPage()

        super().save()

    def draw_page_number(self, total_pages):
        self.setFont("Helvetica", 9)
        self.drawRightString(
            19 * cm,
            1 * cm,
            f"{self._pageNumber}/{total_pages}",
        )


def generate_report(run_id, output_path, iqr_figures=None, heatmap_figures=None):
    # Load the evaluation run and its results from SQLite
    with sqlite3.connect(DB_PATH) as conn:
        run = conn.execute(
            """
            SELECT started_at, source_name, reference_name
            FROM evaluation_run
            WHERE run_id = ?
            """,
            (run_id,),
        ).fetchone()

        if run is None:
            raise ValueError(f"Evaluation run {run_id} not found")

        results = conn.execute(
            """
            SELECT check_name, scope, status,
                items_checked, issues_found, message,
                score_percent, empty_details_message, details_heading, details_json
            FROM check_result
            WHERE run_id = ?
            ORDER BY scope, check_name
            """,
            (run_id,),
        ).fetchall()

        # Keep the intended order within the report
        results.sort(
            key=lambda result: SECTION_ORDER.get(result[0], 999)
        )

    # Set up report styles
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="AssessmentTitle",
        parent=styles["Heading1"],
        fontSize=18,
        leading=22,
        spaceBefore=8,
        spaceAfter=8,
        textColor=colors.HexColor("#24364B"),
    ))

    styles.add(ParagraphStyle(
        name="SectionTitle",
        parent=styles["Heading2"],
        fontSize=15,
        leading=19,
        spaceBefore=8,
        spaceAfter=8,
        textColor=colors.HexColor("#24364B"),
    ))

    styles.add(ParagraphStyle(
        name="RadarHeading",
        parent=styles["Heading2"],
        alignment=1,  # Centered
        spaceAfter=16,
    ))

    styles.add(ParagraphStyle(
        name="Score",
        parent=styles["Heading1"],
        fontSize=23,
        leading=27,
        spaceAfter=4,
    ))

    styles.add(ParagraphStyle(
        name="Detail",
        parent=styles["BodyText"],
        leftIndent=12,
        firstLineIndent=-8,
        spaceAfter=3,
        wordWrap="CJK",
    ))

    # Configure PDF layout
    document = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=1.8 * cm,
        leftMargin=1.8 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
    )

    formatted_report_date = format_local_timestamp(run[0])

    # Add report header
    story = [
        Paragraph(
            "Data Quality Assessment Report",
            styles["Title"],
        ),
        Spacer(1, 12),
        Paragraph(
            f"Evaluation run: {run_id}",
            styles["Normal"],
        ),
        Paragraph(
            f"Report creation date: {escape(formatted_report_date)}",
            styles["Normal"],
        ),
        Paragraph(
            f"Evaluated Dataset: "
            f"{escape(str(run[1] or 'Not specified'))}",
            styles["Normal"],
        ),
        Paragraph(
            f"Referenced DPM: "
            f"{escape(str(run[2] or 'Not specified'))}",
            styles["Normal"],
        ),
    ]

    story.extend([
        Spacer(1, 80),
    ])

    # Add data quality profile radar chart on title page
    radar_scores = {
        check_name: score
        for (
            check_name,
            scope,
            status,
            checked,
            issues,
            message,
            score,
            empty_details_message,
            details_heading,
            details_json,
        ) in results
        if check_name in RADAR_DIMENSIONS and score is not None
    }

    # Use the same heading style as the assessment headings
    story.append(
        Paragraph(
            "Data Quality Profile",
            styles["RadarHeading"],
        )
    )

    story.append(Spacer(1, 16))

    # Create radar chart
    radar_fig = create_radar_chart(radar_scores)

    # Convert Matplotlib figure into an in-memory PNG
    radar_buffer = BytesIO()

    radar_fig.savefig(
        radar_buffer,
        format="png",
        dpi=200,
        bbox_inches="tight",
    )

    radar_buffer.seek(0)

    # Insert radar chart into the report
    radar_image = Image(radar_buffer)

    # Set the chart width while preserving its aspect ratio
    radar_image.drawWidth = 15 * cm
    radar_image.drawHeight = (
        radar_image.imageHeight
        * radar_image.drawWidth
        / radar_image.imageWidth
    )

    story.append(radar_image)

    # Release Matplotlib figure memory
    plt.close(radar_fig)

    # Start assessment results on a new page
    story.append(PageBreak())

    # Add results under their respective assessment headings
    current_scope = None

    for result in results:
        (
            check_name,
            scope,
            status,
            checked,
            issues,
            message,
            score,
            empty_details_message,
            details_heading,
            details_json,
        ) = result

        # Add a single heading whenever the assessment scope changes
        if scope != current_scope:
            if scope == "metadata":
                heading = "Metadata Assessment"
            elif scope == "timeseries":
                heading = "Time Series Assessment"
            elif scope == "exploratory":
                heading = "Exploratory Assessment"
            else:
                heading = scope.replace("_", " ").title()

            if current_scope is not None and scope != current_scope:
                story.append(PageBreak())

            story.append(
                Paragraph(heading, styles["Heading1"])
            )
            story.append(Spacer(1, 1))
            current_scope = scope

        title = CHECK_TITLES.get(
            check_name,
            check_name.replace("_", " ").title(),
        )

        details = json.loads(details_json or "[]")

        if score is None:
            score_text = "N/A"
        else:
            score_text = f"{score:.2f}%"

        score_color = (
            colors.HexColor("#03256C")
            if status == "INFO"
            else get_score_color(score)
        )

        status_color = (
            colors.HexColor("#03256C")
            if status == "INFO"
            else get_score_color(score)
        )

        section = [
            Paragraph(
                escape(title),
                styles["SectionTitle"],
            ),
        ]

        # Quantity checks are informative and have no score summary
        if check_name in (
            "metadata_quantity",
            "timeseries_quantity",
        ):
            section.append(
                Paragraph(
                    escape(message or "").replace("\n", "<br/>"),
                    styles["BodyText"],
                )
            )
            section.append(Spacer(1, 10))
            story.extend(section)
            continue

        # Create Summary box with score, issues, items checked, and status
        if check_name == "metadata_historical_coverage":
            message_parts = {
                key.strip(): value.strip()
                for part in (message or "").replace("\n", " ").split(";")
                if ": " in part
                for key, value in [part.split(": ", 1)]
            }

            average_duration = message_parts.get("Average duration", "N/A")
            shortest_duration = message_parts.get("Shortest duration", "N/A")
            longest_duration = message_parts.get("Longest duration", "N/A")

            summary_data = [
                [
                    Paragraph(
                        f"<b>{escape(average_duration)}</b>"
                        "<br/>Average duration",
                        styles["BodyText"],
                    ),
                    Paragraph(
                        f"<b>{escape(shortest_duration)}</b>"
                        "<br/>Minimum duration",
                        styles["BodyText"],
                    ),
                    Paragraph(
                        f"<b>{escape(longest_duration)}</b>"
                        "<br/>Maximum duration",
                        styles["BodyText"],
                    ),
                    Paragraph(
                        f'<font color="{status_color}">'
                        f"<b>{escape(status)}</b></font>"
                        "<br/>Status",
                        styles["BodyText"],
                    ),
                ]
            ]
        
        elif check_name == "timeseries_completeness":
            summary_data = [
                [
                    Paragraph(
                        f'<font color="{score_color}">'
                        f"<b>{score_text}</b></font>",
                        styles["Score"],
                    ),
                    Paragraph(
                        f"<b>{issues:,}</b><br/>Invalid intervals",
                        styles["BodyText"],
                    ),
                    Paragraph(
                        f"<b>{checked:,}</b><br/>Assessed Intervals",
                        styles["BodyText"],
                    ),
                    Paragraph(
                        f'<font color="{status_color}">'
                        f"<b>{escape(status)}</b></font>"
                        "<br/>Status",
                        styles["BodyText"],
                    ),
                ]
            ]

        else:
            summary_data = [
                [
                    Paragraph(
                        f'<font color="{score_color}">'
                        f"<b>{score_text}</b></font>",
                        styles["Score"],
                    ),
                    Paragraph(
                        f"<b>{issues:,}</b><br/>Issues found",
                        styles["BodyText"],
                    ),
                    Paragraph(
                        f"<b>{checked:,}</b><br/>Items checked",
                        styles["BodyText"],
                    ),
                    Paragraph(
                        f'<font color="{status_color}">'
                        f"<b>{escape(status)}</b></font>"
                        "<br/>Status",
                        styles["BodyText"],
                    ),
                ]
            ]

        summary_table = Table(
            summary_data,
            # Configure box with (A4 width minus the 2 cm margins on both sides = 17 cm)
            colWidths=[
                4.25 * cm,
                4.25 * cm,
                4.25 * cm,
                4.25 * cm,
            ],
        )

        summary_table.setStyle(TableStyle([
            (
                "BACKGROUND",
                (0, 0),
                (-1, -1),
                colors.HexColor("#F3F5F7"),
            ),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 8),
            ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ("TOPPADDING", (0, 0), (-1, -1), 10),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 10),
        ]))

        section.extend([
            summary_table,
            Spacer(1, 8),
            Paragraph(
                escape(message or ""),
                styles["BodyText"],
            ),
            Spacer(1, 6),
        ])

        if details:
            section.append(
                Paragraph(
                    escape(details_heading or "Details"),
                    styles["Heading3"],
                )
            )

            for detail in details:
                section.append(
                    Paragraph(
                        "• " + escape(str(detail)),
                        styles["Detail"],
                    )
                )
        else:
            section.append(
                Paragraph(
                    escape(empty_details_message or "No issue details to report."),
                    styles["Italic"],
                )
            )

        section.append(Spacer(1, 12))

        # Keep the check title, summary box, and introductory spacing together on the same page
        story.append(KeepTogether(section[:3]))
        story.extend(section[3:])


    # Add IQR outlier plots
    if iqr_figures:

        image_buffers = []

        # Available space on an A4 page with the configured margins
        available_width = document.width
        available_height = document.height - 0.5 * cm

        for idx, fig in enumerate(iqr_figures, start=1):

            # One IQR figure per PDF page
            story.append(PageBreak())

            story.append(
                Paragraph(
                    f"IQR Outlier Plots ({idx}/{len(iqr_figures)})",
                    styles["Heading1"],
                )
            )

            story.append(Spacer(1, 8))

            # Save Matplotlib figures to in-memory PNGs
            image_buffer = BytesIO()

            fig.savefig(
                image_buffer,
                format="png",
                dpi=150,
                bbox_inches="tight",
            )

            image_buffer.seek(0)
            image_buffers.append(image_buffer)

            # Insert image while preserving its aspect ratio
            report_image = Image(image_buffer)

            scale = min(
                available_width / report_image.imageWidth,
                available_height / report_image.imageHeight,
            )

            report_image.drawWidth = report_image.imageWidth * scale
            report_image.drawHeight = report_image.imageHeight * scale

            story.append(report_image)

            # Release Matplotlib figure memory
            plt.close(fig)

    # Add temporal resolution heatmaps
    if heatmap_figures:

        image_buffers = []

        # Calculate available space on an A4 page with the configured margins
        available_width = document.width
        available_height = document.height - 0.5 * cm

        for idx, fig in enumerate(heatmap_figures, start=1):

            # One heatmap figure per PDF page
            story.append(PageBreak())

            story.append(
                Paragraph(
                    f"Temporal Resolution Heatmaps ({idx}/{len(heatmap_figures)})",
                    styles["Heading1"],
                )
            )

            story.append(Spacer(1, 8))

            # Save the Matplotlib figure to an in-memory PNG
            image_buffer = BytesIO()

            fig.savefig(
                image_buffer,
                format="png",
                dpi=150,
                bbox_inches="tight",
            )

            image_buffer.seek(0)
            image_buffers.append(image_buffer)

            # Insert image while preserving its aspect ratio
            report_image = Image(image_buffer)

            scale = min(
                available_width / report_image.imageWidth,
                available_height / report_image.imageHeight,
            )

            report_image.drawWidth = report_image.imageWidth * scale
            report_image.drawHeight = report_image.imageHeight * scale

            story.append(report_image)

            # Release Matplotlib figure memory
            plt.close(fig)

    # Build and save the PDF report
    document.build(story, canvasmaker=NumberedCanvas)
