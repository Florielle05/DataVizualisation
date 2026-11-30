"""
Tap water quality in France - a BI dashboard for regional health agencies.

Run with:  streamlit run app.py
Data:      built by prepare_data.py from data.gouv.fr (see README)
"""

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from utils.data import load_data
from utils.metrics import (
    dept_scorecard,
    headline_kpis,
    monthly_anomalies,
    monthly_rates,
    safe_rate,
)
from utils.referentials import REGIONS, load_geojson
from utils.style import (BLUE, GREY, MAP_SCALE, PINK, SKY, STATUS_COLORS, YEAR_COLORS,
                         apply_style, hero, note, page_header, sidebar_brand)

st.set_page_config(page_title="Tap Water Quality Monitor", page_icon="💧", layout="wide")
apply_style()  # colours, fonts, animations: see utils/style.py

MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

data = load_data()
YEARS = sorted(data["monthly"]["year"].unique())
LATEST, YTD_MONTH = data["latest_year"], data["ytd_month"]

# ---------------------------------------------------------------- sidebar
sidebar_brand()

PAGES = [
    "1. Problem",
    "2. Data & quality",
    "3. KPI overview",
    "4. Territories",
    "5. What goes wrong",
    "6. Drill-down",
    "7. Insights & recommendations",
]
page = st.sidebar.radio("Story", PAGES, label_visibility="collapsed")

st.sidebar.divider()
st.sidebar.subheader("Filters")
# default to the last complete year
default_year = LATEST - 1 if YTD_MONTH < 12 else LATEST
year = st.sidebar.selectbox("Year", YEARS[::-1], index=YEARS[::-1].index(default_year))

if year == LATEST and YTD_MONTH < 12:
    ytd = True
    st.sidebar.info(f"{LATEST} is only available until {MONTHS[YTD_MONTH - 1]}. "
                    f"Comparisons use January to {MONTHS[YTD_MONTH - 1]} for every year.")
else:
    ytd = st.sidebar.toggle(
        f"Same period as {LATEST} (Jan-{MONTHS[YTD_MONTH - 1]})", value=False,
        help=f"Restrict every year to January-{MONTHS[YTD_MONTH - 1]} so it can be "
             f"compared with {LATEST}, which is still incomplete.")

regions = st.sidebar.multiselect("Regions", list(REGIONS), placeholder="All of France")
SELECTED_DEPTS = None
if regions:
    SELECTED_DEPTS = [d for r in regions for d in REGIONS[r]]

period_label = f"{year} (Jan-{MONTHS[YTD_MONTH - 1]})" if ytd else str(year)
st.sidebar.divider()
st.sidebar.caption(
    "Source: Ministère de la Santé, *Résultats du contrôle sanitaire de l'eau "
    "distribuée commune par commune*, data.gouv.fr, Licence Ouverte 2.0.")
st.sidebar.markdown('<div class="signature">Made by Florielle · BDML individual project</div>',
                    unsafe_allow_html=True)


# ---------------------------------------------------------------- helpers
def fmt_pct(x, digits=1):
    return "n/a" if x is None or pd.isna(x) else f"{x:.{digits}f}%"


def delta_pts(cur, prev, digits=1, suffix=""):
    if prev is None or pd.isna(prev) or pd.isna(cur):
        return None
    return f"{cur - prev:+.{digits}f} pts{suffix}"


def scorecard(y=None):
    sc = dept_scorecard(data, y or year, ytd)
    if SELECTED_DEPTS:
        sc = sc[sc["dept"].isin(SELECTED_DEPTS)]
    return sc


def scope_label():
    return ", ".join(regions) if regions else "France"


# ================================================================ 1. PROBLEM
if page == PAGES[0]:
    page_header(1, "The problem", "Is tap water safe everywhere in France?", highlight="everywhere")
    hero(
        "Good on average. Not everywhere.",
        "Tap water is the most monitored food product in France. Most results are good news, "
        "but some areas keep getting water with bacteria, pesticide residues or too much nitrate. "
        "This dashboard turns the official control results into a decision tool.",
        ["~300,000 samples a year", "10+ million lab analyses", "35,000 communes", "4 years: 2023 → 2026"],
    )

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Who is it for?")
        st.markdown(
            """
A **regional health agency (ARS) manager**, or the health-environment team of a
prefecture. They need to decide:

- where to send inspectors and increase sampling,
- which water networks need treatment upgrades first,
- which mayors and operators to call about recurring problems,
- what to tell the public (for example after a PFAS alert).
            """
        )
    with c2:
        st.subheader("Questions this dashboard answers")
        st.markdown(
            """
1. **How compliant is tap water overall, and is it getting better?** (page 3)
2. **Which départements perform worst, and how do they compare with the national
   average and with their region?** (page 4)
3. **What causes non-compliance: bacteria, pesticides, nitrates, PFAS?** (page 5)
4. **When do problems happen, and where are the anomalies?** (pages 3 and 6)
5. **Which areas need attention first, and what should be done?** (pages 4 and 7)
            """
        )

    st.subheader("How to read it")
    st.markdown(
        """
The pages follow the story from left to right in the sidebar:
**problem → data → KPIs → analysis → insights → recommendations**.
The filters (year, regions) apply to every page. Two kinds of compliance are
tracked separately because they have different causes and different fixes:

- **Microbiological** (E. coli, enterococci): short-term health risk, usually a
  disinfection or network maintenance problem, often in small rural networks.
- **Physico-chemical** (pesticides, nitrates, metals, PFAS...): mostly a
  long-term exposure issue, linked to the quality of the water resource
  (farming, industry) or to pipe materials.
        """
    )


