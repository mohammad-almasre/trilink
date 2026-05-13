"""
Stage 3 — Synthetic job posting generation using Gemini.

Fills the gap between real scraped/manual postings and the 150-posting target.
Reads gap spec from data/processed/synthetic_gap_spec.json,
generates postings via gemini-2.5-flash-lite, saves to data/raw/synthetic/.

Usage:
  python scripts/generate_jobs.py              # generate all gaps
  python scripts/generate_jobs.py --test 3     # generate 3 test postings only
"""

import json
import os
import re
import sys
import time
import argparse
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
CLASSIFIED_FILE = BASE_DIR / "data" / "processed" / "jobs_classified.json"
OUTPUT_DIR = BASE_DIR / "data" / "raw" / "synthetic"

MODEL = "gemini-2.5-flash-lite"
DELAY_SECONDS = 8  # flash-lite has higher rate limits than flash

# ---------------------------------------------------------------------------
# Company pools — mix named companies + organic Akhtaboot companies
# ---------------------------------------------------------------------------
ORGANIC_COMPANIES = {
    "tech": [
        {"name_en": "Optimiza", "name_ar": "اوبتيمايزا", "industry": "Information Technology"},
        {"name_en": "ESKADENIA Software", "name_ar": "اسكدينيا سوفتوير", "industry": "Information Technology / Software Development"},
        {"name_en": "Aspire", "name_ar": "أسباير", "industry": "Information Technology / Consulting"},
        {"name_en": "Jawwal", "name_ar": "جوال", "industry": "Telecommunications"},
        {"name_en": "Maktoob / Yahoo MENA", "name_ar": "مكتوب", "industry": "Information Technology / Internet Services"},
        {"name_en": "Progressoft", "name_ar": "بروجرسوفت", "industry": "Information Technology / FinTech"},
        {"name_en": "Aqarmap Jordan", "name_ar": "عقار ماب الأردن", "industry": "Information Technology / Real Estate Tech"},
    ],
    "business_finance": [
        {"name_en": "Housing Bank", "name_ar": "بنك الإسكان", "industry": "Banking and Financial Services"},
        {"name_en": "Cairo Amman Bank", "name_ar": "بنك القاهرة عمان", "industry": "Banking and Financial Services"},
        {"name_en": "Jordan Kuwait Bank", "name_ar": "البنك الأردني الكويتي", "industry": "Banking and Financial Services"},
        {"name_en": "PwC Jordan", "name_ar": "برايس ووترهاوس كوبرز", "industry": "Accounting / Consulting"},
        {"name_en": "Deloitte Jordan", "name_ar": "ديلويت الأردن", "industry": "Accounting / Consulting"},
        {"name_en": "Aramex Logistics", "name_ar": "أرامكس لوجستكس", "industry": "Logistics and Supply Chain"},
        {"name_en": "Safeway Jordan", "name_ar": "سيفوي الأردن", "industry": "Retail / FMCG"},
    ],
}

# Map named companies to sectors for distribution
NAMED_COMPANY_SECTORS = {
    "tech": ["aramex", "orange_jordan", "zain_jordan", "estarta", "mawdoo3"],
    "business_finance": [
        "hikma", "bank_al_etihad", "royal_jordanian",
        "giz", "nrc", "imc", "joc", "ahliyyah_mutran",
    ],
}

# Career level strings that map to our seniority levels
CAREER_LEVEL_STRINGS = {
    "entry": "Entry Level",
    "junior": "Junior",
    "mid": "Mid Career",
}

# Years of experience ranges per seniority
YEARS_EXP = {
    "entry": ["0-1", "0-2", "Fresh graduate", "No experience required"],
    "junior": ["1-3", "2-3", "1-2", "2+"],
    "mid": ["3-6", "4-7", "5+", "3-5", "4-6"],
}

