
import pandas as pd

from assessment.timeseries_assessment import type_validity


def create_ref_df(data):
    return pd.DataFrame(
        data,
        columns=["Generic_Name", "ZielDatentyp"]
    )


def create_types_df(data):
    return pd.DataFrame(
        data,
        columns=["Generic_Name", "_field", "actual_type", "datapoint_count"]
    )


def test_type_validity_all_valid():
    ref_df = create_ref_df([
        ("Temperature", "float"),
        ("Pressure", "int"),
    ])

    types_df = create_types_df([
        ("Temperature", "Temperature_float", "float", 100),
        ("Pressure", "Pressure_int", "int", 100),
    ])

    result = type_validity(ref_df, types_df)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []
    assert result["message"] is None
    assert result["empty_details_message"] == "All time series have valid and consistent data types."


def test_type_validity_invalid_actual_type():
    ref_df = create_ref_df([
        ("Temperature", "float"),
    ])

    types_df = create_types_df([
        ("Temperature", "Temperature_float", "int", 100),
    ])

    result = type_validity(ref_df, types_df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 1
    assert result["score_percent"] == 0.0
    assert len(result["details"]) == 1

    assert "Temperature:" in result["details"][0]
    assert "consistent = true" in result["details"][0]
    assert "valid = false" in result["details"][0]
    assert "(target_type: float; field_type: float; actual_type: int)" in result["details"][0]


def test_type_validity_invalid_field_type():
    ref_df = create_ref_df([
        ("Temperature", "float"),
    ])

    types_df = create_types_df([
        ("Temperature", "Temperature_int", "float", 100),
    ])

    result = type_validity(ref_df, types_df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 1
    assert result["score_percent"] == 0.0

    assert "consistent = true" in result["details"][0]
    assert "valid = false" in result["details"][0]
    assert "(target_type: float; field_type: int; actual_type: float)" in result["details"][0]


def test_type_validity_multiple_type_combinations():
    ref_df = create_ref_df([
        ("Temperature", "float"),
    ])

    types_df = create_types_df([
        ("Temperature", "Temperature_int", "int", 50),
        ("Temperature", "Temperature_float", "float", 50),
    ])

    result = type_validity(ref_df, types_df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 1
    assert result["score_percent"] == 0.0

    details = result["details"][0]

    assert "Temperature:" in details
    assert "consistent = false" in details
    assert "valid = false" in details
    assert "(target_type: float; field_type: int; actual_type: int)" in details
    assert "(target_type: float; field_type: float; actual_type: float)" in details


def test_type_validity_multiple_affected_series():
    ref_df = create_ref_df([
        ("Temperature", "float"),
        ("Pressure", "int"),
        ("Flow", "float"),
    ])

    types_df = create_types_df([
        ("Temperature", "Temperature_float", "float", 100),
        ("Pressure", "Pressure_float", "float", 100),
        ("Flow", "Flow_int", "int", 100),
    ])

    result = type_validity(ref_df, types_df)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 3
    assert result["issues_found"] == 2
    assert result["score_percent"] == 33.33
    assert len(result["details"]) == 2

    assert "Flow:" in result["details"][0]
    assert "Pressure:" in result["details"][1]


def test_type_validity_empty_dataframe():
    ref_df = create_ref_df([])
    types_df = create_types_df([])

    result = type_validity(ref_df, types_df)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["details"] == []
