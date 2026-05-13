"""Pre-compute Gemini match results for showcase CVs and jobs."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import dotenv
dotenv.load_dotenv(PROJECT_ROOT / ".env")

from core import cv_parser, job_parser, matcher


def _load_companies() -> set[str]:
    """Return set of named Jordanian company names from companies.json."""
    path = PROJECT_ROOT / "data" / "processed" / "companies.json"
    return {c["name_en"] for c in json.loads(path.read_text(encoding="utf-8"))}


def _select_cvs() -> list[dict]:
    """Select 5 showcase CVs per the deterministic rules."""
    cv_dir = PROJECT_ROOT / "data" / "raw" / "cvs"
    files = sorted(cv_dir.glob("*.json"))

    groups: dict[tuple[str, str], list[tuple[str, dict]]] = {}
    for f in files:
        cv = json.loads(f.read_text(encoding="utf-8"))
        key = (cv.get("sector", ""), cv.get("seniority_level", ""))
        groups.setdefault(key, []).append((f.stem, cv))

    selected: list[dict] = []

    # 2 from (tech, entry)
    for stem, cv in groups.get(("tech", "entry"), [])[:2]:
        selected.append({"stem": stem, "cv": cv})

    # 1 from (tech, junior)
    for stem, cv in groups.get(("tech", "junior"), [])[:1]:
        selected.append({"stem": stem, "cv": cv})

    # 1 from (tech, mid)
    for stem, cv in groups.get(("tech", "mid"), [])[:1]:
        selected.append({"stem": stem, "cv": cv})

    # 1 from (business_finance, *) — highest seniority available
    for level in ("mid", "junior", "entry"):
        bucket = groups.get(("business_finance", level), [])
        if bucket:
            stem, cv = bucket[0]
            selected.append({"stem": stem, "cv": cv})
            break

    if not selected:
        print("WARNING: no CVs matched any selection bucket", file=sys.stderr)

    return selected


def _select_jobs(companies: set[str]) -> list[dict]:
    """Select 5 showcase jobs per the deterministic rules."""
    path = PROJECT_ROOT / "data" / "processed" / "jobs.json"
    jobs = json.loads(path.read_text(encoding="utf-8"))

    groups: dict[tuple[str, str], list[tuple[int, dict]]] = {}
    for idx, j in enumerate(jobs):
        key = (j.get("sector", ""), j.get("seniority_level", ""))
        groups.setdefault(key, []).append((idx, j))

    def pick(buckets: list[tuple[str, str]], count: int) -> list[dict]:
        """Pick `count` jobs from merged buckets, preferring named companies."""
        pool: list[tuple[int, dict]] = []
        for b in buckets:
            pool.extend(groups.get(b, []))
        if not pool:
            labels = [f"({s}, {l})" for s, l in buckets]
            print(f"WARNING: no jobs in buckets {labels}, skipping", file=sys.stderr)
            return []
        named = [(idx, j) for idx, j in pool if j.get("company", "") in companies]
        fallback = pool
        source = named if len(named) >= count else fallback
        result = []
        for idx, j in source[:count]:
            result.append({"idx": idx, "job": j})
        return result

    selected: list[dict] = []
    selected.extend(pick([("tech", "entry"), ("tech", "junior")], 2))
    selected.extend(pick([("tech", "mid")], 1))
    selected.extend(pick([("business_finance", "entry"), ("business_finance", "junior")], 1))
    selected.extend(pick([("business_finance", "mid")], 1))

    return selected


def _cache_exists(prefix: str, item_id: str) -> bool:
    """Check if a cache file already exists."""
    return matcher._cache_path(prefix, item_id).exists()


def main() -> None:
    parser = argparse.ArgumentParser(description="Batch-cache showcase matches")
    parser.add_argument("--force", action="store_true", help="Re-run even if cache exists")
    args = parser.parse_args()

    companies = _load_companies()
    cv_picks = _select_cvs()
    job_picks = _select_jobs(companies)

    print(f"Selected {len(cv_picks)} CVs, {len(job_picks)} jobs\n")

    # --- Cache CVs ---
    cv_manifest: list[dict] = []
    for entry in cv_picks:
        stem, cv = entry["stem"], entry["cv"]
        cv_id, cv_text, cv_meta = cv_parser.parse_cv(cv, stem)

        pi = cv.get("personal_info", {})
        name = pi.get("name", "")
        sector = cv.get("sector", "")
        seniority = cv.get("seniority_level", "")
        exp = cv.get("experience", [])
        title = exp[0].get("title", "") if exp and isinstance(exp[0], dict) else ""
        label = f"{name} -- {title} ({sector}, {seniority})"

        cv_manifest.append({
            "cv_id": cv_id,
            "filename": stem + ".json",
            "label": label,
            "name": name,
            "sector": sector,
            "seniority_level": seniority,
        })

        if not args.force and _cache_exists("match_cv", cv_id):
            print(f"  already cached: {cv_id}")
            result = matcher.match_cv_to_jobs(cv_text, cv_id, use_cache=True)
        else:
            print(f"  caching CV {cv_id} ...")
            result = matcher.match_cv_to_jobs(cv_text, cv_id, use_cache=False)

        top = result["results"][0] if result["results"] else {}
        t = top.get("title", "?")
        c = top.get("company", "?")
        s = top.get("score", 0)
        print(f"  CV {cv_id} -> top: {t} @ {c} (score={s:.2f})")

    print()

    # --- Cache Jobs ---
    job_manifest: list[dict] = []
    for entry in job_picks:
        idx, job = entry["idx"], entry["job"]
        job_id, job_text, job_meta = job_parser.parse_job(job, idx)

        title = job.get("title", "")
        company = job.get("company", "")
        sector = job.get("sector", "")
        seniority = job.get("seniority_level", "")
        label = f"{title} @ {company} ({sector}, {seniority})"

        job_manifest.append({
            "job_id": job_id,
            "label": label,
            "title": title,
            "company": company,
            "sector": sector,
            "seniority_level": seniority,
        })

        if not args.force and _cache_exists("match_job", job_id):
            print(f"  already cached: {job_id}")
            result = matcher.match_job_to_cvs(job_text, job_id, use_cache=True)
        else:
            print(f"  caching Job {job_id} ...")
            result = matcher.match_job_to_cvs(job_text, job_id, use_cache=False)

        top = result["results"][0] if result["results"] else {}
        n = top.get("name", "?")
        sec = top.get("sector", "?")
        s = top.get("score", 0)
        print(f"  Job {job_id} -> top: {n} ({sec}, score={s:.2f})")

    # --- Write manifest ---
    manifest = {"showcase_cvs": cv_manifest, "showcase_jobs": job_manifest}
    manifest_path = PROJECT_ROOT / "data" / "showcase.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"\n--- Manifest ({manifest_path}) ---")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))

    # --- Sanity check ---
    print("\n--- Sanity check (cache round-trip) ---")
    if cv_manifest:
        sc = cv_manifest[0]
        cv = json.loads((PROJECT_ROOT / "data" / "raw" / "cvs" / sc["filename"]).read_text(encoding="utf-8"))
        _, cv_text, _ = cv_parser.parse_cv(cv, sc["filename"].replace(".json", ""))
        r = matcher.match_cv_to_jobs(cv_text, sc["cv_id"], use_cache=True)
        assert r["from_cache"], "CV cache read failed"
        assert len(r["results"]) > 0, "CV cache results empty"
        print(f"  CV {sc['cv_id']}: from_cache={r['from_cache']}, results={len(r['results'])}")

    if job_manifest:
        sj = job_manifest[0]
        jobs_all = json.loads((PROJECT_ROOT / "data" / "processed" / "jobs.json").read_text(encoding="utf-8"))
        job_dict = next(j for j in jobs_all if str(j.get("id", "")) == sj["job_id"])
        _, job_text, _ = job_parser.parse_job(job_dict, 0)
        r = matcher.match_job_to_cvs(job_text, sj["job_id"], use_cache=True)
        assert r["from_cache"], "Job cache read failed"
        assert len(r["results"]) > 0, "Job cache results empty"
        print(f"  Job {sj['job_id']}: from_cache={r['from_cache']}, results={len(r['results'])}")

    # --- Final summary ---
    cache_dir = PROJECT_ROOT / "data" / "cache"
    cache_count = len(list(cache_dir.glob("*.json"))) if cache_dir.exists() else 0
    cv_count = len(cv_manifest)
    job_count = len(job_manifest)
    print(f"\nBATCH CACHE READY -- cvs={cv_count}, jobs={job_count}, manifest written to data/showcase.json, cache files={cache_count}")


if __name__ == "__main__":
    main()
