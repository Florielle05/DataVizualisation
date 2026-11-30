"""Loading the processed tables (built by prepare_data.py)."""

from pathlib import Path

import pandas as pd
import streamlit as st

from utils.referentials import DEPT_TO_REGION, dept_names

PROCESSED = Path(__file__).parent.parent / "data" / "processed"


def _add_geo(df: pd.DataFrame) -> pd.DataFrame:
    names = dept_names()
    df["dept_name"] = df["dept"].map(names).fillna(df["dept"])
    df["region"] = df["dept"].map(DEPT_TO_REGION).fillna("Unknown")
    return df


@st.cache_data(show_spinner="Loading data...")
def load_data() -> dict:
    data = {}
    for name in ["monthly", "params", "udi", "communes"]:
        df = pd.read_parquet(PROCESSED / f"{name}.parquet")
        df["dept"] = df["dept"].astype(str)
        data[name] = _add_geo(df)
    data["quality"] = pd.read_csv(PROCESSED / "data_quality.csv")

    # Last month available in the most recent year. Everything "year to date"
    # (_ytd columns) was cut at this month in prepare_data.py.
    latest = data["monthly"]["year"].max()
    data["latest_year"] = int(latest)
    data["ytd_month"] = int(data["monthly"].loc[data["monthly"]["year"] == latest, "month"].max())
    return data
