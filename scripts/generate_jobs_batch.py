"""
Stage 3 — Batch synthetic job posting generation.

Generates 5 postings per Gemini API call to minimize rate limit issues.
Reads gap spec, skips already-generated files, saves to data/raw/synthetic/.

Usage:
  python scripts/generate_jobs_batch.py
"""

import json
import os
import re
import sys
import time
import random
from datetime import datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv
from google import genai

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
GAP_SPEC = BASE_DIR / "data" / "processed" / "synthetic_gap_spec.json"
COMPANIES_FILE = BASE_DIR / "data" / "processed" / "companies.json"
OUTPUT_DIR = BASE_DIR / "data" / "raw" / "synthetic"

MODEL = "gemini-2.5-flash-lite"
BATCH_SIZE = 5
DELAY_BETWEEN_BATCHES = 15  # seconds between API calls

# ---- Career levels ----
CAREER_LEVEL_STRINGS = {"entry": "Entry Level", "junior": "Junior", "mid": "Mid Career"}

YEARS_EXP = {
    "entry": ["0-1", "0-2", "Fresh graduate", "No experience required"],
    "junior": ["1-3", "2-3", "1-2", "2+"],
    "mid": ["3-6", "4-7", "5+", "3-5", "4-6"],
}

# ---- Companies ----
COMPANIES_POOL = {
    "tech": [
        {"name": "Aramex", "industry": "Logistics / Information Technology"},
        {"name": "Orange Jordan", "industry": "Telecommunications / IT"},
        {"name": "Zain Jordan", "industry": "Telecommunications / IT"},
        {"name": "Estarta Solutions", "industry": "Information Technology / Outsourcing"},
        {"name": "Mawdoo3", "industry": "Information Technology / AI"},
        {"name": "Optimiza", "industry": "Information Technology"},
        {"name": "ESKADENIA Software", "industry": "Software Development"},
        {"name": "Progressoft", "industry": "Information Technology / FinTech"},
        {"name": "Umniah", "industry": "Telecommunications"},
        {"name": "Tamatem Games", "industry": "Information Technology / Gaming"},
        {"name": "Capital Bank", "industry": "Banking / Information Technology"},
        {"name": "Arab Bank", "industry": "Banking / Information Technology"},
        {"name": "Jordan Kuwait Bank", "industry": "Banking / Information Technology"},
    ],
    "business_finance": [
        {"name": "Hikma Pharmaceuticals", "industry": "Pharmaceutical / Corporate"},
        {"name": "Bank al Etihad", "industry": "Banking and Financial Services"},
        {"name": "Royal Jordanian", "industry": "Aviation / Corporate"},
        {"name": "GIZ Jordan", "industry": "International Development"},
        {"name": "Norwegian Refugee Council", "industry": "Humanitarian / NGO"},
        {"name": "Housing Bank", "industry": "Banking and Financial Services"},
        {"name": "Cairo Amman Bank", "industry": "Banking and Financial Services"},
        {"name": "PwC Jordan", "industry": "Accounting / Consulting"},
        {"name": "Deloitte Jordan", "industry": "Accounting / Consulting"},
        {"name": "Safeway Jordan", "industry": "Retail / FMCG"},
        {"name": "Aramex Logistics", "industry": "Logistics and Supply Chain"},
        {"name": "Jordan Commercial Bank", "industry": "Banking and Financial Services"},
        {"name": "Bank of Jordan", "industry": "Banking and Financial Services"},
    ],
}

