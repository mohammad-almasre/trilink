"""Parse job dicts and bulk-ingest into ChromaDB."""

from __future__ import annotations

import json
import sys
from typing import Any

from core import db
from core.config import JOBS_PATH

EMBED_FIELDS = [
    ("title", "company", "{title} at {company}"),
    ("location", None, "Location: {location}"),
    (None, None, "Sector: {sector}  |  Seniority: {seniority_level}  |  Role family: {role_family}"),
    ("career_level", None, "Career level: {career_level}"),
    ("description", None, "{description}"),
]

META_KEYS = [
    "title", "company", "location", "career_level",
    "sector", "seniority_level", "role_family",
]


def _build_embed_text(job: dict[str, Any]) -> str:
    """Build embeddable text from a job dict, skipping lines with missing fields."""
    lines: list[str] = []

    title, company = job.get("title"), job.get("company")
    if title and company:
        lines.append(f"{title} at {company}")
    elif title:
        lines.append(title)

    if job.get("location"):
        lines.append(f"Location: {job['location']}")

    parts = []
    for key, label in [("sector", "Sector"), ("seniority_level", "Seniority"), ("role_family", "Role family")]:
        if job.get(key):
            parts.append(f"{label}: {job[key]}")
    if parts:
        lines.append("  |  ".join(parts))

    if job.get("career_level"):
        lines.append(f"Career level: {job['career_level']}")

    if job.get("description"):
        lines.append("")
        lines.append(job["description"])

    return "\n".join(lines).strip()


def parse_job(job: dict, idx: int) -> tuple[str, str, dict]:
    """Parse a single job dict into (id, embeddable_text, metadata)."""
    job_id = str(job.get("id", f"job_{idx:03d}"))
    text = _build_embed_text(job)
    metadata = {k: job.get(k, "") for k in META_KEYS}
    return job_id, text, metadata


def ingest_all_jobs(path: str | Path = JOBS_PATH, progress_every: int = 30) -> dict:
    """Read jobs.json and upsert all jobs into the ChromaDB jobs collection."""
    with open(path, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    ingested = 0
    skipped = 0
    errors: list[str] = []

    for idx, job in enumerate(jobs):
        try:
            job_id, text, metadata = parse_job(job, idx)
            if not text:
                skipped += 1
                print(f"SKIP job idx={idx}: empty embeddable text", file=sys.stderr)
                continue
            db.add_job(job_id, text, metadata)
            ingested += 1
            if progress_every and ingested % progress_every == 0:
                print(f"Ingested {ingested}/{len(jobs)}...")
        except Exception as e:
            skipped += 1
            msg = f"idx={idx} id={job.get('id','?')}: {e}"
            errors.append(msg)
            print(f"ERROR {msg}", file=sys.stderr)

    return {"ingested": ingested, "skipped": skipped, "errors": errors}


if __name__ == "__main__":
    with open(JOBS_PATH, "r", encoding="utf-8") as f:
        jobs = json.load(f)

    print(f"Keys on first job: {list(jobs[0].keys())}")

    job_id, text, meta = parse_job(jobs[0], 0)
    preview = text[:300] + ("..." if len(text) > 300 else "")
    print(f"\nPreview (first job, {len(text)} chars):\n{preview}")

    print(f"\n--- Ingesting {len(jobs)} jobs ---")
    result = ingest_all_jobs()
    err_summary = result["errors"] if result["errors"] else "none"
    print(f"\nIngested {result['ingested']}, skipped {result['skipped']}, errors: {err_summary}")
    print(f"db.count_jobs() = {db.count_jobs()}")

    print("\n--- Sanity check: query 'Python developer with machine learning experience' ---")
    hits = db.query_jobs_by_cv("Python developer with machine learning experience", top_k=3)
    for h in hits:
        print(f"  {h['metadata'].get('title','?')} @ {h['metadata'].get('company','?')}  (score={h['score']:.4f})")
