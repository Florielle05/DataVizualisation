"""
Look & feel of the app: colours, fonts, a few CSS animations and the plotly theme.

Everything visual lives here so app.py can stay about the analysis.
Palette idea: deep "ink" blue for text, a water blue and a rose pink as the two
main colours, on a warm cream background instead of the default white.
"""

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

# ---- colours (one colour = one meaning across the whole app)
INK = "#1d2b4f"        # text, titles
BLUE = "#2f6fb5"       # main series, microbiology
SKY = "#8fbbe8"
PINK = "#e0607e"       # second series, chemistry, "this year"
BLUSH = "#f9dbe3"
CREAM = "#fff8f3"
GREY = "#9a93a0"       # benchmarks, national averages
TEAL = "#4f9d95"

YEAR_COLORS = {2023: "#c9daf0", 2024: SKY, 2025: BLUE, 2026: PINK}
STATUS_COLORS = {"Priority": "#c8385a", "Watch": "#f0a25a", "OK": TEAL}
# sequential scale for the map: light blush -> deep blue (lightness always goes down)
MAP_SCALE = ["#fff4f0", "#f9dbe3", "#e9b4cb", "#b7a6d6", "#6f8fcf", "#2f6fb5", "#1d3a73"]


def _plotly_theme():
    t = go.layout.Template()
    t.layout = go.Layout(
        font=dict(family="DM Sans, sans-serif", color=INK, size=13),
        colorway=[BLUE, PINK, SKY, TEAL, "#f0a25a", "#b7a6d6"],
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(gridcolor="#f1e4e4", linecolor="#e6d6d6", zeroline=False),
        yaxis=dict(gridcolor="#f1e4e4", linecolor="#e6d6d6", zeroline=False),
        hoverlabel=dict(bgcolor="white", bordercolor=PINK, font=dict(family="DM Sans, sans-serif", color=INK)),
        legend=dict(bgcolor="rgba(0,0,0,0)"),
        bargap=0.25,
    )
    pio.templates["florielle"] = t
    pio.templates.default = "plotly_white+florielle"


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;700&family=Fraunces:opsz,wght@9..144,500;9..144,700&display=swap');