# ---- Role titles ----
ROLE_FAMILIES = {
    "tech": {
        "entry": [
            "Junior Software Developer", "QA Tester", "IT Support Specialist",
            "Junior Data Analyst", "Frontend Developer Intern", "Junior Mobile Developer",
            "Help Desk Technician", "Junior Web Developer", "Junior DevOps Engineer",
            "Junior UI/UX Designer", "Fresh Graduate Software Engineer",
            "Network Support Technician", "Junior Database Administrator",
            "Junior Cloud Engineer", "Junior Cybersecurity Analyst",
            "IT Intern", "Junior Systems Administrator", "Technical Support Engineer",
            "Junior QA Automation Engineer", "Junior Python Developer",
            "Junior React Developer", "Software Engineering Trainee",
            "Junior Android Developer", "Junior iOS Developer",
            "Graduate Data Engineer", "IT Operations Trainee",
            "Junior Full Stack Developer", "Entry Level Network Engineer",
            "Junior Business Intelligence Analyst", "Digital Marketing Technologist",
            "Junior ERP Support Analyst", "Junior Embedded Systems Engineer",
            "Cybersecurity Intern",
        ],
        "junior": [
            "Software Developer", ".NET Developer", "Mobile App Developer",
            "Data Analyst", "QA Engineer", "Network Engineer",
            "Frontend Developer", "Backend Developer", "DevOps Engineer",
            "UI/UX Designer", "System Administrator", "Database Administrator",
            "Cloud Engineer", "Cybersecurity Analyst", "Full Stack Developer",
            "Flutter Developer", "Python Developer", "React Developer",
            "Business Intelligence Developer", "IT Project Coordinator",
            "Automation Engineer",
        ],
        "mid": [
            "Senior Software Engineer", "Senior Data Analyst", "Lead QA Engineer",
            "Senior Mobile Developer", "Senior Frontend Developer",
            "Senior DevOps Engineer", "SCADA / Automation Engineer",
            "Senior Network Engineer",
        ],
    },
    "business_finance": {
        "entry": [
            "Accountant", "Finance Assistant", "Marketing Assistant",
            "HR Assistant", "Sales Representative", "Procurement Assistant",
            "Logistics Coordinator", "Customer Service Representative",
            "Business Administration Trainee", "Banking Operations Clerk",
            "Audit Trainee", "Credit Analyst Trainee", "Compliance Assistant",
            "Supply Chain Coordinator", "Operations Assistant",
            "Administrative Assistant", "Teller / Branch Operations",
            "Accounts Payable Clerk", "Payroll Assistant",
            "Trade Finance Trainee", "Investment Banking Intern",
            "Insurance Operations Trainee", "Digital Marketing Assistant",
            "Treasury Operations Trainee", "Corporate Banking Trainee",
            "Risk Management Trainee", "Tax Assistant",
            "Financial Planning Trainee", "Loan Processing Officer",
            "Branch Customer Service Officer", "Internal Communications Assistant",
            "Office Manager Trainee", "Business Development Trainee",
            "Accounts Receivable Clerk", "Budget Analyst Trainee",
            "Cost Accountant Trainee", "Facilities Coordinator",
            "Regulatory Compliance Trainee",
        ],
        "junior": [
            "Accountant", "Financial Analyst", "Marketing Specialist",
            "HR Officer", "Sales Officer", "Procurement Officer",
            "Business Analyst", "Logistics Officer", "Internal Auditor",
            "Credit Officer", "Compliance Officer", "Treasury Analyst",
            "Trade Finance Officer",
        ],
        "mid": [
            "Senior Accountant", "Senior Financial Analyst",
            "Marketing Manager", "Senior HR Officer",
            "Senior Business Analyst", "Operations Manager",
            "Senior Procurement Officer", "Senior Auditor",
            "Project Manager — Business Operations",
            "Senior Compliance Officer",
        ],
    },
}

LOCATIONS = ["Amman, Jordan"] * 7 + ["Irbid, Jordan", "Zarqa, Jordan", "Aqaba, Jordan"]


