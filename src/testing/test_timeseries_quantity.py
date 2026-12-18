import pandas as pd

from types import SimpleNamespace

from assessment.timeseries_assessment import quantity


def create_scope():
    return SimpleNamespace(
        start="start",
        stop="stop"
    )


def test_quantity_normal_case(monkeypatch):
    monkeypatch.setattr(
        "assessment.timeseries_assessment.format_local_timestamp",
        lambda timestamp: str(timestamp)
    )

    df = pd.DataFrame({
        "Generic_Name": [
            "Temperature", "Temperature",
            "Pressure", "Pressure", "Flow"
        ],
        "value": [20, 21, 100, 101, 50],
    })

    result = quantity(df, create_scope())

    assert result["items_checked"] == 5
    assert result["status"] == "INFO"
    assert result["check_name"] == "timeseries_quantity"
    assert "Data points: 5" in result["message"]
    assert "Time series represented: 3" in result["message"]
    assert "start – stop" in result["message"]


def test_quantity_empty_dataframe(monkeypatch):
    monkeypatch.setattr(
        "assessment.timeseries_assessment.format_local_timestamp",
        lambda timestamp: str(timestamp)
    )

    df = pd.DataFrame(columns=["Generic_Name", "value"])

    result = quantity(df, create_scope())

    assert result["items_checked"] == 0
    assert result["status"] == "INFO"
    assert "Data points: 0" in result["message"]
    assert "Time series represented: 0" in result["message"]


def test_quantity_ignores_missing_generic_names(monkeypatch):
    monkeypatch.setattr(
        "assessment.timeseries_assessment.format_local_timestamp",
        lambda timestamp: str(timestamp)
    )

    df = pd.DataFrame({
        "Generic_Name": ["Temperature", None, "Pressure", None],
        "value": [20, 21, 100, 101],
    })

    result = quantity(df, create_scope())

    assert result["items_checked"] == 4
    assert "Time series represented: 2" in result["message"]