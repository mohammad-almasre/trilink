"""Skills demand dashboard."""

from __future__ import annotations

import json
import re

import pandas as pd
import plotly.express as px
import streamlit as st

from core.config import JOBS_PATH

st.set_page_config(
    page_title="TriLink | Skills Dashboard",
    page_icon="🇯🇴",
    layout="wide",
    initial_sidebar_state="expanded",
)

SKILLS = [
    "Python", "JavaScript", "TypeScript", "Java", "C#", "PHP", "Go",
    "React", "Angular", "Vue", "Node.js", "Django", "Flask", "Spring",
    "SQL", "PostgreSQL", "MySQL", "MongoDB", "Redis",
    "AWS", "Azure", "Docker", "Kubernetes", "Git", "Linux",
    "Machine Learning", "Deep Learning", "NLP", "TensorFlow", "PyTorch",
    "Data Analysis", "Tableau", "Power BI", "ETL",
    "Accounting", "IFRS", "Audit", "Taxation", "Budgeting",
    "Financial Analysis", "Financial Modeling", "Forecasting",
    "ERP", "SAP", "Oracle", "QuickBooks", "Reconciliation",
    "Risk Management", "Compliance",
    "Excel", "Agile", "Scrum", "Communication", "Leadership",
    "English", "Arabic",
]

st.header("Skills Dashboard")
st.caption("What the Jordanian job market is hiring for, right now.")


@st.cache_data
def load_jobs() -> list[dict]:
    if not JOBS_PATH.exists():
        return []
    return json.loads(JOBS_PATH.read_text(encoding="utf-8"))


@st.cache_data
def compute_skill_counts(jobs_json: str) -> pd.DataFrame:
    """Count skill mentions across jobs, broken down by seniority."""
    jobs = json.loads(jobs_json)
    seniority_levels = ["entry", "junior", "mid"]
    rows = []

    for skill in SKILLS:
        pattern = re.compile(rf"(?<!\w){re.escape(skill)}(?!\w)", re.IGNORECASE)
        counts = {"skill": skill, "total": 0, "entry": 0, "junior": 0, "mid": 0}

        for job in jobs:
            text = f"{job.get('title', '')} {job.get('description', '')}"
            if pattern.search(text):
                counts["total"] += 1
                level = job.get("seniority_level", "")
                if level in seniority_levels:
                    counts[level] += 1

        rows.append(counts)

    return pd.DataFrame(rows).sort_values("total", ascending=False).reset_index(drop=True)


jobs_data = load_jobs()
if not jobs_data:
    st.error("No jobs found in data/processed/jobs.json.")
    st.stop()

sector_options = sorted({job.get("sector", "unknown") or "unknown" for job in jobs_data})
selected_sectors = st.multiselect("Filter by sector", sector_options, default=sector_options)
filtered_jobs = [job for job in jobs_data if (job.get("sector", "unknown") or "unknown") in selected_sectors]

if not filtered_jobs:
    st.warning("No jobs match the selected filters.")
    st.stop()

df_all = compute_skill_counts(json.dumps(filtered_jobs))
df_top20 = df_all.head(20).copy()

with st.container(border=True):
    fig_bar = px.bar(
        df_top20,
        x="total",
        y="skill",
        orientation="h",
        title=f"Top 20 Skills in Demand — {len(filtered_jobs)} Jordanian Job Postings",
        labels={"total": "Number of job postings", "skill": ""},
    )
    fig_bar.update_layout(yaxis=dict(autorange="reversed"))
    st.plotly_chart(fig_bar, use_container_width=True)

with st.container(border=True):
    seniority_order = ["entry", "junior", "mid"]
    df_melt = df_top20.melt(
        id_vars=["skill"],
        value_vars=seniority_order,
        var_name="seniority",
        value_name="count",
    )
    df_melt["seniority"] = pd.Categorical(
        df_melt["seniority"], categories=seniority_order, ordered=True
    )
    df_pivot = df_melt.pivot(index="skill", columns="seniority", values="count")
    df_pivot = df_pivot[seniority_order].loc[df_top20["skill"].tolist()]

    fig_heat = px.imshow(
        df_pivot.values,
        x=seniority_order,
        y=df_top20["skill"].tolist(),
        labels=dict(x="Seniority Level", y="Skill", color="Job Count"),
        title="Skills Demand by Seniority Level",
        color_continuous_scale="YlOrRd",
        aspect="auto",
    )
    st.plotly_chart(fig_heat, use_container_width=True)

st.caption(
    "Analysis across job postings — Akhtaboot + named-employer + curated synthetic samples."
)