# ================================================================ 2. DATA
elif page == PAGES[1]:
    page_header(2, "The data", "The data and how it was cleaned", highlight="cleaned")

    st.markdown(
        """
**Dataset:** *Résultats du contrôle sanitaire de l'eau distribuée commune par
commune*, published by the Ministry of Health on
[data.gouv.fr](https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-distribuee-commune-par-commune).
It comes from SISE-Eaux, the national database the ARS use for the official
water controls. One zip per year; this project uses **2023, 2024, 2025 and 2026**
(2026 is updated monthly and currently stops in """ + MONTHS[YTD_MONTH - 1] + """).
        """
    )

    st.subheader("Three linked files per year")
    st.dataframe(
        pd.DataFrame({
            "File": ["DIS_PLV", "DIS_RESULT", "DIS_COM_UDI"],
            "One row =": ["a sample (prélèvement) on a distribution unit",
                          "one parameter measured in one sample",
                          "a link between a commune and a distribution unit (UDI)"],
            "Rows / year": ["~410,000", "~10,000,000", "~50,000"],
            "Used for": ["compliance verdicts (microbio / chemical), dates, département",
                         "which parameter exceeded its legal limit, nitrate & PFAS levels",
                         "going from networks to communes"],
            "Join key": ["referenceprel, cdreseau", "referenceprel", "cdreseau"],
        }),
        hide_index=True, width="stretch",
    )

    st.subheader("Pipeline (prepare_data.py)")
    st.markdown(
        """
The raw files weigh about 1.5 GB per year once unzipped, which is too much for a
web app. `prepare_data.py` reads them with DuckDB and writes five small parquet
tables (about 5 MB in total). The main steps:

1. **Read everything as text** so codes such as `01001` (INSEE) or `02A` keep their
   leading zeros and letters. Département codes are then normalised (`001` → `01`).
2. **Samples:** remove exact duplicates, rows without a valid date, rows without
   any compliance verdict, and rows dated outside the file's year.
3. **Results:** keep only parameters that have a legal limit (*limite de qualité*),
   parse the limit text (`<=0,1 µg/L` → 0.1), drop missing and negative values,
   remove exact duplicates. An **exceedance** is a value strictly above its limit.
4. **Parameter families:** each regulated parameter is put in one family
   (microbiology, pesticides, nitrates/nitrites, PFAS, metals, disinfection
   by-products, solvents/plastics, cyanotoxins, other).
5. **Aggregations:** by département × month, by distribution unit, by commune,
   and by département × parameter.
6. **Year-to-date columns:** the same counts restricted to January → last month
   available in the latest year, for fair year-on-year comparisons.
        """
    )

    st.subheader("Data quality checks")
    q = data["quality"].set_index("year").T
    labels = {
        "plv_rows": "Sample rows (raw)",
        "plv_distinct_samples": "Distinct samples",
        "plv_exact_duplicates": "Exact duplicate sample rows",
        "plv_missing_date": "Samples without a valid date",
        "plv_missing_conformity": "Samples without compliance verdict",
        "plv_upstream_samples_share": "Share of samples taken upstream",
        "plv_rows_kept": "Sample rows kept",
        "first_date": "First sample date",
        "last_date": "Last sample date",
        "results_with_limit": "Results with a legal limit",
        "results_missing_value": "Results with no numeric value (dropped)",
        "results_negative_value": "Negative results (dropped)",
        "results_unparsed_limit": "Limits that couldn't be parsed",
        "results_exact_duplicates": "Duplicate results (dropped)",
        "com_udi_rows": "Commune-network links",
        "com_udi_duplicates": "Repeated commune-network pairs (quartiers)",
        "communes": "Communes covered",
        "communes_without_sample": "Communes with no sample in the year",
        "udi_without_commune": "Networks not linked to any commune",
    }
    q.index = q.index.map(lambda i: labels.get(i, i))
    st.dataframe(q.astype(str), width="stretch")

    st.subheader("Assumptions and limitations")
    st.markdown(
        """
- **One sample, several networks.** About 30% of the sample rows are repeated
  because the same sample is attached to several distribution units. National
  and département counts use *distinct* samples; network and commune figures
  use sample-network pairs.
- **Upstream samples.** 30 to 46% of samples are taken upstream (treatment plant
  or catchment) and reported on the network. The ministry treats them as
  representative of the tap, so I kept them.
- **Communes vs networks.** A commune can be served by several networks. A
  commune counts as *affected* if at least one of its networks had a
  non-compliant sample in the period, so the indicator is a little pessimistic
  for big cities with many networks.
- **No population data.** The dataset doesn't say how many people each network
  serves, so the KPIs are per sample or per commune, not per inhabitant.
- **Monitoring changes over time.** PFAS have only been tested systematically
  since 2026 (EU directive 2020/2184), and the list of pesticide metabolites
  searched for changes from year to year. A rise in exceedances can mean
  *better detection*, not worse water.
- **2026 is incomplete.** Use the "same period" toggle to compare like with like.
- **Map:** overseas départements are in all tables and rankings but not on the
  map (the simplified geometry only covers mainland France).
        """
    )


