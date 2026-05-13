"""
Stage 3 — Build unified jobs.json from classified postings.

Reads jobs_classified.json, filters to in-scope postings (tech + business_finance,
seniority = entry/junior/mid), and writes the final dataset.

For synthetic postings, uses their pre-assigned sector/seniority (ground truth).
For real postings, uses the classifier's output.

Output:
  data/processed/jobs.json  — all in-scope postings (target: 150)
"""

import json
import sys
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
CLASSIFIED = BASE_DIR / "data" / "processed" / "jobs_classified.json"
OUTPUT = BASE_DIR / "data" / "processed" / "jobs.json"

IN_SCOPE_SECTORS = {"tech", "business_finance"}
IN_SCOPE_SENIORITY = {"entry", "junior", "mid"}


def main():
    with open(CLASSIFIED, encoding="utf-8") as f:
        all_postings = json.load(f)

    print(f"Loaded {len(all_postings)} classified postings.\n")

    # For synthetic postings, restore ground-truth sector/seniority from their ID
    for p in all_postings:
        if p.get("source") == "synthetic" and p.get("id", "").startswith("synthetic_"):
            parts = p["id"].split("_")
            # synthetic_business_finance_entry_001 or synthetic_tech_junior_003
            if "business_finance" in p["id"]:
                p["sector"] = "business_finance"
                sen_part = parts[4]  # entry/junior/mid
            else:
                p["sector"] = "tech"
                sen_part = parts[2]  # entry/junior/mid
            if sen_part in IN_SCOPE_SENIORITY:
                p["seniority_level"] = sen_part

    # Filter to in-scope
    in_scope = [
        p for p in all_postings
        if p.get("sector") in IN_SCOPE_SECTORS
        and p.get("seniority_level") in IN_SCOPE_SENIORITY
    ]

    print(f"In-scope postings: {len(in_scope)}\n")

    # Save
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT, "w", encoding="utf-8") as f:
        json.dump(in_scope, f, ensure_ascii=False, indent=2)

    # Summary
    sector_sen = Counter()
    source_counts = Counter()
    for p in in_scope:
        sector_sen[(p["sector"], p["seniority_level"])] += 1
        source_counts[p.get("source", "scraped")] += 1

    print(f"{'='*60}")
    print(f"UNIFIED DATASET BUILT")
    print(f"{'='*60}")
    print(f"  Total in-scope:   {len(in_scope)}")
    print(f"  By source:        {dict(source_counts)}")

    print(f"\n  --- Sector × Seniority ---")
    print(f"  {'':20s} {'entry':>6s} {'junior':>7s} {'mid':>5s} {'total':>6s}")
    for sector in ["tech", "business_finance"]:
        e = sector_sen.get((sector, "entry"), 0)
        j = sector_sen.get((sector, "junior"), 0)
        m = sector_sen.get((sector, "mid"), 0)
        t = e + j + m
        print(f"  {sector:20s} {e:6d} {j:7d} {m:5d} {t:6d}")

    total_e = sum(v for (s, l), v in sector_sen.items() if l == "entry")
    total_j = sum(v for (s, l), v in sector_sen.items() if l == "junior")
    total_m = sum(v for (s, l), v in sector_sen.items() if l == "mid")
    print(f"  {'TOTAL':20s} {total_e:6d} {total_j:7d} {total_m:5d} {total_e+total_j+total_m:6d}")

    print(f"\nSaved to: {OUTPUT}")


if __name__ == "__main__":
    main()
