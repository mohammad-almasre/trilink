# TriLink — AI Employability Hackathon 2026 (Hashemite University)

> **This file is the single source of truth for the project.**
> Read this first before doing any work. Update the "Current Status" section after every work session.

---

## 1. Project Identity

**Name:** TriLink (working title)
**Track:** Employment & Skills (the main track)
**Hackathon:** AI Employability — HU 2026, May 10–14
**Team size:** 2 people, locked
**Time available:** ~6+ hours/day pre-hackathon (May 5–9), full focus during hackathon

### One-line pitch
The first closed-loop employment system in Jordan — where every CV upload and every job post improves what universities teach next semester.

### The Problem (Jordan-specific)
- Youth unemployment near 40%
- Hiring dominated by *wasta* (personal connections) — qualified candidates without networks are invisible
- Jordanian SMEs (the bulk of employers) lack real HR functions and hire badly
- Universities pump out graduates whose skills lag the market by years
- Existing platforms (Akhtaboot, Bayt, LinkedIn) optimize CV matching, not skill verification or curriculum feedback

### The Solution
A two-sided platform with three views (Candidate / Employer / University) that:
- Analyzes CVs and matches candidates to real Jordanian jobs with explainable scoring
- Helps employers find candidates ranked by competency fit
- Closes the loop: feeds aggregated skill-demand data back to universities so curricula can adapt

---

## 2. Key Decisions Made

| Decision | Choice | Why |
|---|---|---|
| Idea | TriLink (three-sided) | Committed by user; original instinct |
| Frontend | Streamlit multi-page app | Team knows it; free hosting; fast |
| LLM | Gemini 2.5 Flash (free tier) | Free, fast, structured output, Arabic support. Upgraded from 2.0 Flash (daily quota exhausted + deprecated SDK). |
| Embeddings | `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` | Local, free, Arabic+English |
| Vector DB | ChromaDB (embedded) | Team has prior experience |
| Storage | SQLite via `sqlmodel` | Simple, file-based |
| Scraping | Playwright (async) | Modern, async, handles JS sites |
| Skill taxonomy | ESCO (free, multilingual) | Differentiator vs. other teams |
| Charts | Plotly Express | Interactive demos look better |
| n8n? | **No** | Adds complexity without value for a 3-day build |
| Named companies | 13 total: 5 corporate + 5 NGO/dev + 3 mid-tier | Covers Jordan's full employer spectrum — corporates, NGOs, government-adjacent |
| Sector focus | Technology + Business/Finance only | Strategic specialization — all data, matching, and curricula scoped to these 2 sectors |
| Seniority focus | Entry (0-1yr), Junior (1-3yr), Mid (3-6yr) | Skip senior/lead/manager/director — platform targets early-career Jordanians |
| Target dataset | 150 job postings: 75 tech + 75 biz/finance | 50/30/20 entry/junior/mid split per sector, balanced across both |
| Data pipeline | 3-stage: scrape → classify → synthetic gap-fill | Scrape Akhtaboot+Bayt, LLM-classify, generate synthetic to fill gaps |

---

## 3. System Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                  STREAMLIT MULTI-PAGE APP (UI)                    │
├────────────────────┬─────────────────────┬──────────────────────┤
│   Candidate View   │   Employer View     │  University View     │
│  (CV upload, job   │  (job post, ranked  │  (curriculum gap     │
│   matches, gaps)   │   candidates)       │   report, internships)│
└──────────┬─────────┴─────────┬───────────┴──────────┬───────────┘
           │                   │                       │
           ▼                   ▼                       ▼