# ================================================================ 3. KPI OVERVIEW
elif page == PAGES[2]:
    page_header(3, "Key numbers", f"KPI overview, {scope_label()} – {period_label}", highlight="KPI overview")
    st.caption("Change shown against the same period of the previous year.")

    k = headline_kpis(data, year, ytd, SELECTED_DEPTS)
    kp = headline_kpis(data, year - 1, ytd, SELECTED_DEPTS) if year - 1 in YEARS else None

    def prev(key):
        return kp[key] if kp else None

    r1 = st.columns(4)
    r1[0].metric("Samples analysed", f"{k['samples']:,}",
                 delta=f"{(k['samples'] / prev('samples') - 1) * 100:+.1f}%" if kp else None,
                 delta_color="off", border=True,
                 help="Distinct samples taken by the ARS (monitoring effort).")
    r1[1].metric("Microbiological compliance", fmt_pct(k["bact_compliance"], 2),
                 delta=delta_pts(k["bact_compliance"], prev("bact_compliance"), 2), border=True,
                 help="Share of samples with E. coli / enterococci within the legal limits.")
    r1[2].metric("Physico-chemical compliance", fmt_pct(k["chim_compliance"], 2),
                 delta=delta_pts(k["chim_compliance"], prev("chim_compliance"), 2), border=True,
                 help="Share of samples meeting all chemical limits (pesticides, nitrates, metals...). "
                      "Samples under a temporary exemption (dérogation) count as compliant.")
    r1[3].metric("Communes with ≥1 non-compliant sample", fmt_pct(k["communes_affected_pct"]),
                 delta=delta_pts(k["communes_affected_pct"], prev("communes_affected_pct")),
                 delta_color="inverse", border=True,
                 help=f"{k['communes_affected']:,} of {k['communes']:,} communes.")

    r2 = st.columns(4)
    r2[0].metric("Exceedances per 10,000 analyses", f"{k['exceed_per_10k']:.1f}",
                 delta=f"{k['exceed_per_10k'] - prev('exceed_per_10k'):+.1f}" if kp else None,
                 delta_color="inverse", border=True,
                 help="Results above their legal limit, all regulated parameters together.")
    r2[1].metric("Nitrate analyses above 50 mg/L", fmt_pct(k["nitrates_exceed_pct"], 2),
                 delta=delta_pts(k["nitrates_exceed_pct"], prev("nitrates_exceed_pct"), 2),
                 delta_color="inverse", border=True)
    r2[2].metric("PFAS analyses (sum of 20)", f"{k['pfas_analyses']:,}",
                 delta=f"{k['pfas_analyses'] - prev('pfas_analyses'):+,}" if kp else None,
                 delta_color="off", border=True,
                 help="Monitoring coverage of PFAS, the 'forever chemicals'.")
    r2[3].metric("PFAS results above 0.1 µg/L", f"{k['pfas_exceedances']:,}",
                 delta=f"{k['pfas_exceedances'] - prev('pfas_exceedances'):+,}" if kp else None,
                 delta_color="inverse", border=True)

    st.divider()
    left, right = st.columns([3, 2])

    with left:
        st.subheader("Bacteria are a summer problem")
        m = data["monthly"]
        if SELECTED_DEPTS:
            m = m[m["dept"].isin(SELECTED_DEPTS)]
        mr = monthly_rates(m)
        fig = go.Figure()
        for y in YEARS:
            d = mr[mr["year"] == y]
            fig.add_trace(go.Scatter(
                x=[MONTHS[i - 1] for i in d["month"]], y=d["bact_nc_rate"], name=str(y),
                mode="lines+markers", line=dict(width=3 if y == year else 1.5, color=YEAR_COLORS.get(y, GREY)),
                marker=dict(size=7 if y == year else 5),
                hovertemplate="%{x} " + str(y) + ": %{y:.2f}% non-compliant<extra></extra>"))
        fig.update_layout(yaxis_title="Microbiological non-compliance (%)", height=380,
                          margin=dict(t=10, b=10), legend=dict(orientation="h", y=1.1),
                          hovermode="x unified")
        st.plotly_chart(fig, width="stretch", theme=None)
        note("Monthly share of samples failing the microbiological limits. "
                   "The rate roughly triples between winter and late summer: warm water "
                   "and storms favour bacterial growth, and some small networks struggle "
                   "with disinfection.")

    with right:
        st.subheader("Year on year")
        rows = []
        for y in YEARS:
            # always Jan..ytd_month here, otherwise the partial year looks better than it is
            kk = headline_kpis(data, y, YTD_MONTH < 12, SELECTED_DEPTS)
            rows.append({"year": str(y), "Microbiological": 100 - kk["bact_compliance"],
                         "Physico-chemical": 100 - kk["chim_compliance"]})
        yy = pd.DataFrame(rows).melt("year", var_name="type", value_name="nc")
        fig = px.bar(yy, x="year", y="nc", color="type", barmode="group",
                     color_discrete_map={"Microbiological": BLUE, "Physico-chemical": PINK},
                     text=yy["nc"].map(lambda v: f"{v:.1f}%"))
        fig.update_traces(textposition="outside", hovertemplate="%{x}: %{y:.2f}%<extra></extra>")
        fig.update_layout(yaxis_title="Non-compliant samples (%)", xaxis_title=None, height=380,
                          margin=dict(t=10, b=10), legend=dict(orientation="h", y=1.1, title=None))
        st.plotly_chart(fig, width="stretch", theme=None)
        st.caption(f"Every year is cut at January-{MONTHS[YTD_MONTH - 1]} here, because {LATEST} "
                   "stops there. Comparing a partial year with full years would be misleading.")


