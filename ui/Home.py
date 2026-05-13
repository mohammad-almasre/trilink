"""TriLink Streamlit landing page."""

import os

import streamlit as st
from dotenv import load_dotenv

from core.config import ENV_PATH

# Reload .env on every page render so the sidebar reflects the current state
# without requiring a server restart when the user creates or edits .env.
load_dotenv(ENV_PATH, override=True)

st.set_page_config(
    page_title="TriLink",
    page_icon="🇯🇴",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("TriLink")
st.subheader("Replacing wasta with proof.")

_has_key = bool(os.getenv("GEMINI_API_KEY", "").strip())
mode_label = "Live Gemini ready" if _has_key else "Demo mode: cached results"
st.sidebar.caption(mode_label)

st.markdown(
    """
Layla graduated top of her class in Computer Science from the Hashemite University.
Six months later she is still unemployed. Khaled, who scored lower, landed the job
through a family connection. This is **wasta** — and it is the default hiring
mechanism across Jordan.

**TriLink** is Jordan's first closed-loop employment system built to change that.
It serves three sides: **candidates** get AI-matched to jobs with transparent
skill-gap reports, **employers** get explained rankings so the best-fit candidate
wins regardless of connections, and **universities** get curriculum gap dashboards
showing where graduates fall short *(roadmap)*.
"""
)

st.markdown("### What this demo shows")
st.markdown(
    """
- **Candidate flow** — select a profile, see top-5 job matches with match scores, skill gap analysis, and actionable recommendations.
- **Employer flow** — pick a job posting, see ranked candidates with AI-generated explanations for each match.
- **Dashboard** — explore which skills are most demanded across the Jordanian labor market.
"""
)

st.info("Use the sidebar to navigate between pages.")
st.caption("HU AI Employability Hackathon 2026 — prototype")
