"""Central configuration and project paths for TriLink.

Keep filesystem paths, model names, and environment loading in one place so the
app can run from any working directory.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = PROJECT_ROOT / ".env"
load_dotenv(ENV_PATH)

DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
RAW_CVS_DIR = RAW_DIR / "cvs"
PROCESSED_DIR = DATA_DIR / "processed"
CACHE_DIR = DATA_DIR / "cache"
CHROMA_DIR = DATA_DIR / "chroma"
SHOWCASE_PATH = DATA_DIR / "showcase.json"
JOBS_PATH = PROCESSED_DIR / "jobs.json"
COMPANIES_PATH = PROCESSED_DIR / "companies.json"

EMBED_MODEL_NAME = os.getenv(
    "EMBED_MODEL_NAME",
    "paraphrase-multilingual-MiniLM-L12-v2",
)
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

DEFAULT_RETRIEVAL_TOP_K = int(os.getenv("TRILINK_RETRIEVAL_TOP_K", "20"))
DEFAULT_FINAL_TOP_K = int(os.getenv("TRILINK_FINAL_TOP_K", "5"))