# ================================================================ 4. TERRITORIES
elif page == PAGES[3]:
    page_header(4, "Territories", f"Where are the problems? – {period_label}", highlight="problems")

    sc = scorecard()
    metrics = {
        "Microbiological non-compliance (%)": "bact_nc_rate",
        "Physico-chemical non-compliance (%)": "chim_nc_rate",
        "Communes with ≥1 non-compliant sample (%)": "communes_affected_pct",
        "Nitrate analyses above 50 mg/L (%)": "nitrates_exceed_pct",
        "Attention score (0-100)": "attention_score",
    }
    choice = st.selectbox("Indicator", list(metrics))
    metric = metrics[choice]

    c1, c2 = st.columns([3, 2])
    with c1:
        # choropleth_map with a blank style: no basemap tiles to download, works offline
        fig = px.choropleth_map(
            sc, geojson=load_geojson(), locations="dept", featureidkey="properties.code",
            color=metric, color_continuous_scale=MAP_SCALE, hover_name="dept_name",
            hover_data={"dept": True, "region": True, metric: ":.2f", "status": True},
            labels={metric: choice}, map_style="white-bg",
            center={"lat": 46.6, "lon": 2.4}, zoom=4.3, opacity=0.9,
        )
        fig.update_layout(height=560, margin=dict(l=0, r=0, t=0, b=0),
                          coloraxis_colorbar=dict(title=None, thickness=12))
        st.plotly_chart(fig, width="stretch", theme=None)
        st.caption("Mainland France only on the map; overseas départements are in the ranking and table.")

    with c2:
        top = sc.nlargest(15, metric).sort_values(metric)
        fig = px.bar(top, x=metric, y="dept_name", orientation="h",
                     color="status", color_discrete_map=STATUS_COLORS,
                     category_orders={"status": list(STATUS_COLORS)},
                     hover_data={"region": True, metric: ":.2f"}, labels={metric: choice, "dept_name": ""})
        nat = None
        if metric == "bact_nc_rate":
            nat = sc["nat_bact_nc_rate"].iloc[0] if len(sc) else None
        elif metric == "chim_nc_rate":
            nat = sc["nat_chim_nc_rate"].iloc[0] if len(sc) else None
        if nat is not None:
            fig.add_vline(x=nat, line_dash="dash", line_color=GREY,
                          annotation_text=f"France {nat:.1f}%", annotation_position="top right",
                          annotation_font_color=GREY)
        fig.update_layout(height=560, margin=dict(t=60, b=10),
                          legend=dict(title=None, orientation="h", yanchor="bottom", y=1.0, xanchor="left", x=0,
                                      entrywidth=80),
                          yaxis=dict(categoryorder="total ascending"))
        st.subheader("Top 15")
        st.plotly_chart(fig, width="stretch", theme=None)

    st.divider()
    st.subheader("Two different problems, two different maps")
    fig = px.scatter(
        sc, x="bact_nc_rate", y="chim_nc_rate", size="samples", color="status",
        color_discrete_map=STATUS_COLORS, hover_name="dept_name", size_max=28,
        category_orders={"status": list(STATUS_COLORS)},
        hover_data={"region": True, "samples": ":,", "bact_nc_rate": ":.2f", "chim_nc_rate": ":.2f"},
        labels={"bact_nc_rate": "Microbiological non-compliance (%)",
                "chim_nc_rate": "Physico-chemical non-compliance (%)"},
    )
    if len(sc):
        fig.add_vline(x=sc["nat_bact_nc_rate"].iloc[0], line_dash="dot", line_color=GREY)
        fig.add_hline(y=sc["nat_chim_nc_rate"].iloc[0], line_dash="dot", line_color=GREY)
        # label the extremes only, labelling all 101 would be unreadable
        extremes = pd.concat([sc.nlargest(4, "bact_nc_rate"), sc.nlargest(3, "chim_nc_rate")])
        for _, r in extremes.iterrows():
            fig.add_annotation(x=r["bact_nc_rate"], y=r["chim_nc_rate"], text=r["dept_name"],
                               showarrow=False, yshift=14, font=dict(size=11))
    fig.update_layout(height=480, margin=dict(t=10), legend=dict(title="Status"))
    st.plotly_chart(fig, width="stretch", theme=None)
    note(
        "Each bubble is a département (size = number of samples); dotted lines are the national rates. "
        "Départements with bacteria problems (right) are rarely the ones with chemical problems (top): "
        "mountain and rural areas on one side, large farming plains on the other.")

    st.divider()
    st.subheader("Benchmark a département")
    names = sc.sort_values("dept_name")
    pick = st.selectbox("Département", names["dept_name"], index=0)
    row = sc[sc["dept_name"] == pick].iloc[0]
    scorecard_all = dept_scorecard(data, year, ytd)  # whole country, ignores the region filter
    reg = scorecard_all[scorecard_all["region"] == row["region"]]

    def agg_rates(df):
        return pd.Series({
            "Microbiological NC (%)": safe_rate(df["bact_nc"].sum(), df["bact_tested"].sum()),
            "Physico-chemical NC (%)": safe_rate(df["chim_nc"].sum(), df["chim_tested"].sum()),
            "Communes affected (%)": safe_rate(df["communes_affected"].sum(), df["communes"].sum()),
        })

    bench = pd.DataFrame({
        pick: agg_rates(sc[sc["dept_name"] == pick]),
        f"Region ({row['region']})": agg_rates(reg),
        "France": agg_rates(scorecard_all),
    }).reset_index(names="indicator").melt("indicator", var_name="scope", value_name="value")
    fig = px.bar(bench, x="indicator", y="value", color="scope", barmode="group",
                 color_discrete_sequence=[PINK, SKY, BLUE], text=bench["value"].map(lambda v: f"{v:.1f}"))
    fig.update_traces(textposition="outside")
    fig.update_layout(height=380, xaxis_title=None, yaxis_title="%", legend=dict(title=None, orientation="h", y=1.12),
                      margin=dict(t=10))
    b1, b2 = st.columns([3, 1])
    b1.plotly_chart(fig, width="stretch")
    with b2:
        st.metric("Status", row["status"])
        st.metric("Attention score", f"{row['attention_score']:.0f} / 100")
        rank = int((scorecard_all["attention_score"] > row["attention_score"]).sum()) + 1
        st.metric("National rank", f"{rank} / {len(scorecard_all)}", help="1 = needs the most attention")

    st.divider()
    st.subheader("Scorecard")
    st.caption(
        "Flags: microbiological or physico-chemical rate above twice the national rate, "
        "more than 5% of nitrate analyses above 50 mg/L, or a rate up by more than 1 point "
        "vs the previous year. 2 flags or more, or a rate above 4 times the national one = Priority; "
        "1 flag = Watch.")
    show = sc[["dept", "dept_name", "region", "status", "attention_score", "samples",
               "bact_nc_rate", "bact_change", "chim_nc_rate", "chim_change",
               "communes_affected_pct", "nitrates_exceed_pct"]]
    st.dataframe(
        show, hide_index=True, width="stretch", height=420,
        column_config={
            "dept": "Code", "dept_name": "Département", "region": "Region", "status": "Status",
            "attention_score": st.column_config.ProgressColumn("Attention score", min_value=0, max_value=100, format="%d"),
            "samples": st.column_config.NumberColumn("Samples", format="%d"),
            "bact_nc_rate": st.column_config.NumberColumn("Microbio NC %", format="%.2f"),
            "bact_change": st.column_config.NumberColumn("Δ vs last year (pts)", format="%+.2f"),
            "chim_nc_rate": st.column_config.NumberColumn("Chemical NC %", format="%.2f"),
            "chim_change": st.column_config.NumberColumn("Δ vs last year (pts)", format="%+.2f"),
            "communes_affected_pct": st.column_config.NumberColumn("Communes affected %", format="%.1f"),
            "nitrates_exceed_pct": st.column_config.NumberColumn("Nitrates >50 %", format="%.2f"),
        },
    )
    st.download_button("Download the scorecard (CSV)", show.to_csv(index=False).encode("utf-8"),
                       file_name=f"scorecard_{year}.csv", mime="text/csv")