html, body, [class*="css"], .stMarkdown, .stText, p, li, label {
    font-family: 'DM Sans', sans-serif;
}
.stApp { background: #fff8f3; }

/* titles: a serif with some character instead of the default sans */
h1, h2, h3, .page-title {
    font-family: 'Fraunces', Georgia, serif !important;
    color: #1d2b4f !important;
    letter-spacing: -0.01em;
}
h2, h3 { font-weight: 600 !important; }

/* ---------- page header: "chapter" label + title with a hand-drawn-ish underline */
.chap { display: flex; align-items: center; gap: .6rem; margin-bottom: .2rem;
        animation: rise .5s ease both; }
.chap-num { font-family: 'Fraunces', serif; font-size: .95rem; font-weight: 700;
            color: #fff; background: #e0607e; border-radius: 999px; padding: .1rem .65rem; }
.chap-kicker { text-transform: uppercase; letter-spacing: .14em; font-size: .78rem;
               color: #2f6fb5; font-weight: 700; }
.page-title { font-size: 2.5rem; line-height: 1.15; margin: .2rem 0 .3rem 0;
              animation: rise .6s .05s ease both; }
.page-title span.mark {
    background: linear-gradient(transparent 62%, #f9dbe3 62%);
    padding: 0 .1em;
}
.lead { font-size: 1.08rem; color: #4a5575; max-width: 52rem; animation: rise .6s .1s ease both; }

/* ---------- content appears softly when you change page */
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div {
    animation: rise .55s ease both;
}
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:nth-child(2) { animation-delay: .05s; }
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:nth-child(3) { animation-delay: .10s; }
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:nth-child(4) { animation-delay: .15s; }
[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"] > div:nth-child(5) { animation-delay: .20s; }
@keyframes rise { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: none; } }

/* ---------- KPI cards */
[data-testid="stMetric"] {
    background: #ffffff;
    border: 1px solid #f1dfe3 !important;
    border-radius: 18px !important;
    box-shadow: 0 2px 0 #f9dbe3;
    position: relative; overflow: hidden;
    transition: transform .2s ease, box-shadow .2s ease;
}
[data-testid="stMetric"]::before {
    content: ""; position: absolute; left: 0; top: 0; height: 4px; width: 100%;
    background: linear-gradient(90deg, #2f6fb5, #8fbbe8, #e0607e);
    background-size: 200% 100%;
    animation: shimmer 6s linear infinite;
}
[data-testid="stMetric"]:hover { transform: translateY(-3px); box-shadow: 0 10px 24px rgba(47,111,181,.12); }
[data-testid="stMetricValue"] { font-family: 'Fraunces', serif; color: #1d2b4f; }
[data-testid="stMetricLabel"] p { font-weight: 500; color: #4a5575; }
@keyframes shimmer { from { background-position: 0% 0; } to { background-position: 200% 0; } }

/* ---------- sidebar */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #fdeef1 0%, #eef4fc 100%);
    border-right: 1px solid #f1dfe3;
}
.brand { display: flex; align-items: center; gap: .7rem; margin: .2rem 0 .4rem 0; }
.brand svg { animation: bob 3.2s ease-in-out infinite; flex: none; }
.brand-name { font-family: 'Fraunces', serif; font-weight: 700; font-size: 1.35rem; color: #1d2b4f; line-height: 1.1; }
.brand-sub { font-size: .82rem; color: #4a5575; margin-bottom: .6rem; }
@keyframes bob { 0%,100% { transform: translateY(0) rotate(-3deg); } 50% { transform: translateY(-5px) rotate(3deg); } }

/* story navigation: radio buttons styled like a table of contents */
[data-testid="stSidebar"] [role="radiogroup"] label {
    border-radius: 12px; padding: .28rem .55rem; margin-bottom: 2px;
    transition: background .2s ease, padding-left .2s ease;
}
[data-testid="stSidebar"] [role="radiogroup"] label:hover { background: rgba(224,96,126,.10); padding-left: .8rem; }
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {
    background: #ffffff; box-shadow: 0 2px 8px rgba(29,43,79,.08);
}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) p { font-weight: 700; color: #c8385a; }

.signature { font-size: .78rem; color: #8a86a0; margin-top: .6rem; }

/* ---------- misc */
hr { border-color: #f1dfe3 !important; }
[data-testid="stDataFrame"] { border-radius: 14px; overflow: hidden; border: 1px solid #f1dfe3; }
[data-testid="stAlert"] { border-radius: 14px; }
.stDownloadButton button, .stButton button {
    border-radius: 999px; border: 1.5px solid #e0607e; color: #c8385a; background: #fff;
    transition: all .2s ease;
}
.stDownloadButton button:hover, .stButton button:hover { background: #e0607e; color: #fff; }

/* hero wave on the first page */
.hero { position: relative; border-radius: 22px; overflow: hidden; margin: .6rem 0 1.2rem 0;
        background: linear-gradient(120deg, #2f6fb5 0%, #6f8fcf 45%, #e0607e 100%);
        color: #fff; padding: 1.6rem 1.8rem 3.4rem 1.8rem; animation: rise .7s ease both; }
.hero p { color: #fff; font-size: 1.1rem; max-width: 46rem; margin: 0; }
.hero b { font-family: 'Fraunces', serif; font-size: 2.1rem; display: block; line-height: 1.1; margin-bottom: .2rem; }
.hero svg { position: absolute; left: 0; bottom: -2px; width: 200%; height: 48px; animation: wave 9s linear infinite; }
@keyframes wave { from { transform: translateX(0); } to { transform: translateX(-50%); } }
.facts { display: flex; gap: 1.6rem; flex-wrap: wrap; margin-top: 1rem; }
.facts div { font-size: .92rem; opacity: .95; }

/* "takeaway" note used under some charts */
.note { border-left: 4px solid #e0607e; background: #fff; border-radius: 0 12px 12px 0;
        padding: .55rem .9rem; color: #3a4466; margin: .3rem 0 1rem 0; font-size: .95rem; }

@media (prefers-reduced-motion: reduce) { * { animation: none !important; transition: none !important; } }
</style>
"""

DROP_SVG = """
<svg width="38" height="46" viewBox="0 0 38 46" xmlns="http://www.w3.org/2000/svg">
  <defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
    <stop offset="0" stop-color="#8fbbe8"/><stop offset=".55" stop-color="#2f6fb5"/><stop offset="1" stop-color="#e0607e"/>
  </linearGradient></defs>
  <path d="M19 2 C19 2 4 20 4 30 a15 15 0 0 0 30 0 C34 20 19 2 19 2 Z" fill="url(#g)"/>
  <path d="M12 30 a7 7 0 0 0 7 7" stroke="#fff" stroke-width="2.5" fill="none" stroke-linecap="round" opacity=".8"/>
</svg>
"""

WAVE_SVG = """
<svg viewBox="0 0 1200 48" preserveAspectRatio="none" xmlns="http://www.w3.org/2000/svg">
  <path d="M0 24 C100 4 200 44 300 24 C400 4 500 44 600 24 C700 4 800 44 900 24 C1000 4 1100 44 1200 24 L1200 48 L0 48 Z" fill="#fff8f3"/>
</svg>
"""


def apply_style():
    _plotly_theme()
    st.markdown(CSS, unsafe_allow_html=True)


def sidebar_brand():
    st.sidebar.markdown(
        f"""<div class="brand">{DROP_SVG}<div class="brand-name">Tap Water<br>Quality Monitor</div></div>
        <div class="brand-sub">Where is tap water not good enough in France, and what can we do about it?</div>""",
        unsafe_allow_html=True,
    )


def page_header(num: int, kicker: str, title: str, highlight: str = "", lead: str = ""):
    """Chapter label + title. `highlight` is a part of the title to underline in pink."""
    shown = title.replace(highlight, f'<span class="mark">{highlight}</span>', 1) if highlight else title
    html = (f'<div class="chap"><span class="chap-num">{num:02d}</span>'
            f'<span class="chap-kicker">{kicker}</span></div>'
            f'<h1 class="page-title">{shown}</h1>')
    if lead:
        html += f'<p class="lead">{lead}</p>'
    st.markdown(html, unsafe_allow_html=True)


def hero(headline: str, text: str, facts: list[str]):
    facts_html = "".join(f"<div>{f}</div>" for f in facts)
    st.markdown(
        f'<div class="hero"><b>{headline}</b><p>{text}</p>'
        f'<div class="facts">{facts_html}</div>{WAVE_SVG}</div>',
        unsafe_allow_html=True,
    )


def note(text: str):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)
