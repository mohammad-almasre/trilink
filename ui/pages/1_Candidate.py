"""Candidate matching page."""

from __future__ import annotations

import json
import os
import re
import traceback
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

from core import cv_parser, matcher
from core.config import ENV_PATH, RAW_CVS_DIR, SHOWCASE_PATH

st.set_page_config(
    page_title="TriLink | Candidate",
    page_icon="🇯🇴",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.header("Candidate Dashboard")
st.caption("Find your best job matches and discover what to improve.")


@st.cache_data
def load_manifest() -> dict:
    if not SHOWCASE_PATH.exists():
        return {"showcase_cvs": [], "showcase_jobs": []}
    return json.loads(SHOWCASE_PATH.read_text(encoding="utf-8"))


def render_candidate_profile(cv_dict: dict) -> None:
    pi = cv_dict.get("personal_info", {})
    with st.expander("Candidate profile", expanded=False):
        st.markdown(f"**Name:** {pi.get('name', '')}")
        st.markdown(f"**Sector:** {cv_dict.get('sector', '')}")
        st.markdown(f"**Seniority:** {cv_dict.get('seniority_level', '')}")
        st.markdown(f"**Location:** {pi.get('location', '')}")
        summary = cv_dict.get("summary", "")
        if summary:
            display = summary[:400] + "..." if len(summary) > 400 else summary
            st.markdown(f"**Summary:** {display}")


def render_match_card(match: dict) -> None:
    with st.container(border=True):
        st.markdown(f"**{match.get('title', '')}**")
        st.markdown(f"{match.get('company', '')} — {match.get('location', '')}")

        score = min(max(float(match.get("score", 0)), 0.0), 1.0)
        st.progress(score, text=f"Match score: {score:.2f}")

        explanation = match.get("explanation", "")
        if explanation:
            st.markdown("**Why this match**")
            st.markdown(explanation)

        missing = match.get("missing_skills", [])
        if missing:
            st.markdown("**Skills to develop**")
            st.markdown("\n".join(f"- {skill}" for skill in missing))

        recs = match.get("recommendations", [])
        if recs:
            st.markdown("**Recommended next steps**")
            st.markdown("\n".join(f"- {rec}" for rec in recs))


def read_cv_bytes(file_bytes: bytes, filename: str) -> str:
    """Extract plain text from uploaded CV bytes (PDF or TXT)."""
    suffix = Path(filename).suffix.lower()

    if suffix == ".txt":
        return file_bytes.decode("utf-8", errors="ignore")

    if suffix == ".pdf":
        import io
        import pdfplumber

        text_parts: list[str] = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                text_parts.append(page.extract_text() or "")
        return "\n".join(text_parts).strip()

    raise ValueError(f"Unsupported file type '{suffix}'. Upload a PDF or TXT file.")


# ---------------------------------------------------------------------------
# Mode selector
# ---------------------------------------------------------------------------
mode = st.radio(
    "Choose a mode",
    ["Try a sample candidate profile", "Upload your own CV"],
    index=0,
    horizontal=True,
)

# ===========================================================================
# SAMPLE MODE
# ===========================================================================
if mode == "Try a sample candidate profile":
    manifest = load_manifest()
    cv_options = manifest.get("showcase_cvs", [])

    if not cv_options:
        st.error("No showcase CVs found in data/showcase.json.")
        st.info("Run `python scripts/batch_cache.py` to generate the demo manifest.")
        st.stop()

    selected_idx = st.selectbox(
        "Select a candidate profile",
        range(len(cv_options)),
        format_func=lambda i: cv_options[i]["label"],
    )

    chosen = cv_options[selected_idx]
    cv_path = RAW_CVS_DIR / chosen["filename"]

    if not cv_path.exists():
        st.error(f"CV file not found: {cv_path}")
        st.stop()

    cv_dict = json.loads(cv_path.read_text(encoding="utf-8"))
    render_candidate_profile(cv_dict)

    file_id = chosen["filename"].replace(".json", "")
    cv_id, cv_text, _ = cv_parser.parse_cv(cv_dict, file_id)

    try:
        result = matcher.match_cv_to_jobs(cv_text, cv_id, use_cache=True)
    except FileNotFoundError:
        st.error(
            f"Pre-computed cache not found for `{cv_id}`. "
            "Run the following command to generate demo results:"
        )
        st.code("python scripts/batch_cache.py")
        st.stop()

    matches = result.get("results", [])
    if not matches:
        st.warning("No matches in the cached result for this candidate.")
        st.stop()

    for match in matches:
        render_match_card(match)

    st.caption("Cached demo result. Set GEMINI_API_KEY in .env for live matching.")


# ===========================================================================
# UPLOAD MODE
# ===========================================================================
else:
    # Reload .env on every rerun so a freshly created .env is picked up
    # without restarting the Streamlit server.
    load_dotenv(ENV_PATH, override=True)
    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if gemini_api_key:
        st.success("Gemini API key detected. Live matching is available.")
    else:
        st.warning(
            "Gemini API key not found. "
            "Create `.env` in the project root with your key to enable live matching."
        )
        with st.expander("Expected .env location and format"):
            st.code(
                f"# File: {ENV_PATH}\n\nGEMINI_API_KEY=your_key_here\nHF_TOKEN=optional",
                language="text",
            )

    uploaded_file = st.file_uploader("Upload your CV (PDF or TXT)", type=["pdf", "txt"])

    if uploaded_file is not None:
        # Read bytes once; reuse for both preview and live matching.
        file_bytes = uploaded_file.getvalue()
        file_key = f"{uploaded_file.name}_{len(file_bytes)}"

        # Cache extracted text in session state to avoid re-reading on every rerun.
        if st.session_state.get("_cv_file_key") != file_key:
            try:
                cv_text_extracted = read_cv_bytes(file_bytes, uploaded_file.name)
            except ValueError as exc:
                cv_text_extracted = ""
                st.error(str(exc))
            st.session_state["_cv_file_key"] = file_key
            st.session_state["_cv_text"] = cv_text_extracted
        else:
            cv_text_extracted = st.session_state.get("_cv_text", "")

        # Show extraction result.
        if not cv_text_extracted.strip():
            st.error(
                "Could not extract text from this file. "
                "If it is a PDF it may be scanned / image-only. "
                "OCR is not currently supported — try a text-based PDF or a TXT file."
            )
        else:
            with st.expander(
                "Extracted CV text preview (first 1 000 characters)", expanded=False
            ):
                st.text(cv_text_extracted[:1000])

        run_btn = st.button(
            "Run live matching",
            disabled=not bool(cv_text_extracted.strip()),
        )

        if run_btn:
            if not gemini_api_key:
                st.error(
                    "Cannot run live matching: GEMINI_API_KEY is missing. "
                    "Add it to `.env` in the project root and reload the page."
                )
                st.stop()

            # Sanitize filename to a safe cv_id (no path traversal, no special chars).
            safe_stem = re.sub(r"[^\w\-]", "_", Path(uploaded_file.name).stem)[:50]
            cv_id = f"uploaded_{safe_stem}"

            with st.spinner(
                "Matching your CV against real jobs — this may take 30–60 seconds on first run…"
            ):
                try:
                    result = matcher.match_cv_to_jobs(
                        cv_text_extracted, cv_id, use_cache=False
                    )
                    matches = result.get("results", [])

                    if not matches:
                        st.warning(
                            "No job matches were returned. "
                            "The ChromaDB index may be empty or missing."
                        )
                        st.code("python scripts/rebuild_chroma.py")
                    else:
                        st.success(f"Found {len(matches)} matching job(s).")
                        for match in matches:
                            render_match_card(match)

                except RuntimeError as exc:
                    msg = str(exc)
                    if any(
                        kw in msg.lower()
                        for kw in ("collection is empty", "missing", "rebuild_chroma", "ingest")
                    ):
                        st.error(
                            "ChromaDB index is missing or empty. Rebuild it with:"
                        )
                        st.code("python scripts/rebuild_chroma.py")
                    elif any(
                        kw in msg.lower()
                        for kw in ("overloaded", "temporarily", "try again")
                    ):
                        st.error(msg)
                    elif any(
                        kw in msg.lower()
                        for kw in ("api_key", "key not set", "gemini_api_key")
                    ):
                        st.error(
                            "Gemini API key is not configured. "
                            "Check GEMINI_API_KEY in your `.env` file."
                        )
                    else:
                        st.error("Live matching failed. See details below.")
                        with st.expander("Technical details"):
                            st.text(msg)

                except Exception:
                    st.error("An unexpected error occurred during matching.")
                    with st.expander("Technical details"):
                        st.text(traceback.format_exc())

    else:
        # No file yet — show disabled button so the UI is consistent.
        st.button("Run live matching", disabled=True)