# ================================================================ 5. WHAT GOES WRONG
elif page == PAGES[4]:
    page_header(5, "Causes", f"What causes non-compliance? – {period_label}", highlight="causes")
    p = data["params"]
    if SELECTED_DEPTS:
        p = p[p["dept"].isin(SELECTED_DEPTS)]
    a_col, e_col = ("analyses_ytd", "exceedances_ytd") if ytd else ("analyses", "exceedances")
    py = p[p["year"] == year]

    fam = py.groupby("family", as_index=False)[[a_col, e_col]].sum()
    fam["share"] = fam[e_col] / fam[e_col].sum() * 100
    fam = fam.sort_values(e_col)

    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Exceedances by family")
        fig = px.bar(fam, x=e_col, y="family", orientation="h", color_discrete_sequence=[BLUE],
                     text=fam["share"].map(lambda v: f"{v:.0f}%"),
                     labels={e_col: "Results above the legal limit", "family": ""})
        fig.update_traces(textposition="outside", cliponaxis=False)
        fig.update_xaxes(range=[0, fam[e_col].max() * 1.15])
        fig.update_layout(height=400, margin=dict(t=10))
        st.plotly_chart(fig, width="stretch", theme=None)
        note("Pesticides (mostly their breakdown products, the <i>metabolites</i>) are by far "
                   "the first cause of exceedances, ahead of bacteria and nitrates.")

    with c2:
        st.subheader("How it evolves")
        fy = []
        for y in YEARS:
            ac, ec = "analyses_ytd", "exceedances_ytd"  # same months for every year
            g = p[p["year"] == y].groupby("family")[[ac, ec]].sum()
            g["per_10k"] = safe_rate(g[ec], g[ac]) * 100
            g["year"] = str(y)
            fy.append(g.reset_index()[["family", "year", "per_10k"]])
        fy = pd.concat(fy)
        main_fams = ["Pesticides", "Microbiology", "Nitrates / nitrites", "PFAS"]
        fy = fy[fy["family"].isin(main_fams)]
        fig = px.line(fy, x="year", y="per_10k", facet_col="family", facet_col_wrap=2, markers=True,
                      color_discrete_sequence=[BLUE], labels={"per_10k": "per 10,000 analyses", "year": ""})
        fig.update_yaxes(matches=None, showticklabels=True)
        fig.for_each_annotation(lambda a: a.update(text=a.text.split("=")[-1]))
        fig.update_layout(height=400, margin=dict(t=30))
        st.plotly_chart(fig, width="stretch", theme=None)
        st.caption(f"Exceedance rate per family, January-{MONTHS[YTD_MONTH - 1]} of each year. "
                   "Each panel has its own scale.")

    st.subheader("Top 15 parameters above their limit")
    top = (py.groupby(["family", "code", "parameter", "limit_txt"], as_index=False)
             .agg(analyses=(a_col, "sum"), exceedances=(e_col, "sum"), depts=("dept", "nunique"),
                  max_value=("max_value", "max")))
    top["rate"] = safe_rate(top["exceedances"], top["analyses"])
    top = top.nlargest(15, "exceedances")
    st.dataframe(top, hide_index=True, width="stretch", column_config={
        "family": "Family", "code": "Code", "parameter": "Parameter", "limit_txt": "Legal limit",
        "analyses": st.column_config.NumberColumn("Analyses", format="%d"),
        "exceedances": st.column_config.NumberColumn("Above limit", format="%d"),
        "depts": st.column_config.NumberColumn("Départements analysed", format="%d"),
        "max_value": st.column_config.NumberColumn("Max value", format="%.3f"),
        "rate": st.column_config.NumberColumn("% above limit", format="%.2f"),
    })

    st.divider()
    n1, n2 = st.columns(2)
    with n1:
        st.subheader("Nitrates in distribution networks")
        u = data["udi"][data["udi"]["year"] == year]
        if SELECTED_DEPTS:
            u = u[u["dept"].isin(SELECTED_DEPTS)]
        u = u.dropna(subset=["nitrates_mean"])
        fig = px.histogram(u, x="nitrates_mean", nbins=60, color_discrete_sequence=[BLUE],
                           labels={"nitrates_mean": "Average nitrates in the network (mg/L)"})
        fig.add_vline(x=50, line_color="#d63c3c", annotation_text="legal limit 50 mg/L")
        fig.add_vline(x=25, line_dash="dot", line_color=GREY, annotation_text="25 mg/L guide level",
                      annotation_position="top left")
        fig.update_layout(height=360, yaxis_title="Networks", margin=dict(t=10), bargap=0.05)
        st.plotly_chart(fig, width="stretch", theme=None)
        over = (u["nitrates_mean"] > 50).sum()
        between = ((u["nitrates_mean"] > 25) & (u["nitrates_mean"] <= 50)).sum()
        st.caption(f"{len(u):,} networks with nitrate measurements. {over} have an average above "
                   f"50 mg/L and {between:,} sit between 25 and 50 mg/L, the zone where the "
                   "resource is already under pressure.")
    with n2:
        st.subheader("PFAS: monitoring is catching up")
        pf = p[p["code"] == "SPFAS"].groupby("year", as_index=False)[["analyses", "exceedances"]].sum()
        pf["year"] = pf["year"].astype(str)
        pf["rate"] = safe_rate(pf["exceedances"], pf["analyses"])
        fig = go.Figure()
        fig.add_bar(x=pf["year"], y=pf["analyses"], marker_color=BLUE, name="Analyses",
                    text=pf["analyses"].map("{:,}".format), textposition="outside")
        fig.update_layout(height=360, yaxis_title="PFAS analyses (sum of 20)", margin=dict(t=10),
                          showlegend=False)
        st.plotly_chart(fig, width="stretch", theme=None)
        st.caption(" · ".join(f"{r.year}: {int(r.exceedances)} above 0.1 µg/L ({r.rate:.1f}%)"
                              for r in pf.itertuples()) +
                   f". {LATEST} is partial. Systematic PFAS testing became compulsory in January 2026, "
                   "so the jump in exceedances in 2024-2025 mostly reflects better detection.")


