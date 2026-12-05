
import os
import streamlit as st
import pandas as pd
import plotly.express as px
from datetime import datetime
from groq import Groq
from radar_pipeline import classify_article as classify_signal, get_action, get_quadrant, run_scout

# ── PAGE CONFIG
st.set_page_config(page_title="Regulation Radar", page_icon="📡", layout="wide")
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;700&family=DM+Sans:wght@400;500&display=swap');

/* Fonts */
html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

h1, h2, h3 {
    font-family: 'Playfair Display', serif !important;
}

/* Main background */
.stApp {
    background-color: #e8f0fe;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background-color: #1d3a8a;
}

[data-testid="stSidebar"] * {
    color: #bdd4ff !important;
    font-family: 'DM Sans', sans-serif !important;
}

[data-testid="stSidebar"] h1,
[data-testid="stSidebar"] h2,
[data-testid="stSidebar"] h3 {
    color: #93b8ff !important;
    font-family: 'DM Sans', sans-serif !important;
}

/* Metric cards */
[data-testid="stMetric"] {
    background-color: #ffffff;
    border-radius: 10px;
    padding: 16px;
    border: 0.5px solid #c5d8f8;
}

[data-testid="stMetricValue"] {
    color: #1d3a8a;
    font-family: 'Playfair Display', serif !important;
    font-weight: 700;
    font-size: 2rem !important;
}

[data-testid="stMetricLabel"] {
    color: #5a7abf;
    font-size: 0.85rem;
    font-family: 'DM Sans', sans-serif !important;
}

/* Primary button */
.stButton > button[kind="primary"] {
    background-color: #1d4ed8;
    color: white;
    border: none;
    border-radius: 8px;
    padding: 10px 24px;
    font-weight: 500;
    font-family: 'DM Sans', sans-serif !important;
    font-size: 0.95rem;
    transition: background-color 0.2s;
}

.stButton > button[kind="primary"]:hover {
    background-color: #1e40af;
}

/* Title */
h1 {
    color: #1d3a8a !important;
    font-family: 'Playfair Display', serif !important;
    font-weight: 700;
}

/* Section headers */
h2, h3 {
    color: #1d3a8a !important;
    font-family: 'Playfair Display', serif !important;
}

/* Expander cards */
[data-testid="stExpander"] {
    background-color: #ffffff;
    border-radius: 10px;
    border: 0.5px solid #c5d8f8;
    margin-bottom: 8px;
}

/* Dataframe */
[data-testid="stDataFrame"] {
    background-color: #ffffff;
    border-radius: 10px;
    border: 0.5px solid #c5d8f8;
}

/* Divider */
hr {
    border-color: #c5d8f8;
}

/* Caption */
.stCaption {
    color: #5a7abf;
    font-family: 'DM Sans', sans-serif !important;
}

