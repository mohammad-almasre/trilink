"""Gemini-powered reranking, gap analysis, and caching on top of ChromaDB retrieval."""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from core import db
from core.config import (
    CACHE_DIR,
    DEFAULT_FINAL_TOP_K,
    DEFAULT_RETRIEVAL_TOP_K,
    GEMINI_MODEL,
    RAW_CVS_DIR,
    JOBS_PATH,
)
from core.prompts import CV_TO_JOBS_PROMPT, JOB_TO_CVS_PROMPT

_genai_client = None
_genai_client_key: str = ""

# Error substrings that indicate a transient server-side failure worth retrying.
_RETRYABLE_KEYWORDS = (
    "503", "502", "500", "429",
    "unavailable", "overloaded", "resource_exhausted",
    "internal server", "try again", "deadline exceeded",
    "service unavailable", "timeout",
)


def _is_retryable(exc: Exception) -> bool:
    msg = str(exc).lower()
    return any(kw in msg for kw in _RETRYABLE_KEYWORDS)


def _get_client():
    """Lazy-init (or re-init if key changed) the Gemini client."""
    global _genai_client, _genai_client_key
    current_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not current_key:
        raise RuntimeError("GEMINI_API_KEY not set — cannot make live Gemini calls")
    if _genai_client is None or _genai_client_key != current_key:
        from google import genai
        _genai_client = genai.Client(api_key=current_key)
        _genai_client_key = current_key
    return _genai_client


def _cache_path(prefix: str, item_id: str) -> Path:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    safe_id = str(item_id).replace("/", "_").replace("\\", "_")
    return CACHE_DIR / f"{prefix}_{safe_id}.json"


def _call_gemini(prompt: str) -> dict | list:
    """Call Gemini with JSON output.  Retries up to 3 times on transient errors."""
    from google.genai import types

    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        temperature=0.3,
    )

    last_text = ""
    for attempt in range(3):
        try:
            client = _get_client()
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=config,
            )
            last_text = response.text or ""
            try:
                return json.loads(last_text)
            except json.JSONDecodeError:
                # Malformed JSON — count as an attempt and retry.
                if attempt < 2:
                    continue
                raise RuntimeError(
                    f"Gemini returned malformed JSON after {attempt + 1} attempts. "
                    f"Last response: {last_text[:500]}"
                )
        except RuntimeError:
            raise
        except Exception as exc:
            if _is_retryable(exc) and attempt < 2:
                wait = 2 ** attempt   # 1 s, then 2 s
                time.sleep(wait)
                continue
            raise RuntimeError(
                "Gemini is temporarily overloaded. Please wait a moment and try again."
            ) from exc

    raise RuntimeError("Gemini is temporarily overloaded. Please wait a moment and try again.")


