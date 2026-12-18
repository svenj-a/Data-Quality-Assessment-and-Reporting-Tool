
import pandas as pd

from assessment.metadata_assessment import historical_coverage


def test_hist_cov_normal_case(monkeypatch):
    monkeypatch.setattr(
        "assessment.metadata_assessment.format_duration",
        lambda duration: str(duration)
    )

    df = pd.DataFrame({
        "first": [
            "2024-01-01",
            "2025-01-01",
            "2025-10-01",
        ],
        "last": [
            "2026-01-01",
            "2026-01-01",
            "2026-01-01",
        ],
    }, index=["Long", "Medium", "Short"])

    result = historical_coverage(df, threshold_days=365)

    assert result["status"] == "INFO"
    assert result["items_checked"] == 3
    assert result["issues_found"] is None
    assert result["score_percent"] is None

    assert "Assessed time series: 3" in result["message"]
    assert "Average duration:" in result["message"]
    assert "Shortest duration:" in result["message"]
    assert "Longest duration:" in result["message"]

    assert result["details"] == ["Short:\n92 days 00:00:00"]


def test_hist_cov_short_series_sorted_by_duration(monkeypatch):
    monkeypatch.setattr(
        "assessment.metadata_assessment.format_duration",
        lambda duration: str(duration)
    )

    df = pd.DataFrame({
        "first": [
            "2025-10-01",
            "2025-07-01",
            "2025-04-01",
        ],
        "last": [
            "2026-01-01",
            "2026-01-01",
            "2026-01-01",
        ],
    }, index=["Short", "Medium", "Long"])

    result = historical_coverage(df, threshold_days=365)

    assert result["items_checked"] == 3
    assert result["details"] == [
        "Short:\n92 days 00:00:00",
        "Medium:\n184 days 00:00:00",
        "Long:\n275 days 00:00:00",
    ]


def test_hist_cov_single_datapoint(monkeypatch):
    monkeypatch.setattr(
        "assessment.metadata_assessment.format_duration",
        lambda duration: str(duration)
    )
    df = pd.DataFrame({
        "first": ["2026-01-01"],
        "last": ["2026-01-01"],
    }, index=["Single"])

    result = historical_coverage(df, threshold_days=365)

    assert result["items_checked"] == 1
    assert result["details"] == ["Single:\n0 days 00:00:00"]


def test_hist_cov_empty_dataframe(monkeypatch):
    monkeypatch.setattr(
        "assessment.metadata_assessment.format_duration",
        lambda duration: str(duration)
    )
    df = pd.DataFrame(columns=["first", "last"])

    result = historical_coverage(df, threshold_days=365)

    assert result["status"] == "INFO"
    assert result["items_checked"] == 0
    assert result["issues_found"] is None
    assert result["score_percent"] is None
    assert result["details"] == []
    assert "Average duration: N/A" in result["message"]