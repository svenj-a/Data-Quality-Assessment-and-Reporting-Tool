
import pandas as pd

from assessment.metadata_assessment import completeness_ts


def test_completeness_ts_all_names_present():
    ref_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", "Sensor_B", "Sensor_C"]
    })
    metadata_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", "Sensor_B", "Sensor_C"]
    })

    result = completeness_ts(ref_df, metadata_df)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 3
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_completeness_ts_missing_names():
    ref_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", "Sensor_B", "Sensor_C", "Sensor_D"]
    })
    metadata_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", "Sensor_C"]
    })

    result = completeness_ts(ref_df, metadata_df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 4
    assert result["issues_found"] == 2
    assert result["score_percent"] == 50.0
    assert result["details"] == ["Sensor_B", "Sensor_D"]


def test_completeness_ts_missing_values_are_ignored():
    ref_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", None, "Sensor_B"]
    })
    metadata_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", None, "Sensor_B"]
    })

    result = completeness_ts(ref_df, metadata_df)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0


def test_completeness_ts_no_reference_names():
    ref_df = pd.DataFrame({
        "Generic_Name": [None, None]
    })
    metadata_df = pd.DataFrame({
        "Generic_Name": ["Sensor_A", "Sensor_B"]
    })

    result = completeness_ts(ref_df, metadata_df)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["details"] == []
    assert result["message"] == "No time series specified for assessment."
