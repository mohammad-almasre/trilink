"""Rebuild the local ChromaDB index from scratch.

Run from the project root:
    python scripts/rebuild_chroma.py

This script is safe to re-run (idempotent): it deletes the existing Chroma
directory, recreates it, and re-ingests all jobs and CVs.

After it completes, restart the Streamlit app so it picks up the new index.
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from core.config import CHROMA_DIR, JOBS_PATH, RAW_CVS_DIR
from core import db
from core.cv_parser import ingest_all_cvs
from core.job_parser import ingest_all_jobs


def main() -> None:
    # Verify source data exists before touching the index.
    if not JOBS_PATH.exists():
        print(f"ERROR: jobs.json not found at {JOBS_PATH}", file=sys.stderr)
        sys.exit(1)

    if not RAW_CVS_DIR.is_dir():
        print(f"ERROR: CV directory not found at {RAW_CVS_DIR}", file=sys.stderr)
        sys.exit(1)

    # Reset the cached db client before deleting the directory so the next
    # get_client() call opens a fresh connection to the new directory.
    db.reset_client()

    if CHROMA_DIR.exists():
        print(f"Removing existing Chroma directory: {CHROMA_DIR}")
        shutil.rmtree(CHROMA_DIR)

    CHROMA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"Created new Chroma directory: {CHROMA_DIR}")

    print("\nIngesting jobs…")
    jobs_result = ingest_all_jobs(JOBS_PATH)
    print(
        f"  ingested={jobs_result['ingested']}, "
        f"skipped={jobs_result['skipped']}, "
        f"errors={len(jobs_result['errors'])}"
    )
    if jobs_result["errors"]:
        for err in jobs_result["errors"][:10]:
            print(f"  ! {err}", file=sys.stderr)

    print("\nIngesting CVs…")
    cvs_result = ingest_all_cvs(RAW_CVS_DIR)
    print(
        f"  ingested={cvs_result['ingested']}, "
        f"skipped={cvs_result['skipped']}, "
        f"errors={len(cvs_result['errors'])}"
    )
    if cvs_result["errors"]:
        for err in cvs_result["errors"][:10]:
            print(f"  ! {err}", file=sys.stderr)

    # Confirm final collection counts.
    jobs_count = db.count_jobs()
    cvs_count = db.count_cvs()
    print(f"\nFinal ChromaDB counts: jobs={jobs_count}, CVs={cvs_count}")

    if jobs_count == 0 or cvs_count == 0:
        print("WARNING: one or more collections are empty.", file=sys.stderr)
        sys.exit(1)

    print("\nChroma rebuild complete. Restart the Streamlit app to use the new index.")


if __name__ == "__main__":
    main()
