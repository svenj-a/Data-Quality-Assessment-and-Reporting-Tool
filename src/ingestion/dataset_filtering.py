def remove_template_artifacts(df):
    """"Remove empty row artifacts from Excel template."""
    
    excel_mask = (df["eindeutig_Generic_Name"] == "Generic_Name unvollständig")
    df = df.loc[~excel_mask].copy()

    return df.dropna(axis=1, how="all")


def exclude_inactive_ts(df):
    """Remove time series that are excluded in configuration file."""

    if "false_code" in df.columns:
        return df.loc[df["false_code"].fillna(0) != "x"].copy()

    else:
        return df.copy()


def exclude_preagg_ts(df):
    """Remove preaggregated time series that are not applicable for raw data assessment."""

    if "measuring_mode" in df.columns:
        return df.loc[df["measuring_mode"] != "preagg"].copy()
