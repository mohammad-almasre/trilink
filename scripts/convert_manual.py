"""
Convert manual job postings from _WORKING.md to individual JSON files
matching the schema used by data/raw/akhtaboot/ files.
"""

import json
import re
import sys
from pathlib import Path
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
INPUT_FILE = BASE_DIR / "data" / "raw" / "manual" / "_WORKING.md"
OUTPUT_DIR = BASE_DIR / "data" / "raw" / "manual"

CAREER_LEVEL_MAP = {
    "entry": "Entry Level",
    "junior": "Junior",
    "mid": "Mid Career",
}

# Company slug mapping
COMPANY_SLUGS = {
    "Aramex": "aramex",
    "Tamatem": "tamatem",
    "Zain Jordan": "zain_jordan",
    "Umniah": "umniah",
    "Jordan Commercial Bank": "jordan_commercial_bank",
    "Bank of Jordan": "bank_of_jordan",
    "Arab Bank": "arab_bank",
    "Capital Bank": "capital_bank",
    "Jo Academy": "jo_academy",
}


def parse_field(text: str, field_name: str) -> str:
    """Extract a field value from markdown text."""
    pattern = rf"\*\*{re.escape(field_name)}:\*\*\s*(.+)"
    m = re.search(pattern, text)
    return m.group(1).strip() if m else ""


def parse_posting(block: str) -> dict | None:
    """Parse a single posting block from the markdown."""
    if "## POSTING" not in block:
        return None

    company = parse_field(block, "Company")
    title = parse_field(block, "Title")
    location = parse_field(block, "Location") or "Amman, Jordan"
    date_posted = parse_field(block, "Date Posted") or "2026-05-07"
    career_level_raw = parse_field(block, "Career Level").lower()
    years_req = parse_field(block, "Years Required")
    degree = parse_field(block, "Degree Required")
    industry = parse_field(block, "Industry")

    # Map career level
    career_level = CAREER_LEVEL_MAP.get(career_level_raw, career_level_raw.title())

    # Extract description — everything after **Description:**
    desc_match = re.search(r"\*\*Description:\*\*\s*\n(.*)", block, re.DOTALL)
    description = desc_match.group(1).strip() if desc_match else ""

    if not company or not title:
        return None

    return {
        "company": company,
        "title": title,
        "location": location,
        "date_posted": date_posted,
        "career_level": career_level,
        "years_experience": years_req,
        "degree": degree,
        "industry": industry,
        "description": description,
    }


def main():
    text = INPUT_FILE.read_text(encoding="utf-8")

    # Split on --- separators
    blocks = re.split(r"\n---\n", text)

    postings = []
    for block in blocks:
        posting = parse_posting(block)
        if posting:
            postings.append(posting)

    print(f"Parsed {len(postings)} postings from _WORKING.md\n")

    # Assign IDs using company slug + per-company counter
    company_counters = {}
    now = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    for posting in postings:
        company = posting["company"]
        slug = COMPANY_SLUGS.get(company, company.lower().replace(" ", "_"))

        company_counters[slug] = company_counters.get(slug, 0) + 1
        idx = f"{company_counters[slug]:03d}"
        post_id = f"manual_{slug}_{idx}"

        json_obj = {
            "id": post_id,
            "source": "manual_collection",
            "url": "",
            "title": posting["title"],
            "company": posting["company"],
            "location": posting["location"],
            "date_posted": posting["date_posted"],
            "ref_number": "",
            "career_level": posting["career_level"],
            "years_experience": posting["years_experience"],
            "degree": posting["degree"],
            "industry": posting["industry"],
            "description": posting["description"],
            "scraped_at": now,
        }

        filename = f"{post_id}.json"
        fp = OUTPUT_DIR / filename
        with open(fp, "w", encoding="utf-8") as f:
            json.dump(json_obj, f, ensure_ascii=False, indent=2)

        print(f"  {filename:45s}  {posting['career_level']:12s}  {posting['company']:25s}  {posting['title'][:40]}")

    # Summary
    print(f"\n{'='*60}")
    print(f"SUMMARY")
    print(f"{'='*60}")
    print(f"  Total files created: {len(postings)}")
    print(f"\n  By company:")
    for slug, count in sorted(company_counters.items()):
        print(f"    {slug:30s}: {count}")

    from collections import Counter
    levels = Counter(p["career_level"] for p in postings)
    print(f"\n  By career level:")
    for level, count in levels.most_common():
        print(f"    {level:20s}: {count}")


if __name__ == "__main__":
    main()
