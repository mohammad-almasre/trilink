"""Parse CV dicts and bulk-ingest into ChromaDB."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from core import db
from core.config import RAW_CVS_DIR

META_KEYS = ["name", "sector", "seniority_level", "location", "source", "filename"]


def _flatten_skills(skills: dict[str, Any]) -> str:
    """Join all skill sub-lists into one semicolon-separated string."""
    parts: list[str] = []
    for key in ("programming_languages", "frameworks", "tools", "soft_skills"):
        items = skills.get(key) or []
        if isinstance(items, list):
            parts.extend(str(s) for s in items if s)
        elif isinstance(items, str) and items:
            parts.append(items)
    return "; ".join(parts)


def _flatten_experience(experience: list | str) -> str:
    """Flatten experience entries into readable lines."""
    if isinstance(experience, str):
        return experience
    lines: list[str] = []
    for exp in experience:
        if isinstance(exp, dict):
            title = exp.get("title", "")
            company = exp.get("company", "")
            duration = exp.get("duration", "")
            line = f"{title} at {company}" if company else title
            if duration:
                line += f" ({duration})"
            lines.append(line)
        elif isinstance(exp, str):
            lines.append(exp)
    return "\n".join(lines)


def _flatten_education(education: list | str) -> str:
    """Flatten education entries into readable lines."""
    if isinstance(education, str):
        return education
    lines: list[str] = []
    for edu in education:
        if isinstance(edu, dict):
            deg = edu.get("degree", "")
            field = edu.get("field", "")
            inst = edu.get("institution", "")
            year = edu.get("graduation_year", "")
            label = f"{deg} in {field}" if field else deg
            line = f"{label} at {inst}" if inst else label
            if year:
                line += f" ({year})"
            lines.append(line)
        elif isinstance(edu, str):
            lines.append(edu)
    return "\n".join(lines)


def _build_embed_text(cv: dict[str, Any]) -> str:
    """Build embeddable text from a CV dict, skipping empty sections."""
    pi = cv.get("personal_info") or {}
    sections: list[str] = []

    name = pi.get("name", "")
    exp_list = cv.get("experience") or []
    role = exp_list[0].get("title", "") if exp_list and isinstance(exp_list[0], dict) else ""
    header = f"{name} — {role}" if role else name
    if header:
        sections.append(header)

    parts = []
    if cv.get("sector"):
        parts.append(f"Sector: {cv['sector']}")
    if cv.get("seniority_level"):
        parts.append(f"Level: {cv['seniority_level']}")
    if pi.get("location"):
        parts.append(f"Location: {pi['location']}")
    if parts:
        sections.append("  |  ".join(parts))

    skills_str = _flatten_skills(cv.get("skills") or {})
    if skills_str:
        sections.append(f"\nSkills:\n{skills_str}")

    exp_str = _flatten_experience(cv.get("experience") or [])
    if exp_str:
        sections.append(f"\nExperience:\n{exp_str}")

    edu_str = _flatten_education(cv.get("education") or [])
    if edu_str:
        sections.append(f"\nEducation:\n{edu_str}")

    return "\n".join(sections).strip()


def parse_cv(cv: dict, file_id: str) -> tuple[str, str, dict]:
    """Parse a single CV dict into (id, embeddable_text, metadata)."""
    cv_id = str(cv.get("id", file_id))
    text = _build_embed_text(cv)
    pi = cv.get("personal_info") or {}
    metadata = {
        "name": pi.get("name", ""),
        "sector": cv.get("sector", ""),
        "seniority_level": cv.get("seniority_level", ""),
        "location": pi.get("location", ""),
        "source": cv.get("source", ""),
        "filename": file_id + ".json",
    }
    return cv_id, text, metadata


def ingest_all_cvs(dir_path: str | Path = RAW_CVS_DIR, progress_every: int = 15) -> dict:
    """Read all CV JSON files from dir_path and upsert into the cvs collection."""
    files = sorted(Path(dir_path).glob("*.json"))
    ingested = 0
    skipped = 0
    errors: list[str] = []

    for fpath in files:
        try:
            cv = json.loads(fpath.read_text(encoding="utf-8"))
            file_id = fpath.stem
            cv_id, text, metadata = parse_cv(cv, file_id)
            if not text:
                skipped += 1
                print(f"SKIP {fpath.name}: empty text", file=sys.stderr)
                continue
            db.add_cv(cv_id, text, metadata)
            ingested += 1
            if progress_every and ingested % progress_every == 0:
                print(f"Ingested {ingested}/{len(files)}...")
        except Exception as e:
            skipped += 1
            msg = f"{fpath.name}: {e}"
            errors.append(msg)
            print(f"ERROR {msg}", file=sys.stderr)

    return {"ingested": ingested, "skipped": skipped, "errors": errors}


if __name__ == "__main__":
    files = sorted(RAW_CVS_DIR.glob("*.json"))
    first_cv = json.loads(files[0].read_text(encoding="utf-8"))
    print(f"Keys on first CV: {list(first_cv.keys())}")

    cv_id, text, meta = parse_cv(first_cv, files[0].stem)
    preview = text[:300] + ("..." if len(text) > 300 else "")
    print(f"\nPreview ({len(text)} chars):\n{preview}")

    print(f"\n--- Ingesting {len(files)} CVs ---")
    result = ingest_all_cvs()
    err_summary = result["errors"] if result["errors"] else "none"
    print(f"\nIngested {result['ingested']}, skipped {result['skipped']}, errors: {err_summary}")
    print(f"db.count_cvs() = {db.count_cvs()}")

    print("\n--- Sanity check ---")
    query = ("Hiring a junior Python developer with experience in data analysis "
             "and machine learning. Must know SQL and have built end-to-end ML projects.")
    hits = db.query_cvs_by_job(query, top_k=3)
    for h in hits:
        print(f"  {h['metadata'].get('name','?')} (sector={h['metadata'].get('sector','?')}, score={h['score']:.4f})")
