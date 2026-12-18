
import pandas as pd

from assessment.metadata_assessment import completeness_tags


def test_completeness_tags_all_required_columns_present():
    ref_df = pd.DataFrame(columns=[
        "measuring_mode",
        "sensor",
        "location",
        "reference_timeframe"
    ])
    metadata_df = pd.DataFrame({
        "measuring_mode": ["directflow", "directflow"],
        "sensor": ["A", "B"],
        "location": ["Room 1", "Room 2"],
        "reference_timeframe": ["15min", "15min"]
    })
    tag_columns = ["sensor", "location", "reference_timeframe"]

    result = completeness_tags(ref_df, metadata_df, tag_columns)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 3
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_completeness_tags_missing_required_columns():
    ref_df = pd.DataFrame(columns=[
        "measuring_mode", "sensor", "location"
    ])
    metadata_df = pd.DataFrame({
        "measuring_mode": ["directflow"],
        "sensor": ["A"]
    })
    tag_columns = ["sensor", "location"]

    result = completeness_tags(ref_df, metadata_df, tag_columns)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 1
    assert result["score_percent"] == 50.0
    assert result["details"] == ["location"]


def test_completeness_tags_reference_timeframe_required_for_directflow():
    ref_df = pd.DataFrame(columns=[
        "measuring_mode", "sensor", "reference_timeframe"
    ])
    metadata_df = pd.DataFrame({
        "measuring_mode": ["directflow"],
        "sensor": ["A"]
    })
    tag_columns = ["sensor", "reference_timeframe"]

    result = completeness_tags(ref_df, metadata_df, tag_columns)

    assert result["status"] == "FAIL"
    assert result["items_checked"] == 2
    assert result["issues_found"] == 1
    assert result["details"] == ["reference_timeframe"]


def test_completeness_tags_reference_timeframe_not_required_without_directflow():
    ref_df = pd.DataFrame(columns=[
        "measuring_mode", "sensor", "reference_timeframe"
    ])
    metadata_df = pd.DataFrame({
        "measuring_mode": ["fixed", "fixed"],
        "sensor": ["A", "B"]
    })
    tag_columns = ["sensor", "reference_timeframe"]

    result = completeness_tags(ref_df, metadata_df, tag_columns)

    assert result["status"] == "PASS"
    assert result["items_checked"] == 1
    assert result["issues_found"] == 0
    assert result["score_percent"] == 100.0
    assert result["details"] == []


def test_completeness_tags_no_required_columns():
    ref_df = pd.DataFrame(columns=["measuring_mode", "sensor"])
    metadata_df = pd.DataFrame({
        "measuring_mode": ["fixed"],
        "sensor": ["A"]
    })
    tag_columns = ["location", "reference_timeframe"]

    result = completeness_tags(ref_df, metadata_df, tag_columns)

    assert result["status"] == ""
    assert result["items_checked"] == 0
    assert result["issues_found"] == 0
    assert result["score_percent"] is None
    assert result["details"] == []
    assert result["message"] == (
        "No required tag columns available to assess."
    )