def _write_cache(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _read_cache(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Cache file not found: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _normalize_llm_list(raw: dict | list) -> list[dict]:
    if isinstance(raw, dict) and "results" in raw:
        raw = raw["results"]
    if isinstance(raw, list):
        return [item for item in raw if isinstance(item, dict)]
    if isinstance(raw, dict):
        return [raw]
    return []


def match_cv_to_jobs(
    cv_text: str,
    cv_id: str,
    use_cache: bool = False,
    retrieval_top_k: int = DEFAULT_RETRIEVAL_TOP_K,
    final_top_k: int = DEFAULT_FINAL_TOP_K,
) -> dict:
    """Match a CV against jobs: ChromaDB shortlist → Gemini rerank."""
    cache = _cache_path("match_cv", cv_id)

    if use_cache:
        data = _read_cache(cache)
        data["from_cache"] = True
        return data

    hits = db.query_jobs_by_cv(cv_text, top_k=retrieval_top_k)
    if not hits:
        raise RuntimeError(
            "Jobs collection is empty or missing. "
            "Run: python scripts/rebuild_chroma.py"
        )

    hit_map = {h["id"]: h for h in hits}
    candidates_text = ""
    for idx, hit in enumerate(hits, 1):
        meta = hit["metadata"]
        desc = (hit.get("document") or "")[:500]
        candidates_text += (
            f"{idx}. job_id={hit['id']} | title={meta.get('title', '')} "
            f"| company={meta.get('company', '')} | location={meta.get('location', '')} "
            f"| seniority={meta.get('seniority_level', '')}\n"
            f"   {desc}\n\n"
        )

    prompt = CV_TO_JOBS_PROMPT.format(
        cv_text=cv_text[:3000],
        candidates=candidates_text,
    )

    raw = _call_gemini(prompt)
    retrieved_ids = set(hit_map.keys())
    results = []
    for item in _normalize_llm_list(raw)[:final_top_k]:
        job_id = str(item.get("job_id", "")).strip()
        if job_id not in retrieved_ids:
            # Gemini returned a job not in our retrieved set — discard.
            continue
        source = hit_map[job_id]
        meta = source.get("metadata", {})
        results.append(
            {
                "job_id": job_id,
                # Always prefer stored metadata over LLM text to prevent hallucination.
                "title": meta.get("title") or item.get("title", ""),
                "company": meta.get("company") or item.get("company", ""),
                "location": meta.get("location") or item.get("location", ""),
                "score": min(max(float(item.get("score", 0)), 0.0), 1.0),
                "explanation": item.get("explanation", ""),
                "missing_skills": item.get("missing_skills", []),
                "recommendations": item.get("recommendations", []),
            }
        )

    output = {"from_cache": False, "cv_id": cv_id, "results": results}
    _write_cache(cache, output)
    return output


def match_job_to_cvs(
    job_text: str,
    job_id: str,
    use_cache: bool = False,
    retrieval_top_k: int = DEFAULT_RETRIEVAL_TOP_K,
    final_top_k: int = DEFAULT_FINAL_TOP_K,
) -> dict:
    """Match a job against CVs: ChromaDB shortlist → Gemini rerank."""
    cache = _cache_path("match_job", job_id)

    if use_cache:
        data = _read_cache(cache)
        data["from_cache"] = True
        return data

    hits = db.query_cvs_by_job(job_text, top_k=retrieval_top_k)
    if not hits:
        raise RuntimeError(
            "CVs collection is empty or missing. "
            "Run: python scripts/rebuild_chroma.py"
        )

    hit_map = {h["id"]: h for h in hits}
    candidates_text = ""
    for idx, hit in enumerate(hits, 1):
        meta = hit["metadata"]
        doc = (hit.get("document") or "")[:500]
        candidates_text += (
            f"{idx}. cv_id={hit['id']} | name={meta.get('name', '')} "
            f"| sector={meta.get('sector', '')} | level={meta.get('seniority_level', '')}\n"
            f"   {doc}\n\n"
        )

    prompt = JOB_TO_CVS_PROMPT.format(
        job_text=job_text[:3000],
        candidates=candidates_text,
    )

    raw = _call_gemini(prompt)
    retrieved_ids = set(hit_map.keys())
    results = []
    for item in _normalize_llm_list(raw)[:final_top_k]:
        cv_id = str(item.get("cv_id", "")).strip()
        if cv_id not in retrieved_ids:
            # Gemini returned a candidate not in our retrieved set — discard.
            continue
        source = hit_map[cv_id]
        meta = source.get("metadata", {})
        results.append(
            {
                "cv_id": cv_id,
                "name": meta.get("name") or item.get("name", ""),
                "sector": meta.get("sector") or item.get("sector", ""),
                "seniority_level": meta.get("seniority_level") or item.get("seniority_level", ""),
                "score": min(max(float(item.get("score", 0)), 0.0), 1.0),
                "explanation": item.get("explanation", ""),
                "strengths": item.get("strengths", []),
                "concerns": item.get("concerns", []),
                "interview_questions": item.get("interview_questions", []),
            }
        )

    output = {"from_cache": False, "job_id": job_id, "results": results}
    _write_cache(cache, output)
    return output


if __name__ == "__main__":
    from core import cv_parser, job_parser

    cv_files = sorted(RAW_CVS_DIR.glob("*.json"))
    if cv_files:
        first_cv = json.loads(cv_files[0].read_text(encoding="utf-8"))
        cv_id, cv_text, _ = cv_parser.parse_cv(first_cv, cv_files[0].stem)
        print(f"=== CV -> Jobs live for {cv_id} ===")
        print(match_cv_to_jobs(cv_text, cv_id, use_cache=False))

    if JOBS_PATH.exists():
        jobs = json.loads(JOBS_PATH.read_text(encoding="utf-8"))
        job_id, job_text, _ = job_parser.parse_job(jobs[0], 0)
        print(f"=== Job -> CVs live for {job_id} ===")
        print(match_job_to_cvs(job_text, job_id, use_cache=False))