# Role families per sector × seniority for prompt variety
ROLE_FAMILIES = {
    "tech": {
        "entry": [
            "Junior Software Developer", "QA Tester", "IT Support Specialist",
            "Junior Data Analyst", "Frontend Developer Intern", "Junior Mobile Developer",
            "Help Desk Technician", "Junior Web Developer", "Junior DevOps Engineer",
            "Junior UI/UX Designer", "Fresh Graduate Software Engineer",
            "Network Support Technician", "Junior Database Administrator",
            "Junior Cloud Engineer", "Junior Cybersecurity Analyst",
        ],
        "junior": [
            "Software Developer", ".NET Developer", "Mobile App Developer",
            "Data Analyst", "QA Engineer", "Network Engineer",
            "Frontend Developer", "Backend Developer", "DevOps Engineer",
            "UI/UX Designer", "System Administrator", "Database Administrator",
            "Cloud Engineer", "Cybersecurity Analyst", "Full Stack Developer",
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
        ],
        "junior": [
            "Accountant", "Financial Analyst", "Marketing Specialist",
            "HR Officer", "Sales Officer", "Procurement Officer",
            "Business Analyst", "Logistics Officer", "Internal Auditor",
            "Credit Officer", "Compliance Officer",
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

LOCATIONS = [
    "Amman, Jordan",
    "Amman, Jordan",
    "Amman, Jordan",   # weighted towards Amman
    "Amman, Jordan",
    "Irbid, Jordan",
    "Zarqa, Jordan",
    "Aqaba, Jordan",
]

# Opening sentence variety starters (used in the prompt)
OPENING_STYLES = [
    "Start with a brief company introduction and what this role contributes to.",
    "Open with the team or department this role belongs to and its mission.",
    "Begin with a question or challenge the role addresses (e.g. 'As Jordan's digital banking landscape evolves...').",
    "Start with the impact the ideal candidate will have in their first 6 months.",
    "Open with the company's growth story and why this position was created.",
    "Begin by describing the product or service this role will work on.",
    "Start with a day-in-the-life snapshot of what the person will actually do.",
]


def build_prompt(sector: str, seniority: str, role_title: str,
                 company: dict, location: str, opening_style: str,
                 career_level_str: str, years_exp: str) -> str:
    """Build the Gemini prompt for generating one synthetic job posting."""

    sector_label = "Technology / IT" if sector == "tech" else "Business / Finance"
    industry = company.get("industry", sector_label)

    return f"""Generate a realistic Jordanian job posting as a JSON object.

CONTEXT:
- Company: {company['name_en']} ({company.get('name_ar', '')})
- Industry: {industry}
- Location: {location}
- Role: {role_title}
- Sector: {sector_label}
- Seniority: {seniority} level
- Career Level field: "{career_level_str}"
- Years of experience required: {years_exp}

STYLE INSTRUCTIONS:
- {opening_style}
- Write 800-1500 words for the description field.
- Include sections: brief company/role intro, Responsibilities (8-15 bullet points), Requirements (6-12 bullet points), Nice-to-Have / Plus (3-5 bullet points).
- Use realistic Jordanian context: mention JOD for any salary references, reference Jordanian universities (Hashemite University, University of Jordan, Jordan University of Science and Technology, Yarmouk University, German Jordanian University).
- For finance/banking roles: reference CBJ (Central Bank of Jordan) regulations, IFRS standards, or local compliance frameworks where relevant.
- Mix English with occasional Arabic terms naturally (e.g., company name in Arabic, "المقر الرئيسي في عمّان", department names).
- Vary sentence structure — do NOT start every bullet with a verb.
- Include 2-3 soft skills (communication, teamwork, problem-solving).
- For entry-level: emphasize willingness to learn, fresh graduate friendly, training provided.
- For junior-level: emphasize 1-3 years experience, specific technical skills.
- For mid-level: emphasize leadership potential, mentoring junior staff, project ownership.

OUTPUT FORMAT — return ONLY a valid JSON object with exactly these fields:
{{
  "title": "{role_title}",
  "company": "{company['name_en']}",
  "location": "{location}",
  "date_posted": "<random date in April or May 2026, format YYYY-MM-DD>",
  "career_level": "{career_level_str}",
  "years_experience": "{years_exp}",
  "degree": "<appropriate degree requirement>",
  "industry": "{industry}",
  "description": "<the full 800-1500 word job description>"
}}

Return ONLY the JSON object. No markdown, no code fences, no explanation."""


def parse_json_response(text: str) -> dict | None:
    """Extract JSON from Gemini response, handling markdown fences."""
    # Try direct parse first
    text = text.strip()
    if text.startswith("```"):
        m = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
        if m:
            text = m.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Try to find JSON object in the text
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except json.JSONDecodeError:
                return None
    return None


def get_company_for_posting(sector: str, named_companies: list[dict],
                            idx: int) -> dict:
    """Pick a company for a posting — alternating named and organic."""
    sector_named = [c for c in named_companies
                    if c["id"] in NAMED_COMPANY_SECTORS.get(sector, [])]
    organic = ORGANIC_COMPANIES.get(sector, [])
    # Also allow cross-sector named companies occasionally
    # (tech roles at banks, biz roles at tech companies)
    cross_sector = [c for c in named_companies
                    if c["id"] not in NAMED_COMPANY_SECTORS.get(sector, [])]

    pool = []
    # 50% named companies from sector
    pool.extend(sector_named * 3)
    # 30% organic
    pool.extend(organic * 2)
    # 20% cross-sector (tech at bank, biz at tech firm)
    pool.extend(cross_sector)

    if not pool:
        pool = sector_named or organic
    company = pool[idx % len(pool)]
    # Convert named company format to match organic format
    if "name_en" not in company:
        return {
            "name_en": company.get("name_en", ""),
            "name_ar": company.get("name_ar", ""),
            "industry": company.get("description", "")[:60],
        }
    return company


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", type=int, default=0,
                        help="Generate only N test postings")
    args = parser.parse_args()

    # Load data
    with open(GAP_SPEC, encoding="utf-8") as f:
        gap_spec = json.load(f)
    with open(COMPANIES_FILE, encoding="utf-8") as f:
        named_companies = json.load(f)

    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    # Build generation queue in priority order
    priority_order = [
        ("business_finance", "entry"),
        ("tech", "entry"),
        ("tech", "junior"),
        ("business_finance", "junior"),
        ("business_finance", "mid"),
        ("tech", "mid"),
    ]

    queue = []
    for sector, seniority in priority_order:
        gap = next((g for g in gap_spec["gaps"]
                     if g["sector"] == sector and g["seniority_level"] == seniority), None)
        if gap and gap["count"] > 0:
            queue.append((sector, seniority, gap["count"]))

    if args.test:
        # Test mode: 1 biz/entry, 1 tech/entry, 1 biz/mid
        test_cells = [
            ("business_finance", "entry", 1),
            ("tech", "entry", 1),
            ("business_finance", "mid", 1),
        ]
        queue = test_cells
        print(f"=== TEST MODE: generating {args.test} postings ===\n")

    total = sum(count for _, _, count in queue)
    print(f"Generating {total} synthetic postings across {len(queue)} cells.\n")

    generated = 0
    failed = 0
    results = []

    skipped_last = False
    for sector, seniority, count in queue:
        roles = ROLE_FAMILIES[sector][seniority]
        print(f"\n--- {sector}/{seniority}: {count} postings ---")

        for i in range(count):
            idx = generated + i
            role_title = roles[i % len(roles)]
            company = get_company_for_posting(sector, named_companies, idx)
            location = random.choice(LOCATIONS)
            opening_style = OPENING_STYLES[idx % len(OPENING_STYLES)]
            career_level_str = CAREER_LEVEL_STRINGS[seniority]
            years_exp = random.choice(YEARS_EXP[seniority])

            # Generate a random date in [today - 30 days, today]
            today = datetime(2026, 5, 8)
            random_days = random.randint(0, 30)
            date_posted = (today - timedelta(days=random_days)).strftime("%Y-%m-%d")

            prompt = build_prompt(
                sector, seniority, role_title, company, location,
                opening_style, career_level_str, years_exp,
            )

            post_id = f"synthetic_{sector}_{seniority}_{i+1:03d}"

            # Resume support: skip if file already exists
            fp = OUTPUT_DIR / f"{post_id}.json"
            if fp.exists() and not args.test:
                with open(fp, encoding="utf-8") as f:
                    existing = json.load(f)
                wc = len(existing.get("description", "").split())
                print(f"  [{generated+1:3d}/{total}] {post_id:45s} SKIP (exists, {wc}w)")
                results.append(existing)
                generated += 1
                skipped_last = True
                continue

            # If we just came out of a skip streak, wait before first API call
            if skipped_last:
                print(f"  [resuming after skips — waiting {DELAY_SECONDS}s]")
                time.sleep(DELAY_SECONDS)
                skipped_last = False

            print(f"  [{generated+1:3d}/{total}] {post_id:45s} {role_title[:35]:35s} @ {company['name_en'][:25]}", end="", flush=True)

            MAX_RETRIES = 2
            best_data = None
            best_words = 0

            for attempt in range(1 + MAX_RETRIES):
                try:
                    cur_prompt = prompt
                    if attempt > 0 and best_words > 0 and best_words < 800:
                        # Retry for short description
                        cur_prompt = prompt + (
                            "\n\nIMPORTANT: The description MUST be at least 850 words. "
                            "Include more detail in the Responsibilities and Requirements "
                            "sections. Add specific tools, technologies, and processes."
                        )
                    response = client.models.generate_content(
                        model=MODEL,
                        contents=cur_prompt,
                    )
                    data = parse_json_response(response.text)

                    if data and "description" in data:
                        desc_words = len(data["description"].split())
                        if desc_words > best_words:
                            best_data = data
                            best_words = desc_words
                        if desc_words >= 800:
                            break  # Good enough
                        else:
                            print(f"  SHORT({desc_words}w)", end="", flush=True)
                    else:
                        print(f"  PARSE_FAIL", end="", flush=True)
                except Exception as e:
                    err_str = str(e)
                    if "429" in err_str or "RESOURCE_EXHAUSTED" in err_str:
                        backoff = 30 * (attempt + 1)  # 30s, 60s, 90s
                        print(f"  429_WAIT({backoff}s)", end="", flush=True)
                        time.sleep(backoff)
                        continue
                    if "503" in err_str or "UNAVAILABLE" in err_str or "overloaded" in err_str.lower():
                        backoff = 20 * (attempt + 1)  # 20s, 40s
                        print(f"  503_RETRY({backoff}s)", end="", flush=True)
                        time.sleep(backoff)
                        continue
                    print(f"  ERR({err_str[:60]})", end="", flush=True)

                if attempt < MAX_RETRIES:
                    time.sleep(DELAY_SECONDS + 5)  # extra buffer on retries

            if best_data and "description" in best_data:
                # Build full JSON — override career_level to standardized value
                posting = {
                    "id": post_id,
                    "source": "synthetic",
                    "url": "",
                    "title": best_data.get("title", role_title),
                    "company": best_data.get("company", company["name_en"]),
                    "location": best_data.get("location", location),
                    "date_posted": date_posted,
                    "ref_number": "",
                    "career_level": career_level_str,
                    "years_experience": best_data.get("years_experience", years_exp),
                    "degree": best_data.get("degree", ""),
                    "industry": best_data.get("industry", ""),
                    "description": best_data["description"],
                    "scraped_at": now,
                    # Pre-set classification fields
                    "sector": sector,
                    "seniority_level": seniority,
                    "role_family": role_title.lower().replace(" ", "_")[:30],
                    "confidence": 1.0,
                }

                fp = OUTPUT_DIR / f"{post_id}.json"
                with open(fp, "w", encoding="utf-8") as f:
                    json.dump(posting, f, ensure_ascii=False, indent=2)

                flag = "" if best_words >= 800 else f" [UNDER:{best_words}w]"
                print(f"  OK ({best_words} words){flag}")
                results.append(posting)
            else:
                print(f"  FAILED")
                failed += 1

            generated += 1
            if generated < total:
                time.sleep(DELAY_SECONDS)

    # Summary
    print(f"\n{'='*60}")
    print(f"GENERATION COMPLETE")
    print(f"{'='*60}")
    print(f"  Total generated: {len(results)}")
    print(f"  Failed:          {failed}")
    print(f"  Output dir:      {OUTPUT_DIR}")

    if results:
        from collections import Counter
        cell_counts = Counter(f"{r['sector']}/{r['seniority_level']}" for r in results)
        print(f"\n  By cell:")
        for cell, c in sorted(cell_counts.items()):
            print(f"    {cell:30s}: {c}")

        word_counts = [len(r["description"].split()) for r in results]
        print(f"\n  Description word counts:")
        print(f"    Min: {min(word_counts)}, Max: {max(word_counts)}, Avg: {sum(word_counts)//len(word_counts)}")


if __name__ == "__main__":
    main()
