"""
Stage 2b — Filter classified jobs and report gaps vs target distribution.

Reads:  data/processed/jobs_classified.json
Drops:  seniority_level == "senior" (out of scope)
        sector == "other" (not in our two target sectors)
Reports gap vs target distribution and outputs gap spec for Stage 3.

Target distribution (150 total):
  Tech:            35 entry + 25 junior + 15 mid = 75
  Business/Finance: 40 entry + 20 junior + 15 mid = 75
"""

import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
CLASSIFIED = BASE_DIR / "data" / "processed" / "jobs_classified.json"
FILTERED_OUT = BASE_DIR / "data" / "processed" / "jobs_filtered.json"
GAP_SPEC_OUT = BASE_DIR / "data" / "processed" / "synthetic_gap_spec.json"

# Target distribution
TARGET = {
    ("tech", "entry"): 35,
    ("tech", "junior"): 25,
    ("tech", "mid"): 15,
    ("business_finance", "entry"): 40,
    ("business_finance", "junior"): 20,
    ("business_finance", "mid"): 15,
}


def main():
    with open(CLASSIFIED, encoding="utf-8") as f:
        all_jobs = json.load(f)

    print(f"Loaded {len(all_jobs)} classified postings.\n")

    # --- Filter ---
    kept = []
    dropped_senior = []
    dropped_other = []
    dropped_low_conf = []

    for job in all_jobs:
        sector = job.get("sector", "other")
        seniority = job.get("seniority_level", "unknown")
        confidence = job.get("confidence", 0.0)

        if seniority == "senior":
            dropped_senior.append(job)
        elif sector == "other":
            dropped_other.append(job)
        elif confidence < 0.6:
            dropped_low_conf.append(job)
        else:
            # Map "unknown" seniority to "entry" as a conservative default
            if seniority == "unknown":
                job["seniority_level"] = "entry"
                seniority = "entry"
            kept.append(job)

    print(f"--- Filtering results ---")
    print(f"  Kept:                {len(kept)}")
    print(f"  Dropped (senior):    {len(dropped_senior)}")
    print(f"  Dropped (other):     {len(dropped_other)}")
    print(f"  Dropped (low conf):  {len(dropped_low_conf)}")
    print()

    # --- Count by sector × seniority ---
    from collections import Counter
    counts = Counter()
    for job in kept:
        key = (job["sector"], job["seniority_level"])
        counts[key] += 1

    print(f"--- Kept postings: sector × seniority ---")
    print(f"  {'':20s} {'entry':>6s} {'junior':>7s} {'mid':>5s} {'total':>6s}")
    for sector in ["tech", "business_finance"]:
        e = counts.get((sector, "entry"), 0)
        j = counts.get((sector, "junior"), 0)
        m = counts.get((sector, "mid"), 0)
        t = e + j + m
        print(f"  {sector:20s} {e:6d} {j:7d} {m:5d} {t:6d}")
    print()

    # --- Gap analysis ---
    print(f"--- Gap vs target ---")
    print(f"  {'Bucket':30s} {'Have':>5s} {'Need':>5s} {'Gap':>5s}")
    gap_spec = []
    total_gap = 0
    for (sector, seniority), target in sorted(TARGET.items()):
        have = counts.get((sector, seniority), 0)
        gap = max(0, target - have)
        total_gap += gap
        status = "✅" if gap == 0 else f"need {gap}"
        print(f"  {sector + '/' + seniority:30s} {have:5d} {target:5d} {gap:5d}  {status}")
        if gap > 0:
            gap_spec.append({
                "sector": sector,
                "seniority_level": seniority,
                "count": gap,
            })

    print(f"\n  Total postings to generate: {total_gap}")
    print(f"  Total final dataset: {len(kept) + total_gap}")
    print()

    # --- Save filtered postings ---
    with open(FILTERED_OUT, "w", encoding="utf-8") as f:
        json.dump(kept, f, ensure_ascii=False, indent=2)
    print(f"Saved {len(kept)} filtered postings → {FILTERED_OUT}")

    # --- Save gap spec ---
    with open(GAP_SPEC_OUT, "w", encoding="utf-8") as f:
        json.dump({
            "target_total": 150,
            "current_real": len(kept),
            "synthetic_needed": total_gap,
            "gaps": gap_spec,
        }, f, ensure_ascii=False, indent=2)
    print(f"Saved gap spec → {GAP_SPEC_OUT}")

    # --- Show dropped postings for manual review ---
    if dropped_senior:
        print(f"\n--- Dropped (senior) ---")
        for j in dropped_senior:
            print(f"  {j.get('title','?')[:50]:50s}  {j.get('career_level','')[:30]}")

    if dropped_low_conf:
        print(f"\n--- Dropped (low confidence) ---")
        for j in dropped_low_conf:
            print(f"  {j.get('title','?')[:50]:50s}  conf={j.get('confidence',0)}")


if __name__ == "__main__":
    main()