# ================================================================ 6. DRILL-DOWN
elif page == PAGES[5]:
    page_header(6, "Zoom in", "Drill-down: département → communes → networks", highlight="Drill-down")
    sc_all = dept_scorecard(data, year, ytd)
    options = sc_all if not SELECTED_DEPTS else sc_all[sc_all["dept"].isin(SELECTED_DEPTS)]
    options = options.sort_values("attention_score", ascending=False)
    labels = [f"{r.dept_name} ({r.dept}) – {r.status}" for r in options.itertuples()]
    sel = st.selectbox("Département (sorted by attention score)", labels)
    dept = options.iloc[labels.index(sel)]["dept"]
    row = sc_all[sc_all["dept"] == dept].iloc[0]

    c = st.columns(4)
    c[0].metric("Microbiological NC", fmt_pct(row["bact_nc_rate"], 2),
                delta=delta_pts(row["bact_nc_rate"], row["nat_bact_nc_rate"], 2, " vs France"),
                delta_color="inverse", border=True)
    c[1].metric("Physico-chemical NC", fmt_pct(row["chim_nc_rate"], 2),
                delta=delta_pts(row["chim_nc_rate"], row["nat_chim_nc_rate"], 2, " vs France"),
                delta_color="inverse", border=True)
    c[2].metric("Communes affected", fmt_pct(row["communes_affected_pct"]),
                help=f"{int(row['communes_affected'])} of {int(row['communes'])} communes", border=True)
    c[3].metric("Status", row["status"], help=f"Attention score {row['attention_score']:.0f}/100", border=True)

    st.subheader("Month by month, against France")
    m = data["monthly"]
    dm = monthly_rates(m[m["dept"] == dept])
    nm = monthly_rates(m)
    kind = st.radio("Compliance type", ["Microbiological", "Physico-chemical"], horizontal=True)
    rate = "bact_nc_rate" if kind == "Microbiological" else "chim_nc_rate"
    fig = go.Figure()
    fig.add_scatter(x=nm["date"], y=nm[rate], name="France", line=dict(color=GREY, width=1.5, dash="dot"))
    fig.add_scatter(x=dm["date"], y=dm[rate], name=row["dept_name"], line=dict(color=BLUE, width=2.5),
                    mode="lines+markers", marker=dict(size=6))
    # highlight anomalous months (see utils.metrics.monthly_anomalies)
    an = monthly_anomalies(m)
    an = an[an["dept"] == dept]
    if len(an) and kind == "Microbiological":
        fig.add_scatter(x=an["date"], y=an["bact_nc_rate"], mode="markers", name="Anomaly (≥3× France)",
                        marker=dict(size=13, color="rgba(0,0,0,0)", line=dict(color="#d63c3c", width=2.5)))
    fig.update_layout(height=380, yaxis_title="Non-compliant samples (%)", hovermode="x unified",
                      legend=dict(orientation="h", y=1.12), margin=dict(t=10))
    st.plotly_chart(fig, width="stretch", theme=None)

    st.subheader("Communes")
    com = data["communes"][(data["communes"]["year"] == year) & (data["communes"]["dept"] == dept)].copy()
    bn, cn = ("bact_nc_ytd", "chim_nc_ytd") if ytd else ("bact_nc", "chim_nc")
    sn = "samples_ytd" if ytd else "samples"
    com = com[["insee", "commune", "udi_count", sn, bn, cn, "nitrates_max", "pesticides_total_max", "pfas_max"]]
    com = com.assign(_tot=com[bn] + com[cn]).sort_values("_tot", ascending=False).drop(columns="_tot")
    only_bad = st.checkbox("Only communes with at least one non-compliant sample", value=True)
    search = st.text_input("Search a commune", placeholder="e.g. Bastia")
    if only_bad:
        com = com[(com[bn] > 0) | (com[cn] > 0)]
    if search:
        com = com[com["commune"].str.contains(search, case=False, na=False)]
    st.dataframe(com, hide_index=True, width="stretch", height=360, column_config={
        "insee": "INSEE", "commune": "Commune", "udi_count": "Networks",
        sn: st.column_config.NumberColumn("Samples", format="%d"),
        bn: st.column_config.NumberColumn("Microbio NC", format="%d"),
        cn: st.column_config.NumberColumn("Chemical NC", format="%d"),
        "nitrates_max": st.column_config.NumberColumn("Max nitrates (mg/L)", format="%.1f"),
        "pesticides_total_max": st.column_config.NumberColumn("Max total pesticides (µg/L)", format="%.3f"),
        "pfas_max": st.column_config.NumberColumn("Max PFAS (µg/L)", format="%.3f"),
    })
    st.caption(f"{len(com):,} communes shown. Legal limits: nitrates 50 mg/L, total pesticides 0.5 µg/L, "
               "sum of 20 PFAS 0.1 µg/L.")

    st.subheader("Networks with the most problems")
    u = data["udi"][(data["udi"]["year"] == year) & (data["udi"]["dept"] == dept)].copy()
    u["bact_nc_rate"] = safe_rate(u["bact_nc"], u["bact_tested"])
    u = (u.assign(_tot=u["bact_nc"] + u["chim_nc"])
           .sort_values(["_tot", "exceedances"], ascending=False).drop(columns="_tot").head(15))
    st.dataframe(u[["udi", "samples", "bact_nc", "bact_nc_rate", "chim_nc", "exceedances", "nitrates_max"]],
                 hide_index=True, width="stretch", column_config={
                     "udi": "Network code (UDI)",
                     "samples": st.column_config.NumberColumn("Samples", format="%d"),
                     "bact_nc": st.column_config.NumberColumn("Microbio NC", format="%d"),
                     "bact_nc_rate": st.column_config.NumberColumn("Microbio NC %", format="%.1f"),
                     "chim_nc": st.column_config.NumberColumn("Chemical NC", format="%d"),
                     "exceedances": st.column_config.NumberColumn("Results above limit", format="%d"),
                     "nitrates_max": st.column_config.NumberColumn("Max nitrates", format="%.1f"),
                 })
    st.caption("Full year figures. Networks are the level where the operator acts (treatment, "
               "disinfection, pipe renewal), so this is the list to hand over to the field teams.")


