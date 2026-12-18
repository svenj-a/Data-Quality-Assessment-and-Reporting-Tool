import pandas as pd

from datetime import datetime, timezone
from zoneinfo import ZoneInfo


# Helper functions for datetime formatting

REPORT_TIMEZONE = ZoneInfo("Europe/Berlin")

def to_utc(timestamp):
    """Ensure a timestamp is timezone-aware and in UTC."""
    if isinstance(timestamp, str):
        timestamp = datetime.fromisoformat(
            timestamp.replace("Z", "+00:00")
        )

    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)

    return timestamp.astimezone(timezone.utc)


def format_local_timestamp(timestamp):
    """Convert timestamps in the specified timezone (REPORT_TIMEZONE)."""
    if timestamp is None:
        raise ValueError("Assessment timestamp is missing.")

    timestamp = pd.Timestamp(timestamp)
    return timestamp.tz_convert("Europe/Berlin").strftime("%d.%m.%Y %H:%M:%S")


def format_assessed_time_span(message):
    """Format assessment period in local time."""
    formatted_lines = []

    for line in (message or "").splitlines():

        if line.startswith("Assessed time span: "):
            span = line.removeprefix("Assessed time span: ")
            start, stop = span.split(" – ", 1)

            start = format_local_timestamp(start)
            stop = format_local_timestamp(stop)

            line = f"Assessed time span: {start} – {stop}"

        formatted_lines.append(line)

    return "\n".join(formatted_lines)


def format_duration(duration):
    """Format durations as dd, hh, mm, ss."""
    total_seconds = int(duration.total_seconds())
    days, remainder = divmod(total_seconds, 24 * 60 * 60)
    hours, remainder = divmod(remainder, 60 * 60)
    minutes, seconds = divmod(remainder, 60)
    return f"{days}d, {hours}h, {minutes}min, {seconds}s"


def format_interval(duration):
    """Format intervals as hh:mm:ss."""
    total_seconds = int(duration.total_seconds())
    hours, remainder = divmod(total_seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    return f"{hours:02}:{minutes:02}:{seconds:02}"



# Helper functions for coloring depending on score

def get_score_color(score):
    """Determine the quality and score color for each dimension."""
    if score is None:
        return "#808080"
    elif score == 100:
        return "#0E7C7B"
    elif score >= 90:
        return "#B8860B"
    elif score >= 80:
        return "#D97732"
    else:
        return "#901C14"