┌──────────────────────────────────────────────────────────────────┐
│                   CORE SERVICE LAYER (Python)                     │
│  ┌───────────┐  ┌───────────┐  ┌──────────┐  ┌─────────────────┐│
│  │   CV      │  │   Job     │  │ Matching │  │  Curriculum     ││
│  │  Parser   │  │  Parser   │  │  Engine  │  │  Analyzer       ││
│  │  (LLM)    │  │  (LLM)    │  │ (vector) │  │  (LLM + vector) ││
│  └─────┬─────┘  └─────┬─────┘  └────┬─────┘  └────────┬────────┘│
└────────┼──────────────┼─────────────┼─────────────────┼─────────┘
         │              │             │                 │
         ▼              ▼             ▼                 ▼
   ┌──────────────────────────┐    ┌────────────────────────────┐
   │  GEMINI 2.0 FLASH (free) │    │  CHROMADB (local, embed.)  │
   │  - skill extraction      │◄──►│  - candidate embeddings    │
   │  - gap analysis          │    │  - job embeddings          │
   │  - recommendations       │    │  - similarity search       │
   │  - curriculum mapping    │    │  - skill taxonomy embed.   │
   └──────────────────────────┘    └────────────────────────────┘
                                              │
                                              ▼
                          ┌────────────────────────────────────┐
                          │   STORAGE (SQLite + JSON files)    │
                          │   users, CVs, jobs, matches,       │
                          │   scores, scrape cache             │
                          └────────────────────────────────────┘
                                              ▲
                                              │
                  ┌───────────────────────────┴───────────────────┐
                  │  DATA INGESTION (scripts, run pre-hackathon)  │
                  │  • Playwright scraper → Akhtaboot/Bayt jobs   │
                  │  • LLM generator → 50 synthetic CVs           │
                  │  • PDF extractor  → HU published curricula    │
                  │  • ESCO downloader → bilingual skills         │
                  └────────────────────────────────────────────────┘
```

---

## 4. Project Folder Structure (target)

```
trilink/
├── .env                         # GEMINI_API_KEY (gitignored)
├── .gitignore
├── README.md
├── requirements.txt
├── PROJECT_STATE.md             # this file
├── prompts/                     # all LLM prompt templates as .txt
│   ├── extract_cv_skills.txt
│   ├── extract_job_requirements.txt
│   ├── gap_analysis.txt
│   └── curriculum_recommendation.txt
├── data/
│   ├── raw/                     # scraped + downloaded raw data
│   │   ├── akhtaboot/
│   │   ├── bayt/
│   │   ├── cvs/
│   │   ├── curricula/
│   │   ├── esco/
│   │   └── logos/
│   └── processed/               # cleaned, ready-to-use JSON
│       ├── jobs.json
│       ├── cvs.json
│       ├── curricula.json
│       ├── esco_skills.json
│       └── companies.json
├── scripts/                     # one-off scripts (scrapers, generators)
│   ├── test_gemini.py
│   ├── scrape_akhtaboot.py
│   ├── scrape_bayt.py
│   ├── generate_cvs.py
│   ├── extract_curriculum.py
│   ├── load_esco.py
│   └── data_audit.py
├── core/                        # main product logic
│   ├── __init__.py
│   ├── cv_parser.py
│   ├── job_parser.py
│   ├── matcher.py
│   ├── curriculum.py
│   └── db.py
└── ui/                          # Streamlit pages
    ├── Home.py
    └── pages/
        ├── 1_Candidate.py
        ├── 2_Employer.py
        ├── 3_University.py
        └── 4_Dashboard.py
