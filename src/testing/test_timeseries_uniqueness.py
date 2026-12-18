
import pandas as pd

from assessment.timeseries_assessment import uniqueness


def test_uniqueness_normal_case():
    df = pd.DataFrame({
        "Generic_Name": ["Temperature", "Temperature", "Pressure"],
        "_time": ["10:00", "10:01", "10:00"],
        "value": [20, 21, 100],
    })

    result = uniqueness(df)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 3
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_uniqueness_one_duplicate():
    df = pd.DataFrame({
        "Generic_Name": ["Temperature", "Temperature", "Temperature"],
        "_time": ["10:00", "10:01", "10:01"],
        "value": [20, 21, 22],
    })

    result = uniqueness(df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 3
    assert result["issues_found"] == 1
    assert result["score_percent"] == 66.67
    assert result["details"] == ["Temperature at 10:01"]


def test_uniqueness_multiple_duplicates():
    df = pd.DataFrame({
        "Generic_Name": [
            "Temperature", "Temperature", "Temperature",
            "Pressure", "Pressure",
        ],
        "_time": ["10:00", "10:00", "10:00", "10:01", "10:01"],
        "value": [20, 21, 22, 100, 101],
    })

    result = uniqueness(df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 5
    assert result["issues_found"] == 3
    assert result["score_percent"] == 40.0
    assert result["details"] == [
        "Pressure at 10:01",
        "Temperature at 10:00",
    ]


def test_uniqueness_same_timestamp_different_series():
    df = pd.DataFrame({
        "Generic_Name": ["Temperature", "Pressure"],
        "_time": ["10:00", "10:00"],
        "value": [20, 100],
    })

    result = uniqueness(df)

    assert result["status"] == "PASS"
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_uniqueness_empty_dataframe():
    df = pd.DataFrame(columns=["Generic_Name", "_time", "value"])

    result = uniqueness(df)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["message"] == "No data points available to assess."
    assert result["details"] == []
