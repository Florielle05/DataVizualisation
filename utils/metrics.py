"""
KPI and scorecard calculations. Kept apart from the Streamlit code so the
definitions are easy to find (and to check) in one place.

A note on "periods": the latest year is incomplete (data stops a few months
before December). To compare it with earlier years fairly, every function takes
a `ytd` flag. When it's True we only count January -> ytd_month for every year
("year to date"), using the *_ytd columns built in prepare_data.py.
"""

import numpy as np
import pandas as pd


def safe_rate(num, den):
    """num / den in %, NaN when there's nothing to divide by."""
    num = np.asarray(num, dtype=float)
    den = np.asarray(den, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = np.where(den > 0, num / den * 100, np.nan)
    return out if out.ndim else float(out)


def col(name: str, ytd: bool) -> str:
    return f"{name}_ytd" if ytd else name


def filter_monthly(monthly: pd.DataFrame, year: int, ytd: bool, ytd_month: int, depts=None):
    df = monthly[monthly["year"] == year]
    if ytd:
        df = df[df["month"] <= ytd_month]
    if depts is not None:
        df = df[df["dept"].isin(depts)]
    return df


def headline_kpis(data: dict, year: int, ytd: bool, depts=None) -> dict:
    """The KPI cards of the overview page, for one year and a set of départements."""
    m = filter_monthly(data["monthly"], year, ytd, data["ytd_month"], depts)
    c = data["communes"][data["communes"]["year"] == year]
    p = data["params"][data["params"]["year"] == year]
    if depts is not None:
        c = c[c["dept"].isin(depts)]
        p = p[p["dept"].isin(depts)]

    affected = (c[col("bact_nc", ytd)] > 0) | (c[col("chim_nc", ytd)] > 0)
    no3 = p[p["code"] == "NO3"]
    pfas = p[p["code"] == "SPFAS"]

    return {
        "samples": int(m["samples"].sum()),
        "bact_compliance": 100 - safe_rate(m["bact_nc"].sum(), m["bact_tested"].sum()),
        "chim_compliance": 100 - safe_rate(m["chim_nc"].sum(), m["chim_tested"].sum()),
        "communes_affected_pct": safe_rate(affected.sum(), len(c)),
        "communes_affected": int(affected.sum()),
        "communes": len(c),
        "exceed_per_10k": safe_rate(p[col("exceedances", ytd)].sum(),
                                    p[col("analyses", ytd)].sum()) * 100,
        "nitrates_exceed_pct": safe_rate(no3[col("exceedances", ytd)].sum(),
                                         no3[col("analyses", ytd)].sum()),
        "pfas_analyses": int(pfas[col("analyses", ytd)].sum()),
        "pfas_exceedances": int(pfas[col("exceedances", ytd)].sum()),
    }


def dept_scorecard(data: dict, year: int, ytd: bool) -> pd.DataFrame:
    """
    One row per département with its rates, the national benchmark, the change
    vs the previous year and an attention status.

    Status rules (deliberately simple so they can be explained to a decision-maker):
      flag 1: microbiological non-compliance rate > 2x the national rate
      flag 2: physico-chemical non-compliance rate > 2x the national rate
      flag 3: more than 5% of nitrate analyses above 50 mg/L
      flag 4: either non-compliance rate worse by more than 1 point vs last year
      -> 2 flags or more = "Priority", 1 flag = "Watch", 0 = "OK"
      A rate above 4x the national rate is serious enough on its own: "Priority".
    The attention score (0-100) is the average percentile rank of the four
    indicators below; it's only used to order départements.
    """

    def per_dept(y):
        m = filter_monthly(data["monthly"], y, ytd, data["ytd_month"])
        g = m.groupby(["dept", "dept_name", "region"], as_index=False)[
            ["samples", "bact_tested", "bact_nc", "chim_tested", "chim_nc"]].sum()
        g["bact_nc_rate"] = safe_rate(g["bact_nc"], g["bact_tested"])
        g["chim_nc_rate"] = safe_rate(g["chim_nc"], g["chim_tested"])

        c = data["communes"][data["communes"]["year"] == y].copy()
        c["affected"] = (c[col("bact_nc", ytd)] > 0) | (c[col("chim_nc", ytd)] > 0)
        ca = c.groupby("dept").agg(communes=("insee", "size"), communes_affected=("affected", "sum"))
        ca["communes_affected_pct"] = safe_rate(ca["communes_affected"], ca["communes"])

        p = data["params"][(data["params"]["year"] == y) & (data["params"]["code"] == "NO3")]
        no3 = p.groupby("dept")[[col("analyses", ytd), col("exceedances", ytd)]].sum()
        no3["nitrates_exceed_pct"] = safe_rate(no3[col("exceedances", ytd)], no3[col("analyses", ytd)])

        g = g.merge(ca[["communes", "communes_affected", "communes_affected_pct"]],
                    left_on="dept", right_index=True, how="left")
        g = g.merge(no3[["nitrates_exceed_pct"]], left_on="dept", right_index=True, how="left")
        return g

    cur = per_dept(year)
    nat_bact = safe_rate(cur["bact_nc"].sum(), cur["bact_tested"].sum())
    nat_chim = safe_rate(cur["chim_nc"].sum(), cur["chim_tested"].sum())

    if year - 1 in data["monthly"]["year"].unique():
        prev = per_dept(year - 1)[["dept", "bact_nc_rate", "chim_nc_rate"]]
        cur = cur.merge(prev, on="dept", how="left", suffixes=("", "_prev"))
        cur["bact_change"] = cur["bact_nc_rate"] - cur["bact_nc_rate_prev"]
        cur["chim_change"] = cur["chim_nc_rate"] - cur["chim_nc_rate_prev"]
    else:
        cur["bact_change"] = np.nan
        cur["chim_change"] = np.nan

    cur["flag_bact"] = cur["bact_nc_rate"] > 2 * nat_bact
    cur["flag_chim"] = cur["chim_nc_rate"] > 2 * nat_chim
    cur["flag_nitrates"] = cur["nitrates_exceed_pct"] > 5
    cur["flag_worse"] = (cur["bact_change"] > 1) | (cur["chim_change"] > 1)
    flags = ["flag_bact", "flag_chim", "flag_nitrates", "flag_worse"]
    cur["flags"] = cur[flags].sum(axis=1)
    severe = (cur["bact_nc_rate"] > 4 * nat_bact) | (cur["chim_nc_rate"] > 4 * nat_chim)
    cur["status"] = np.select([(cur["flags"] >= 2) | severe, cur["flags"] == 1], ["Priority", "Watch"], "OK")

    ranks = cur[["bact_nc_rate", "chim_nc_rate", "communes_affected_pct", "nitrates_exceed_pct"]]
    cur["attention_score"] = (ranks.rank(pct=True).mean(axis=1) * 100).round(0)

    cur["nat_bact_nc_rate"] = nat_bact
    cur["nat_chim_nc_rate"] = nat_chim
    return cur.sort_values("attention_score", ascending=False).reset_index(drop=True)


def monthly_rates(monthly: pd.DataFrame, by=None) -> pd.DataFrame:
    keys = ["year", "month"] + ([by] if by else [])
    g = monthly.groupby(keys, as_index=False)[["samples", "bact_tested", "bact_nc", "chim_tested", "chim_nc"]].sum()
    g["bact_nc_rate"] = safe_rate(g["bact_nc"], g["bact_tested"])
    g["chim_nc_rate"] = safe_rate(g["chim_nc"], g["chim_tested"])
    g["date"] = pd.to_datetime(dict(year=g["year"], month=g["month"], day=1))
    return g


def monthly_anomalies(monthly: pd.DataFrame, min_nc: int = 5, factor: float = 3) -> pd.DataFrame:
    """
    Département-months where the microbiological non-compliance rate is at least
    `factor` times the national rate of the same month, with at least `min_nc`
    non-compliant samples (so that one bad sample in a small département doesn't
    show up as an anomaly).
    """
    dept = monthly_rates(monthly, by="dept")
    nat = monthly_rates(monthly)[["year", "month", "bact_nc_rate"]].rename(
        columns={"bact_nc_rate": "national_rate"})
    dept = dept.merge(nat, on=["year", "month"])
    dept["ratio"] = dept["bact_nc_rate"] / dept["national_rate"]
    out = dept[(dept["ratio"] >= factor) & (dept["bact_nc"] >= min_nc)]
    return out.sort_values("ratio", ascending=False)