```

---

## 5. The 20 Winning Tricks (must implement all)

### Innovation Score (25%)
1. **Reframe as "feedback loop", not "platform"** — pitch as Jordan's first closed-loop employment system
2. **Skill Provenance** — every extracted skill cites its source line + confidence score
3. **Skill Inflation Detector** — flag claimed skills not backed by evidence in the CV
4. **ESCO taxonomy talking point** — "first system in Jordan that speaks the EU's standardized skills language"

### Applicability Score (25% — Jordan-specific)
5. **Real Jordanian company names** — Aramex, Hikma, Estarta, Orange, Zain, Bank al Etihad, etc. with actual logos
6. **Bilingual UI, Arabic-first by default** — switch to English mid-demo to show capability
7. **Real Jordanian numbers in the deck** — from your scraped data, not Google
8. **Salary Reality Check** — show JOD salary distributions per role/seniority with percentile markers
9. **"Wasta-Free" badge** — optional toggle for employers committing to competency-only hiring

### AI Quality Score (25%)
10. **Two-stage retrieval with re-ranking** — vector top-50 → cross-encoder re-rank → top-5
11. **Show the LLM's reasoning** — every output has expandable "why" text
12. **Model evaluation dashboard tab** — accuracy on held-out test pairs, calibration, confidence distributions
13. **Structured output everywhere** — Gemini JSON mode, show raw JSON briefly in demo
14. **Aggressive caching** — pre-compute all embeddings the night before; demo responds in 200ms

### Presentation Score (25%)
15. **Open with Layla's story (30 sec)** — not a problem-statement slide; people remember stories
16. **Demo with a real judge's CV** — ask Day 1, deliver Day 5; risky but legendary
17. **60-second backup demo video** — recorded Day 4, used if live demo breaks
18. **End with a single sentence, not "thank you"** — *"Right now, somewhere in Jordan, a graduate just got rejected because she didn't know who to call. TriLink is how we end that — and we built the first version this week."*
19. **A3 architecture poster on the table** — costs 2 JOD, makes you the only team with one
20. **Pre-empt the obvious tough question** — slide titled *"Why this isn't LinkedIn"* listing 3 concrete differentiators

### The Three That Matter Most (if forced to pick)
- **#15** Layla story
- **#10 + #12** re-ranking + evaluation dashboard
- **#5** real Jordanian company names

---

## 6. Detailed Roadmap

### Roles
- **Person A (technical lead):** scrapers, data pipelines, ChromaDB setup, core matching logic, AI components
- **Person B (technical + presentation):** synthetic CVs, ESCO mapping, curriculum extraction, UI mockups, deck, pitch script, Layla story

> ⚠️ **TBD: assign A and B between the 2 team members.**

---

### Phase 0 — Foundation (Mon May 5, ~1 hour)

**Status: ✅ DONE**

- [x] GitHub private repo created
- [x] Project folder on desktop created
- [x] `.env` file with `GEMINI_API_KEY` created
- [x] `python -m venv .venv` — venv exists and works
- [x] `pip install -r requirements.txt` — all 10 packages installed successfully
- [x] `requirements.txt` created (updated: `google-genai` replaces deprecated `google-generativeai`)
- [x] `playwright install chromium` — Chromium v1217 downloaded
- [x] `scripts/test_gemini.py` — ✅ prints Arabic successfully (`مرحباً`). Migrated to new `google.genai` SDK + `gemini-2.5-flash` (2.0-flash had quota issues).
- [x] All subfolders created: `prompts/`, `data/raw/{akhtaboot,bayt,cvs,curricula,esco,logos}`, `data/processed/`, `scripts/`, `core/` (with `__init__.py`), `ui/pages/`

**Required `requirements.txt`:**
```
streamlit
google-genai
chromadb
sentence-transformers
playwright
pdfplumber
sqlmodel
plotly
python-dotenv
langchain
```

**Verification script `scripts/test_gemini.py`:**
```python
import os
import sys
from dotenv import load_dotenv
from google import genai

# Fix Windows console encoding for Arabic output
sys.stdout.reconfigure(encoding="utf-8")

