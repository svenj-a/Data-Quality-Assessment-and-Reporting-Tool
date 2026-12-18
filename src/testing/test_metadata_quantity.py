
import pandas as pd

from types import SimpleNamespace

from assessment.metadata_assessment import quantity


def create_scope():
    return SimpleNamespace(stop="stop")


def test_quantity_normal_case(monkeypatch):
    # Replace timestamp formatter with predictable output
    monkeypatch.setattr(
        "assessment.metadata_assessment.format_local_timestamp",
        lambda timestamp: str(timestamp)
    )

    df = pd.DataFrame({
        "_start": [1, 1, 1],
        "_stop": [2, 2, 2],
        "measuring_mode": ["A", "A", "B"],
        "sensor": ["S1", "S2", "S3"],
    })

    result = quantity(df, create_scope())

    assert result["items_checked"] == 3
    assert result["status"] == "INFO"
    assert result["check_name"] == "metadata_quantity"
    assert "> A: 2" in result["message"]
    assert "> B: 1" in result["message"]
    assert "Recorded tags: 2" in result["message"]
    assert "> measuring_mode, sensor" in result["message"]
    assert "Assessment time: stop" in result["message"]


def test_quantity_empty_dataframe(monkeypatch):
    monkeypatch.setattr(
        "assessment.metadata_assessment.format_local_timestamp",
        lambda timestamp: str(timestamp)
    )

    df = pd.DataFrame(columns=[
        "_start", "_stop", "measuring_mode", "sensor"
    ])

    result = quantity(df, create_scope())

    assert result["items_checked"] == 0
    assert "Recorded time series: 0" in result["message"]


def test_quantity_excludes_start_stop_columns(monkeypatch):
    monkeypatch.setattr(
        "assessment.metadata_assessment.format_local_timestamp",
        lambda timestamp: str(timestamp)
    )

    df = pd.DataFrame({
        "_start": [1],
        "_stop": [2],
        "measuring_mode": ["A"],
        "sensor": ["S1"],
    })

    result = quantity(df, create_scope())

    assert "Recorded tags: 2" in result["message"]
    assert "_start" not in result["message"]
    assert "_stop" not in result["message"]
