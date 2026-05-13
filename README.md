# TriLink

**Replacing wasta with proof.**

TriLink is an AI employment matching prototype for the Jordanian labor market. It connects candidates, employers, and universities through explainable matching and skills-gap analysis.

## Main flows

- **Candidate flow**: pick a sample CV or upload a PDF/TXT CV, then get top job matches, missing skills, and next-step recommendations.
- **Employer flow**: pick a job posting and get ranked candidates with explainable AI reasoning, strengths, concerns, and interview questions.
- **Skills dashboard**: analyze in-demand skills across the job dataset, with sector filtering and seniority breakdowns.

## Quick start

```bash
python -m venv .venv
```

Windows:

```bash
.venv\Scripts\activate
```

Mac/Linux:

```bash
source .venv/bin/activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

> **Note — first live run:** on the first run that uses live matching, the
> embedding model (`paraphrase-multilingual-MiniLM-L12-v2`, ~120 MB) will be
> downloaded automatically from Hugging Face. This takes a few minutes on a
> slow connection. Subsequent runs use the cached model.

Run the app:

```bash
python run.py
```

Equivalent command:

```bash
streamlit run ui/Home.py
```

## Demo mode (no API key required)

The app works out of the box in demo mode. Pre-computed results are stored in
`data/cache/` and are loaded instantly without calling Gemini.

## Live matching setup

1. Copy the example env file:

```bash
cp .env.example .env       # Mac/Linux
copy .env.example .env     # Windows
```

2. Edit `.env` and add your Gemini API key:

```env
GEMINI_API_KEY=your_key_here
```

Get a free key at: https://aistudio.google.com/app/apikey

3. Reload the app — the sidebar will show **"Live Gemini ready"**.

`HF_TOKEN` is optional. The embedding model is public and does not require a token.

## Useful commands

Check that the demo data exists:

```bash
python scripts/health_check.py
```

Rebuild the local vector database (run this after deleting `data/chroma/`):

```bash
python scripts/rebuild_chroma.py
```

After rebuilding, restart the Streamlit app so it connects to the new index.

Rebuild cached Gemini results for the showcase examples (requires `GEMINI_API_KEY`):

```bash
python scripts/batch_cache.py --force
```

## Project structure

```text
trylink/
├── run.py                         # Simple app runner
├── .env.example                   # Copy to .env and fill in your key
├── ui/
│   ├── Home.py                    # Landing page
│   └── pages/
│       ├── 1_Candidate.py         # Candidate matching flow
│       ├── 2_Employer.py          # Employer matching flow
│       └── 3_Dashboard.py         # Skills demand dashboard
├── core/
│   ├── config.py                  # Central paths, env vars, model settings
│   ├── prompts.py                 # Gemini prompt templates
│   ├── db.py                      # ChromaDB + embedding logic
│   ├── cv_parser.py               # CV text/metadata parsing + ingestion
│   ├── job_parser.py              # Job text/metadata parsing + ingestion
│   └── matcher.py                 # Chroma shortlist + Gemini reranking + cache
├── scripts/
│   ├── health_check.py            # Verifies required demo files
│   ├── rebuild_chroma.py          # Rebuilds vector database
│   ├── batch_cache.py             # Rebuilds cached demo match results
│   └── ...                        # Dataset building/scraping/classification utilities
├── data/
│   ├── cache/                     # Cached Gemini results
│   ├── chroma/                    # Persistent ChromaDB vector store
│   ├── processed/                 # jobs.json, companies.json, skills data
│   ├── raw/cvs/                   # Sample CV JSON files
│   └── showcase.json              # Dropdown examples for demo pages
├── .streamlit/config.toml         # Streamlit theme + file watcher config
└── requirements.txt
```

## Troubleshooting

### GEMINI_API_KEY not detected

- Confirm `.env` exists in the project root (same folder as `run.py`).
- Make sure the file contains `GEMINI_API_KEY=your_actual_key` with no spaces around `=`.
- Reload the Streamlit page (no restart needed — the app re-reads `.env` on every render).

### Gemini 503 / temporarily overloaded

The app retries automatically up to 3 times with exponential backoff (1 s, then 2 s).
If all retries fail, a friendly message is shown. Wait 30–60 seconds and try again.

### ChromaDB missing or empty

```bash
python scripts/rebuild_chroma.py
```

Then restart the Streamlit app (`Ctrl+C` then `python run.py`).

### Uploaded PDF has no extractable text

The PDF is likely scanned/image-only. OCR is not currently supported.
Convert the PDF to a text-based format or try uploading a `.txt` version of the CV.

### Streamlit shows torchvision / module warnings

This is silenced by `fileWatcherType = "none"` in `.streamlit/config.toml`.
If you still see the warnings, ensure that section is present in the config file.

## Files to exclude from submissions

```text
.venv/
venv/
__pycache__/
*.pyc
.env
```

`data/chroma/` can be excluded to reduce archive size — just run
`python scripts/rebuild_chroma.py` after extracting.