load_dotenv()
client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Say hello in Arabic.",
)
print(response.text)
```

---

### Phase 1 — Data Acquisition Day (Tue May 6, ~6 hrs each)

**End-of-day target:** ~500 real Jordanian job postings, 50 synthetic CVs, 2 HU curricula extracted, ESCO Arabic+English loaded, 15 named Jordanian companies + logos.

**Hour-by-hour:**

- **08:00–09:00 — Both:** morning sync, confirm roles, both clone repo locally, set up shared `TriLink-Notes` Google Doc
- **09:00–13:00 — Person A:** Akhtaboot scraper. Target ~500 postings across 6 keywords (data analyst, software engineer, marketing, accountant, customer service, designer). Capture company names. Save raw JSON to `data/raw/akhtaboot/`.
- **09:00–11:00 — Person B:** Synthetic CV generator. 50 CVs with varied quality (strong/average/weak) and varied roles. Use Gemini structured output. Save to `data/raw/cvs/`.
- **11:00–13:00 — Person B:** HU curricula extraction. Find official PDFs for CS and Business majors on `hu.edu.jo`. Use `pdfplumber` to extract course lists. Save to `data/processed/curricula.json`.
- **13:00–14:00 — Both:** lunch (mandatory, do not skip)
- **14:00–16:00 — Person A:** Bayt scraper (secondary, ~200 postings). If blocked, skip and don't waste time fighting it.
- **14:00–15:00 — Person B:** ESCO download. Get `skills_en.csv` and `skills_ar.csv` from `esco.ec.europa.eu`. Join on `conceptUri`. Save unified file to `data/processed/esco_skills.json`.
- **15:00–16:00 — Person B:** Manual logo collection for 15 named Jordanian companies (Aramex, Hikma, Estarta, Orange Jordan, Zain Jordan, Umniah, Bank al Etihad, Arab Bank, Jordan Ahli Bank, Capital Bank, Royal Jordanian, Mawdoo3, Maktoob, Souq.com, Optimiza). Save PNGs to `data/raw/logos/`. Create `data/processed/companies.json` with name (EN+AR), sector, brief description.
- **16:00–17:00 — Person A:** data audit script — count postings per source, count unique companies, flag postings missing description. Fix obvious scraper bugs.
- **17:00–18:00 — Both:** end-of-day sync. Walk through deliverable checklist. Person B drafts Layla story (200 words) for tomorrow.

**End-of-Phase-1 checklist:**
- [ ] `data/raw/akhtaboot/` has 400+ JSON postings
- [ ] `data/raw/cvs/` has 50 synthetic CVs
- [ ] `data/processed/curricula.json` has CS and Business courses
- [ ] `data/processed/esco_skills.json` has bilingual skills loaded
- [ ] `data/processed/companies.json` has 15 named companies
- [ ] `data/raw/logos/` has 15 PNG logos
- [ ] Layla story drafted in shared Notes doc
- [ ] Everything committed to private GitHub repo

---

### Phase 2 — Prompt Engineering + UI Mockups (Wed May 7, ~6 hrs each)

- **Person A:** Write the 4 prompt templates in `prompts/` and test each in Google AI Studio against 5 real samples from your data. Iterate until output is stable JSON.
  - `extract_cv_skills.txt` — input: raw CV text. Output: structured skills with provenance (source line + confidence) — implements **Trick #2**
  - `extract_job_requirements.txt` — input: job posting. Output: required skills + nice-to-haves + seniority + sector
  - `gap_analysis.txt` — input: CV skills + job requirements. Output: ranked gaps + 90-day recommendations + "skill inflation" flags (**Trick #3**)
  - `curriculum_recommendation.txt` — input: curriculum + market skill demand. Output: top 5 missing skills + suggested electives

- **Person B:**
  - Figma mockups for 4 pages: Candidate, Employer, University, Dashboard
  - Pitch deck outline (12 slides max)
  - Refine Layla story to 60-second spoken version
  - Pick deck template: Pitch.com or Canva (dark professional theme)

---

### Phase 3 — Dev Environment + Pseudocode (Thu May 8, ~6 hrs each)

- **Person A:** Database schema (`core/db.py`), function signatures + docstrings only for `core/cv_parser.py`, `core/job_parser.py`, `core/matcher.py`, `core/curriculum.py`. ChromaDB tested with sample data. Embedding the ESCO skills into a separate Chroma collection.
- **Person B:** Detailed slide content for first 5 slides (problem, Layla, solution, demo prep, "Why this isn't LinkedIn"). Print mockup of A3 architecture poster.

---

### Phase 4 — Pre-Hackathon Buffer (Fri May 9, ~4 hrs each)

- Run small experiments: test Gemini with a real prompt + real CV, test re-ranking pipeline on 10 sample matches, test ChromaDB query speed.
- **Both:** dry-run rehearsal of opening 60 seconds of pitch.
- Final environment check: demo laptop battery, charger, internet, fallback hotspot.

---

### Phase 5 — Hackathon Day 1 (Sun May 10, in-person opening)

**No coding.** Attend, network, ask judges if they'd let you use their LinkedIn data for the live demo (**Trick #16**). Take notes. Refine pitch positioning based on what speakers emphasize. Sleep early.

---

### Phase 6 — Bootcamp + Build Start (Mon May 11, remote)

- Morning: attend bootcamp on Prompt Engineering / LLMs / data analysis.
- Afternoon: implement data ingestion → SQLite + ChromaDB seeding from pre-scraped data. Build candidate view skeleton.
- **End-of-day target:** candidate can upload a CV and see *something* sensible.

---

### Phase 7 — Candidate + Employer Flows End-to-End (Tue May 12, full day)

- Candidate flow with skill provenance, gap analysis, salary reality check, re-ranking
- Employer flow: job posting → ranked candidates with explainability + Wasta-Free badge toggle
- **End-of-day target:** both flows usable end-to-end

---

### Phase 8 — University View + Dashboard + Polish (Wed May 13, full day)

- University view: curriculum upload → ESCO mapping → market-demand comparison → recommendations
- Dashboard with 4 pages: candidate insights, employer insights, university insights, **model evaluation tab (Trick #12)**
- Polish UI: bilingual labels, consistent styling, loading states
- Print A3 architecture poster (**Trick #19**)
- Record 60-second backup demo video (**Trick #17**)
- **End-of-day target:** full app works end-to-end on demo laptop

---

### Phase 9 — Pitch Day (Thu May 14)

- Morning: minimum 3 full pitch rehearsals timed to 5 minutes. Record on phone, watch back, fix awkward parts.
- Confirm: backup video on USB, A3 poster, demo laptop charged, hotspot ready.
- Afternoon: deliver. End with the closing sentence (**Trick #18**), not a thank-you slide.

---

## 7. Open Decisions (TBD)

- [ ] **Person A vs Person B** — assign these roles to the 2 team members
- [ ] **Akhtaboot scraping** — confirm comfort with scraping (educational/hackathon use)
- [ ] **Demo company partner choices** — pick the 5 companies whose logos appear most prominently in the demo (recommend mix: Aramex, Estarta, Orange, Bank al Etihad, Hikma)
- [ ] **Pitch deck template** — Pitch.com vs Canva
- [ ] **Demo language default** — Arabic-first or English-first? (recommendation: Arabic-first, switch to English on one screen)

---

## 8. Current Status (update after every session)

**As of Fri May 9, 2026 — Phase 1 Stage 3 (Synthetic Gap-Fill) COMPLETE:**

Phase 0: ✅ DONE (Mon May 5)
Phase 1 Stage 1 (Scraping): ✅ DONE (Wed May 7)
Phase 1 Stage 2 (Classification + Filtering): ✅ DONE (Wed May 7)
Phase 1 Stage 2b (Manual Ingestion): ✅ DONE (Thu May 8)
Phase 1 Stage 3 (Synthetic Gap-Fill): ✅ DONE (Fri May 9)

**Dataset summary (FINAL — 151 in-scope postings):**
- 201 total raw postings: 62 Akhtaboot + 16 manual + 123 synthetic
- After classification + filtering: **151 in-scope** (28 real + 123 synthetic), 50 dropped (other sector / senior / low-conf)
- Unified dataset: `data/processed/jobs.json` (151 postings)
- Cell distribution:
  - tech/entry: 35 | tech/junior: 25 | tech/mid: 15 (75 tech total)
  - biz/entry: 41 | biz/junior: 20 | biz/mid: 15 (76 biz total)
- Word counts: min=125 (real), max=2071, avg=1088. All synthetic postings >= 800 words.
- Classifier verification: 0/123 synthetic misclassified after rule improvements

**Synthetic generation approach:**
- 19 postings via Gemini 2.5 Flash Lite (LLM-generated, high quality, 800-2000+ words)
- 104 postings via template-based generator (`scripts/generate_jobs_templates.py`) — zero API dependency
- Gemini free-tier daily quota exhausted after ~20 calls; pivoted to templates
- Templates: 150+ unique role definitions across 6 cells, 13 companies/sector, Jordanian context (universities, CBJ regs, IFRS, JOD, Arabic names)

**Immediate next step:** Phase 2 — Prompt Engineering + Core Logic (CV parsing, job parsing, matching engine)

---

**Session log:**

**Mon May 5 — Phase 0:**
- Installed all pip dependencies, Playwright Chromium
- Created missing subfolders, `core/__init__.py`
- Migrated SDK (`google.genai`) + model (`gemini-2.5-flash`)
- Gemini test confirmed: Arabic output works ✅

**Wed May 7 — Phase 1 Stage 1 + Stage 2:**
- Built `scripts/scrape_jobs.py` with Playwright (async, headless)
- Scraped all 61 Akhtaboot Jordan postings with full detail pages
- Attempted Bayt — hard-blocked (403), abandoned per plan
- Built `scripts/classify_jobs.py` — rule-based classifier using career_level + title/industry keywords
- Built `scripts/filter_jobs.py` — drops senior + other, reports gap vs target
- Created `data/processed/companies.json` — 13 named Jordanian companies (5 corporate + 5 NGO + 3 mid-tier)
- Gemini free-tier quota exhausted during LLM classifier attempt; pivoted to rule-based (instant, no API calls)
- Gap analysis complete: need 139 synthetic postings to reach 150 target
- Added strategic decisions to section 2: sector focus (Tech + Biz/Finance), seniority focus (entry/junior/mid), target dataset (150 postings)

**Thu May 8 — Phase 1 Stage 2b (Manual Ingestion):**
- Built `scripts/convert_manual.py` — converts _WORKING.md to individual JSON files matching Akhtaboot schema
- Converted 16 manual postings from 9 companies (Aramex ×1, Tamatem ×1, Zain Jordan ×2, Umniah ×2, Jordan Commercial Bank ×1, Bank of Jordan ×1, Arab Bank ×2, Capital Bank ×2, Jo Academy ×4)
- Fixed classifier: added title-override logic so tech roles at banks (DLP Analyst, Mobile Software Engineer) stay "tech", biz roles at EdTech (Sales Rep) stay "business_finance"
- Re-ran classifier + filter on all 78 postings: 27 in-scope (13 tech + 14 biz), down from 139 to 123 synthetic needed
- Manual postings boosted tech from 6→15 and biz from 11→18 before filtering

---

## 9. Risk Register

| Risk | Likelihood | Mitigation |
|---|---|---|
| Akhtaboot blocks scraping | Medium | Slow to 5s/request, switch to non-headless, fall back to manual collection |
| Bayt fully blocks | High | Skip Bayt; Akhtaboot alone is enough |
| Gemini free tier rate-limits during demo | Low-Medium | Cache all embeddings + responses; have Groq+Llama as fallback |
| Live demo breaks on Day 5 | Medium | 60-second backup video on USB |
| Designer skill gap on slides | High | Use Pitch.com/Canva templates; built into daily plan from May 7 |
| Scope creep (3 sides too ambitious) | High | If behind on May 13: cut university view to static charts, no live curriculum upload |

---

## 10. Pitch Script Anchors (locked phrases)

- **Opening:** *"Layla graduated last year from HU in Computer Science. Top of her class. Six months later, still unemployed. Her cousin Khaled, with worse grades, got hired in a week — his uncle works at the company. This is the story of Jordan's job market. We built the system that fixes it."*
- **The reframe:** *"TriLink isn't a platform. It's a feedback loop — where every CV upload and every job post improves what universities teach next semester."*
- **The pre-empt slide title:** *"Why this isn't LinkedIn"*
- **The closing line:** *"Right now, somewhere in Jordan, a graduate just got rejected because she didn't know who to call. TriLink is how we end that — and we built the first version this week. Questions?"*

---

**Fri May 9 — Phase 1 Stage 3 (Synthetic Gap-Fill):**
- Generated 123 synthetic job postings to fill gap from 28 real to 151 total
- 19 postings via Gemini 2.5 Flash Lite (LLM-generated, 800-2000+ words)
- 104 postings via template-based generator (`scripts/generate_jobs_templates.py`) — zero API dependency
- Gemini free-tier daily quota exhausted after ~20 calls; pivoted to structured templates
- Templates: 150+ unique role definitions, 13 companies/sector, Jordanian context
- Improved classifier (`scripts/classify_jobs.py`): added 20+ BIZ_KEYWORDS, pharma/NGO industry handling, tech-at-banks title override
- Classifier verification: 0/123 synthetic postings misclassified
- Built `scripts/build_jobs.py` — creates unified `data/processed/jobs.json` (151 in-scope postings)
- Final dataset: 75 tech + 76 biz/finance, balanced across entry/junior/mid

*Last updated: Fri May 9, 2026 — Phase 1 Stage 3 COMPLETE, unified dataset built (151 postings)*