def build_batch_prompt(items: list[dict]) -> str:
    """Build a prompt to generate multiple postings in one call."""
    posting_specs = []
    for i, item in enumerate(items, 1):
        posting_specs.append(
            f"POSTING {i}:\n"
            f"  - Company: {item['company']['name']} (Industry: {item['company']['industry']})\n"
            f"  - Location: {item['location']}\n"
            f"  - Role: {item['role_title']}\n"
            f"  - Sector: {'Technology / IT' if item['sector'] == 'tech' else 'Business / Finance'}\n"
            f"  - Seniority: {item['seniority']} level\n"
            f"  - Career Level: \"{item['career_level']}\"\n"
            f"  - Years of experience: {item['years_exp']}\n"
        )

    specs_text = "\n".join(posting_specs)

    return f"""Generate {len(items)} realistic Jordanian job postings as a JSON array.

{specs_text}

FOR EACH POSTING, follow these rules:
- Write 800-1500 words for the description field.
- Include sections: company/role intro, Responsibilities (8-15 bullets), Requirements (6-12 bullets), Nice-to-Have (3-5 bullets).
- Use realistic Jordanian context: JOD for salary, Jordanian universities (HU, JU, JUST, Yarmouk, GJU).
- For finance/banking roles: reference CBJ regulations, IFRS standards, local compliance.
- Mix English with occasional Arabic terms naturally (company name in Arabic, department names).
- Vary opening sentences — do NOT start every one with "We are seeking..."
- Entry-level: emphasize willingness to learn, fresh graduate friendly.
- Junior-level: 1-3 years experience, specific technical skills.
- Mid-level: leadership potential, mentoring, project ownership.

OUTPUT FORMAT — return ONLY a valid JSON array with {len(items)} objects, each having exactly these fields:
[
  {{
    "posting_index": 1,
    "title": "...",
    "company": "...",
    "location": "...",
    "date_posted": "<random date YYYY-MM-DD between 2026-04-08 and 2026-05-08>",
    "career_level": "...",
    "years_experience": "...",
    "degree": "...",
    "industry": "...",
    "description": "<800-1500 word description>"
  }},
  ...
]

Return ONLY the JSON array. No markdown fences, no explanation."""


def parse_batch_response(text: str) -> list[dict] | None:
    """Extract JSON array from Gemini response."""
    text = text.strip()
    # Remove markdown fences
    if text.startswith("```"):
        m = re.search(r"```(?:json)?\s*(\[.*?\])\s*```", text, re.DOTALL)
        if m:
            text = m.group(1)
    try:
        result = json.loads(text)
        if isinstance(result, list):
            return result
    except json.JSONDecodeError:
        # Try to find JSON array
        m = re.search(r"\[.*\]", text, re.DOTALL)
        if m:
            try:
                result = json.loads(m.group(0))
                if isinstance(result, list):
                    return result
            except json.JSONDecodeError:
                pass
    return None