/* Info box */
.stAlert {
    background-color: #ffffff;
    border: 0.5px solid #c5d8f8;
    border-radius: 10px;
    color: #1d3a8a;
}
</style>
""", unsafe_allow_html=True)

client = Groq(api_key=os.environ.get("GROQ_API_KEY"))

def classify_article(article):
    return classify_signal(client, article)


def run_pipeline():
    with st.spinner("🛰 Scout — fetching regulatory feeds..."):
        articles = run_scout()
    if not articles:
        st.warning("No articles found in the last 14 days.")
        return []
    classified = []
    progress = st.progress(0, text="🔬 Classifier — analyzing articles...")
    for i, a in enumerate(articles):
        result = classify_article(a)
        classified.append(result)
        progress.progress((i + 1) / len(articles),
                          text=f"🔬 Classifying {i+1}/{len(articles)}...")
    ranked = []
    for c in classified:
        if "error" in c:
            continue
        score    = int(c.get("risk_score", 5))
        timeline = c.get("enforcement_timeline", "Unclear")
        quadrant = get_quadrant(score, timeline)
        ranked.append({**c, "risk_score": score,
                       "quadrant": quadrant,
                       "action": get_action(quadrant)})
    ranked.sort(key=lambda x: x["risk_score"], reverse=True)
    return ranked

# ── UI
st.title("📡 Regulation Radar")
st.caption("AI & privacy regulatory signals — scored for ad-tech product impact")

st.sidebar.header("Filters")
filter_jurisdiction = st.sidebar.multiselect("Jurisdiction",
    ["EU", "US-Federal", "US-State", "Global"],
    default=["EU", "US-Federal", "US-State", "Global"])
filter_risk = st.sidebar.multiselect("Risk Level",
    ["High", "Medium", "Low"], default=["High", "Medium", "Low"])
filter_area = st.sidebar.multiselect("Product Area",
    ["Ad targeting", "Consent UI", "Data collection", "Model training",
     "First-party data", "Transparency obligations", "Enforcement"],
    default=["Ad targeting", "Consent UI", "Data collection", "Model training",
             "First-party data", "Transparency obligations", "Enforcement"])
filter_timeline = st.sidebar.multiselect("Enforcement Timeline",
    ["Immediate", "6mo", "1yr", "2yr+", "Unclear"],
    default=["Immediate", "6mo", "1yr", "2yr+", "Unclear"])

if st.button("🔄 Refresh Signals", type="primary"):
    st.session_state["results"] = run_pipeline()
    st.session_state["last_run"] = datetime.now().strftime("%Y-%m-%d %H:%M")

if "results" not in st.session_state:
    st.info("Click **Refresh Signals** to fetch the latest regulatory signals.")
else:
    results = st.session_state["results"]
    st.caption(f"Last updated: {st.session_state.get('last_run', 'Unknown')}")
    if not results:
        st.warning("No results to display.")
    else:
        filtered = [
            r for r in results
            if r.get("jurisdiction")          in filter_jurisdiction
            and r.get("risk_level")           in filter_risk
            and r.get("enforcement_timeline") in filter_timeline
            and any(area in r.get("affected_product_area", "") for area in filter_area)
        ]
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Total Signals",  len(filtered))
        col2.metric("🔴 Act Now",     sum(1 for r in filtered if r["quadrant"] == "🔴 Act Now"))
        col3.metric("🟡 Plan Ahead",  sum(1 for r in filtered if r["quadrant"] == "🟡 Plan Ahead"))
        col4.metric("🟠 Monitor",     sum(1 for r in filtered if r["quadrant"] == "🟠 Monitor"))
        st.divider()

        st.subheader("Risk Matrix")
        df = pd.DataFrame(filtered)
        display_cols = ["quadrant", "risk_score", "regulation_name", "jurisdiction",
                        "affected_product_area", "enforcement_timeline", "title", "summary", "action"]
        df_display = df[[c for c in display_cols if c in df.columns]].copy()
        df_display.columns = ["Quadrant", "Score", "Regulation", "Jurisdiction",
                               "Product Area", "Timeline", "Title", "Summary", "Action"][:len(df_display.columns)]
        st.dataframe(df_display, use_container_width=True, hide_index=True,
            column_config={"Score": st.column_config.ProgressColumn(
                "Score", min_value=0, max_value=10, format="%d")})
        st.divider()

        st.subheader("Impact vs. Timeline")
        timeline_order = {"Immediate": 1, "6mo": 2, "1yr": 3, "2yr+": 4, "Unclear": 5}
        for r in filtered:
            r["timeline_rank"] = timeline_order.get(r["enforcement_timeline"], 5)
        df_chart = pd.DataFrame(filtered)
        if not df_chart.empty:
            color_map = {
                "🔴 Act Now":    "#ef4444",
                "🟡 Plan Ahead": "#f59e0b",
                "🟠 Monitor":    "#f97316",
                "⚪ Park It":    "#9ca3af",
            }
            fig = px.scatter(df_chart, x="timeline_rank", y="risk_score",
                color="quadrant", color_discrete_map=color_map,
                hover_data=["title", "regulation_name", "summary"],
                text="regulation_name", size_max=20)
            fig.update_traces(marker=dict(size=18), textposition="top center")
            fig.update_layout(
                xaxis=dict(tickvals=[1,2,3,4,5],
                           ticktext=["Immediate","6mo","1yr","2yr+","Unclear"],
                           title="Enforcement Timeline →"),
                yaxis=dict(title="Risk Score (Impact) →", range=[0, 11]),
                legend_title="Quadrant", height=450, plot_bgcolor="#f8fafc")
            fig.add_hline(y=6, line_dash="dash", line_color="#cbd5e1")
            fig.add_vline(x=3.5, line_dash="dash", line_color="#cbd5e1")
            st.plotly_chart(fig, use_container_width=True)
        st.divider()

        st.subheader("Signal Details")
        for r in filtered:
            with st.expander(f"{r['quadrant']} — {r['title']}"):
                c1, c2, c3 = st.columns(3)
                c1.markdown(f"**Regulation:** {r.get('regulation_name','N/A')}")
                c2.markdown(f"**Risk Score:** {r.get('risk_score','N/A')}/10")
                c3.markdown(f"**Timeline:** {r.get('enforcement_timeline','N/A')}")
                st.markdown(f"**Product Impact:** {r.get('summary','N/A')}")
                st.markdown(f"**Recommended Action:** {r.get('action','N/A')}")
                st.markdown(f"[Read article →]({r.get('link','#')})")

