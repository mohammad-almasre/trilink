"""Employer matching page."""

from __future__ import annotations

import json
import os
import traceback

import streamlit as st
from dotenv import load_dotenv

from core import job_parser, matcher
from core.config import ENV_PATH, JOBS_PATH, SHOWCASE_PATH

st.set_page_config(
    page_title="TriLink | Employer",
    page_icon="🇯🇴",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Reload .env on every page render so key changes don't require a server restart.
load_dotenv(ENV_PATH, override=True)
_live_key = os.getenv("GEMINI_API_KEY", "").strip()

st.header("Employer Dashboard")
st.caption("Find your best-matched candidates with explainable AI ranking.")


@st.cache_data
def load_manifest() -> dict:
    if not SHOWCASE_PATH.exists():
        return {"showcase_cvs": [], "showcase_jobs": []}
    return json.loads(SHOWCASE_PATH.read_text(encoding="utf-8"))


@st.cache_data
def load_jobs() -> list[dict]:
    if not JOBS_PATH.exists():
        return []
    return json.loads(JOBS_PATH.read_text(encoding="utf-8"))


def render_job_details(job_dict: dict) -> None:
    with st.expander("Job details", expanded=False):
        st.markdown(f"**Title:** {job_dict.get('title', '')}")
        st.markdown(f"**Company:** {job_dict.get('company', '')}")
        st.markdown(f"**Location:** {job_dict.get('location', '')}")
        st.markdown(f"**Sector:** {job_dict.get('sector', '')}")
        st.markdown(f"**Seniority:** {job_dict.get('seniority_level', '')}")
        st.markdown(f"**Career level:** {job_dict.get('career_level', '')}")
        desc = job_dict.get("description", "")
        if desc:
            st.markdown("**Description:**")
            st.markdown(desc)


def render_candidate_card(match: dict) -> None:
    with st.container(border=True):
        st.markdown(f"**{match.get('name', '')}**")
        st.caption(f"{match.get('sector', '')} • {match.get('seniority_level', '')}")

        score = min(max(float(match.get("score", 0)), 0.0), 1.0)
        st.progress(score, text=f"Match score: {score:.2f}")

        explanation = match.get("explanation", "")
        if explanation:
            st.markdown("**Why this candidate**")
            st.markdown(explanation)

        strengths = match.get("strengths", [])
        if strengths:
            st.markdown("**Strengths**")
            st.markdown("\n".join(f"- {s}" for s in strengths))

        concerns = match.get("concerns", [])
        if concerns:
            st.markdown("**Potential concerns**")
            st.markdown("\n".join(f"- {c}" for c in concerns))

        questions = match.get("interview_questions", [])
        if questions:
            st.markdown("**Suggested interview questions**")
            st.markdown("\n".join(f"- {q}" for q in questions))


def find_job_by_id(jobs: list[dict], target_job_id: str) -> tuple[int, dict] | None:
    for idx, job in enumerate(jobs):
        job_id, _, _ = job_parser.parse_job(job, idx)
        if job_id == target_job_id:
            return idx, job
    return None


# ---------------------------------------------------------------------------
# Sidebar: mode toggle
# ---------------------------------------------------------------------------
mode = st.sidebar.radio("Matching mode", ["Demo cache", "Live Gemini"], index=0)
use_cache = mode == "Demo cache"

if not use_cache and not _live_key:
    st.sidebar.warning(
        "Live Gemini requires GEMINI_API_KEY in `.env`."
    )

# ---------------------------------------------------------------------------
# Job selector
# ---------------------------------------------------------------------------
manifest = load_manifest()
job_options = manifest.get("showcase_jobs", [])

if not job_options:
    st.error("No showcase jobs found in data/showcase.json.")
    st.info("Run `python scripts/batch_cache.py` to generate the demo manifest.")
    st.stop()

selected_idx = st.selectbox(
    "Select a job posting",
    range(len(job_options)),
    format_func=lambda i: job_options[i]["label"],
)
chosen = job_options[selected_idx]
target_job_id = chosen["job_id"]

jobs_all = load_jobs()
if not jobs_all:
    st.error("No jobs found in data/processed/jobs.json.")
    st.stop()

found = find_job_by_id(jobs_all, target_job_id)
if found is None:
    st.error(f"Job `{target_job_id}` not found in jobs.json.")
    st.stop()

job_idx, job_dict = found
job_id, job_text, _ = job_parser.parse_job(job_dict, job_idx)
render_job_details(job_dict)

# ---------------------------------------------------------------------------
# Run matching
# ---------------------------------------------------------------------------
if not use_cache and not _live_key:
    st.error(
        "Live Gemini mode requires GEMINI_API_KEY in `.env`. "
        "Switch to **Demo cache** in the sidebar, or add your key and reload."
    )
    st.stop()

try:
    with st.spinner("Loading candidate matches…"):
        result = matcher.match_job_to_cvs(job_text, job_id, use_cache=use_cache)
except FileNotFoundError:
    st.error(
        f"Pre-computed cache not found for `{job_id}`. "
        "Generate it with:"
    )
    st.code("python scripts/batch_cache.py")
    st.stop()
except RuntimeError as exc:
    msg = str(exc)
    if any(kw in msg.lower() for kw in ("collection is empty", "missing", "rebuild_chroma", "ingest")):
        st.error("ChromaDB index is missing or empty. Rebuild it with:")
        st.code("python scripts/rebuild_chroma.py")
    elif any(kw in msg.lower() for kw in ("overloaded", "temporarily", "try again")):
        st.error(msg)
    elif any(kw in msg.lower() for kw in ("api_key", "key not set", "gemini_api_key")):
        st.error(
            "Gemini API key is not configured. "
            "Check GEMINI_API_KEY in your `.env` file."
        )
    else:
        st.error("Matching failed. See details below.")
        with st.expander("Technical details"):
            st.text(msg)
    st.stop()
except Exception:
    st.error("An unexpected error occurred during matching.")
    with st.expander("Technical details"):
        st.text(traceback.format_exc())
    st.stop()

matches = result.get("results", [])
if not matches:
    st.warning("No candidate matches returned for this job.")
    st.stop()

for match in matches:
    render_candidate_card(match)

caption = "Cached demo result." if use_cache else "Live Gemini result."
st.caption(f"{caption} Set GEMINI_API_KEY in .env to switch to live mode.")
