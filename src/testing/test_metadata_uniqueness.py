
import pandas as pd

from assessment.metadata_assessment import uniqueness


def test_uniqueness_all_names_unique():
    metadata_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", "Sensor_B", "Sensor_C"]
    })

    result = uniqueness(metadata_df)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 3
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []
    assert result["message"] is None
    assert result["empty_details_message"] == "All time series are unique."


def test_uniqueness_duplicate_names():
    metadata_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", "Sensor_B", "Sensor_A", "Sensor_C", "Sensor_B"]
    })

    result = uniqueness(metadata_df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 5
    assert result["issues_found"] == 2
    assert result["score_percent"] == 60.0
    assert result["details"] == ["Sensor_A", "Sensor_B"]
    assert result["message"] == (
        "2 duplicate Generic_Names found across 2 distinct names."
    )


def test_uniqueness_missing_names_are_ignored():
    metadata_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", None, "Sensor_B", None]
    })

    result = uniqueness(metadata_df)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_uniqueness_no_names_available():
    metadata_df = pd.DataFrame({
        "Generic_Name": [None, None, None]
    })

    result = uniqueness(metadata_df)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["details"] == []
    assert result["message"] == (
        "No non-empty Generic_Names available to assess."
    )