def main():
    with open(GAP_SPEC, encoding="utf-8") as f:
        gap_spec = json.load(f)

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    # Priority order
    priority_order = [
        ("business_finance", "entry"),
        ("tech", "entry"),
        ("tech", "junior"),
        ("business_finance", "junior"),
        ("business_finance", "mid"),
        ("tech", "mid"),
    ]

    # Build full list of postings to generate
    all_items = []
    for sector, seniority in priority_order:
        gap = next((g for g in gap_spec["gaps"]
                     if g["sector"] == sector and g["seniority_level"] == seniority), None)
        if not gap or gap["count"] <= 0:
            continue
        roles = ROLE_FAMILIES[sector][seniority]
        companies = COMPANIES_POOL[sector]

        for i in range(gap["count"]):
            post_id = f"synthetic_{sector}_{seniority}_{i+1:03d}"
            fp = OUTPUT_DIR / f"{post_id}.json"

            # Skip existing
            if fp.exists():
                continue

            role_title = roles[i % len(roles)]
            company = companies[i % len(companies)]
            location = random.choice(LOCATIONS)
            career_level = CAREER_LEVEL_STRINGS[seniority]
            years_exp = random.choice(YEARS_EXP[seniority])

            all_items.append({
                "post_id": post_id,
                "sector": sector,
                "seniority": seniority,
                "role_title": role_title,
                "company": company,
                "location": location,
                "career_level": career_level,
                "years_exp": years_exp,
            })

    print(f"Total to generate: {len(all_items)} postings in batches of {BATCH_SIZE}")
    print(f"Already exist: {123 - len(all_items)} files\n")

    # Process in batches
    generated = 0
    failed_ids = []
    batch_num = 0

    for batch_start in range(0, len(all_items), BATCH_SIZE):
        batch = all_items[batch_start:batch_start + BATCH_SIZE]
        batch_num += 1
        total_batches = (len(all_items) + BATCH_SIZE - 1) // BATCH_SIZE

        ids_str = ", ".join(item["post_id"].split("_")[-1] for item in batch)
        print(f"\n[Batch {batch_num}/{total_batches}] {batch[0]['sector']}/{batch[0]['seniority']} #{ids_str} ({len(batch)} postings)", flush=True)

        prompt = build_batch_prompt(batch)

        max_attempts = 3
        success = False

        for attempt in range(max_attempts):
            try:
                response = client.models.generate_content(
                    model=MODEL,
                    contents=prompt,
                )
                results = parse_batch_response(response.text)

                if results and len(results) >= 1:
                    # Save each posting
                    saved = 0
                    for item_idx, item in enumerate(batch):
                        if item_idx < len(results):
                            data = results[item_idx]
                            desc = data.get("description", "")
                            desc_words = len(desc.split())

                            posting = {
                                "id": item["post_id"],
                                "source": "synthetic",
                                "url": "",
                                "title": data.get("title", item["role_title"]),
                                "company": data.get("company", item["company"]["name"]),
                                "location": data.get("location", item["location"]),
                                "date_posted": data.get("date_posted", "2026-04-20"),
                                "ref_number": "",
                                "career_level": item["career_level"],
                                "years_experience": data.get("years_experience", item["years_exp"]),
                                "degree": data.get("degree", ""),
                                "industry": data.get("industry", item["company"]["industry"]),
                                "description": desc,
                                "scraped_at": now,
                                "sector": item["sector"],
                                "seniority_level": item["seniority"],
                                "role_family": item["role_title"].lower().replace(" ", "_")[:30],
                                "confidence": 1.0,
                            }

                            fp = OUTPUT_DIR / f"{item['post_id']}.json"
                            with open(fp, "w", encoding="utf-8") as f:
                                json.dump(posting, f, ensure_ascii=False, indent=2)

                            saved += 1
                            generated += 1
                            print(f"  {item['post_id']}: {item['role_title'][:35]:35s} @ {item['company']['name'][:20]:20s} ({desc_words}w)", flush=True)
                        else:
                            failed_ids.append(item["post_id"])
                            print(f"  {item['post_id']}: MISSING from response", flush=True)

                    success = True
                    break
                else:
                    print(f"  PARSE_FAIL (attempt {attempt+1})", flush=True)

            except Exception as e:
                err_str = str(e)
                if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                    backoff = 30 * (attempt + 1)
                    print(f"  429_WAIT({backoff}s, attempt {attempt+1})", end="", flush=True)
                    time.sleep(backoff)
                    continue
                if "503" in err_str or "UNAVAILABLE" in err_str:
                    backoff = 20 * (attempt + 1)
                    print(f"  503_RETRY({backoff}s, attempt {attempt+1})", end="", flush=True)
                    time.sleep(backoff)
                    continue
                print(f"  ERR: {err_str[:80]} (attempt {attempt+1})", flush=True)

            if attempt < max_attempts - 1:
                time.sleep(DELAY_BETWEEN_BATCHES)

        if not success:
            for item in batch:
                if not (OUTPUT_DIR / f"{item['post_id']}.json").exists():
                    failed_ids.append(item["post_id"])
            print(f"  BATCH FAILED after {max_attempts} attempts", flush=True)

        # Delay between batches
        if batch_start + BATCH_SIZE < len(all_items):
            time.sleep(DELAY_BETWEEN_BATCHES)

    # Summary
    print(f"\n{'='*60}")
    print(f"GENERATION COMPLETE")
    print(f"{'='*60}")
    print(f"  Generated this run: {generated}")
    print(f"  Failed:             {len(failed_ids)}")
    if failed_ids:
        print(f"  Failed IDs:         {failed_ids[:20]}")

    # Count all files
    all_files = list(OUTPUT_DIR.glob("*.json"))
    print(f"  Total files in dir: {len(all_files)}")
    print(f"  Output dir:         {OUTPUT_DIR}")

    # Word count stats
    word_counts = []
    for fp in all_files:
        with open(fp, encoding="utf-8") as f:
            j = json.load(f)
        word_counts.append(len(j.get("description", "").split()))
    if word_counts:
        under_800 = sum(1 for w in word_counts if w < 800)
        print(f"\n  Word counts: min={min(word_counts)}, max={max(word_counts)}, avg={sum(word_counts)//len(word_counts)}")
        if under_800:
            print(f"  WARNING: {under_800} postings under 800 words")


if __name__ == "__main__":
    main()