# ================================================================ 7. INSIGHTS
elif page == PAGES[6]:
    page_header(7, "So what?", f"Insights and recommendations – {period_label}", highlight="recommendations")
    sc = dept_scorecard(data, year, ytd)
    k = headline_kpis(data, year, ytd)
    kp = headline_kpis(data, year - 1, ytd) if year - 1 in YEARS else None

    top_bact = sc.nlargest(5, "bact_nc_rate")
    top_chim = sc.nlargest(5, "chim_nc_rate")
    overlap = set(top_bact["dept"]) & set(top_chim["dept"])
    n_priority = int((sc["status"] == "Priority").sum())
    n_watch = int((sc["status"] == "Watch").sum())

    mr = monthly_rates(data["monthly"][data["monthly"]["year"].isin([y for y in YEARS if y < LATEST])])
    season = mr.groupby("month")["bact_nc_rate"].mean()
    summer, winter = season.loc[[6, 7, 8, 9]].mean(), season.loc[[12, 1, 2, 3]].mean()

    p = data["params"][data["params"]["year"] == year]
    ecol = "exceedances_ytd" if ytd else "exceedances"
    fam = p.groupby("family")[ecol].sum()
    pest_share = fam.get("Pesticides", 0) / fam.sum() * 100

    pfas = data["params"][data["params"]["code"] == "SPFAS"]
    pfas_by_year = pfas.groupby("year")["analyses"].sum()
    pfas_depts = (pfas[pfas["year"] == year].groupby("dept_name")[ecol].sum()
                  .loc[lambda s: s > 0].sort_values(ascending=False))

    st.subheader("What the data says")
    trend = ""
    if kp:
        d_b = k["bact_compliance"] - kp["bact_compliance"]
        d_c = k["chim_compliance"] - kp["chim_compliance"]
        trend = (f" Compared with {year - 1} (same period), microbiological compliance moved by "
                 f"{d_b:+.2f} pts and physico-chemical compliance by {d_c:+.2f} pts.")
    st.markdown(
        f"""
1. **Overall, tap water is very good, but not everywhere.** {k['bact_compliance']:.1f}% of samples
   meet the microbiological limits and {k['chim_compliance']:.1f}% the chemical ones.{trend}
   Still, **{k['communes_affected_pct']:.0f}% of communes** ({k['communes_affected']:,}) had at least
   one non-compliant sample.
2. **There are two separate problems with two separate geographies.** The worst microbiological
   rates are in {", ".join(top_bact["dept_name"])} (mountains, Corsica, scattered rural
   networks). The worst chemical rates are in {", ".join(top_chim["dept_name"])} (large farming
   plains of the north and east). {"None of them appear in both lists." if not overlap else
   f"Only {', '.join(sc[sc['dept'].isin(overlap)]['dept_name'])} appear in both lists."}
3. **Pesticide residues are the first cause of exceedances** ({pest_share:.0f}% of all results
   above a limit), and it's mainly *metabolites* of old products such as chloridazone and
   chlorothalonil, some of them banned years ago. They stay in groundwater for a long time.
4. **Bacteria follow the seasons.** On average the microbiological non-compliance rate is
   **{summer / winter:.1f}× higher from June to September** than in winter months.
5. **PFAS are a new front.** Analyses went from {pfas_by_year.iloc[0]:,} in {pfas_by_year.index[0]} to
   {pfas_by_year.get(year, 0):,} in {year}, and results above the 0.1 µg/L limit show up in
   {len(pfas_depts)} départements (mostly {", ".join(pfas_depts.index[:5])}). Part of the rise is
   simply better detection.
6. **{n_priority} départements are flagged *Priority* and {n_watch} *Watch*** with the scorecard rules.
        """
    )

    st.subheader("What it means for decision-makers")
    st.markdown(
        """
- One national plan won't fit. Microbiological problems call for **operational fixes**
  (disinfection, network maintenance, support to small municipal operators), while
  chemical problems call for **resource protection** (catchment protection areas,
  farming practices, sometimes new treatment plants), which takes years.
- The summer peak is predictable, so it can be **planned for**: more sampling and
  disinfection checks before July in the networks that failed last summer.
- Rising PFAS and pesticide-metabolite figures will keep increasing as more substances
  are searched for. Agencies should **communicate early** so that "more detections" isn't
  read as "the water got worse".
        """
    )

    st.subheader("Recommendations")
    prio = sc[sc["status"] == "Priority"].head(8)
    st.markdown(
        f"""
1. **Target the Priority départements first** ({", ".join(prio["dept_name"]) if len(prio) else "none this period"}):
   review their worst networks (page 6) with the operators and set a compliance
   target for next year.
2. **Summer plan for bacteria-prone areas:** reinforce chlorination checks and sampling
   from June to September in the départements at the top of the microbiological ranking,
   and help small rural networks pool their management (inter-municipal structures).
3. **Protect the resource where pesticides and nitrates exceed the limits:** speed up
   catchment protection plans and agricultural agreements in the northern and eastern
   plains; plan treatment (activated carbon, blending of resources) where the limit is
   exceeded repeatedly.
4. **PFAS:** keep the new systematic monitoring, publish the results per commune, and
   investigate the networks above 0.1 µg/L for an industrial source.
5. **Improve the data itself:** add the population served per network so that KPIs can
   be expressed in *people exposed* rather than samples or communes.
        """
    )
    st.info("Use the filters in the sidebar: the numbers in this page update with the year and the "
            "period. The scorecard on page 4 can be downloaded as CSV for follow-up.")
