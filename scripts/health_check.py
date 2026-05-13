"""Check that the TriLink project has everything needed for the demo.

Run from the project root:
    python scripts/health_check.py

Exit code 0 = all checks pass.
Exit code 1 = at least one FAIL (critical item missing).
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

# Load .env so GEMINI_API_KEY is available for the key-presence check.
from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

from core.config import CACHE_DIR, CHROMA_DIR, JOBS_PATH, RAW_CVS_DIR, SHOWCASE_PATH


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
_PASS = "PASS"
_WARN = "WARN"
_FAIL = "FAIL"

_overall_ok = True


def _status(level: str, label: str, detail: str = "") -> None:
    global _overall_ok
    tag = f"[{level}]"
    msg = f"{tag:<7} {label}"
    if detail:
        msg += f"  ({detail})"
    print(msg)
    if level == _FAIL:
        _overall_ok = False


def check_file(path: Path, label: str, critical: bool = True) -> bool:
    if path.exists():
        _status(_PASS, label)
        return True
    level = _FAIL if critical else _WARN
    _status(level, label, f"missing: {path}")
    return False


def check_dir(path: Path, label: str, critical: bool = True) -> bool:
    if path.is_dir():
        _status(_PASS, label)
        return True
    level = _FAIL if critical else _WARN
    _status(level, label, f"missing: {path}")
    return False


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------
def main() -> None:
    print("=" * 60)
    print("TriLink health check")
    print("=" * 60)

    # --- Data files ---
    jobs_ok = check_file(JOBS_PATH, "jobs.json")
    if jobs_ok:
        try:
            jobs = json.loads(JOBS_PATH.read_text(encoding="utf-8"))
            count = len(jobs)
            level = _PASS if count > 0 else _FAIL
            _status(level, "jobs.json count", f"{count} job(s)")
        except Exception as exc:
            _status(_FAIL, "jobs.json readable", str(exc))

    cvs_ok = check_dir(RAW_CVS_DIR, "raw CV directory")
    if cvs_ok:
        cv_files = list(RAW_CVS_DIR.glob("*.json"))
        level = _PASS if cv_files else _WARN
        _status(level, "CV files", f"{len(cv_files)} file(s)")

    check_file(SHOWCASE_PATH, "showcase.json")
    if SHOWCASE_PATH.exists():
        try:
            manifest = json.loads(SHOWCASE_PATH.read_text(encoding="utf-8"))
            n_cvs = len(manifest.get("showcase_cvs", []))
            n_jobs = len(manifest.get("showcase_jobs", []))
            level_c = _PASS if n_cvs > 0 else _WARN
            level_j = _PASS if n_jobs > 0 else _WARN
            _status(level_c, "showcase CVs", f"{n_cvs} entry(ies)")
            _status(level_j, "showcase jobs", f"{n_jobs} entry(ies)")
        except Exception as exc:
            _status(_FAIL, "showcase.json readable", str(exc))

    # --- Cache ---
    cache_ok = check_dir(CACHE_DIR, "cache directory", critical=False)
    if cache_ok:
        cache_files = list(CACHE_DIR.glob("*.json"))
        level = _PASS if cache_files else _WARN
        _status(level, "cache files", f"{len(cache_files)} file(s)")
        if not cache_files:
            print("         Run: python scripts/batch_cache.py")

    # --- ChromaDB ---
    chroma_ok = check_dir(CHROMA_DIR, "ChromaDB directory", critical=False)
    if chroma_ok:
        try:
            from core import db
            jobs_count = db.count_jobs()
            cvs_count = db.count_cvs()
            level_j = _PASS if jobs_count > 0 else _WARN
            level_c = _PASS if cvs_count > 0 else _WARN
            _status(level_j, "ChromaDB jobs collection", f"{jobs_count} document(s)")
            _status(level_c, "ChromaDB CVs collection", f"{cvs_count} document(s)")
            if jobs_count == 0 or cvs_count == 0:
                print("         Run: python scripts/rebuild_chroma.py")
        except Exception as exc:
            _status(_WARN, "ChromaDB collections readable", str(exc))
    else:
        _status(_WARN, "ChromaDB directory missing", "Run: python scripts/rebuild_chroma.py")

    # --- API keys (presence only, never reveal values) ---
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    hf_token = os.getenv("HF_TOKEN", "").strip()

    level_g = _PASS if gemini_key else _WARN
    _status(level_g, "GEMINI_API_KEY", "present" if gemini_key else "missing — demo mode only")

    level_h = _PASS if hf_token else _WARN
    _status(level_h, "HF_TOKEN", "present" if hf_token else "not set (optional)")

    # --- Summary ---
    print("=" * 60)
    if _overall_ok:
        print("Result: ALL CHECKS PASSED — demo is ready.")
    else:
        print("Result: ONE OR MORE CHECKS FAILED — see FAIL lines above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
