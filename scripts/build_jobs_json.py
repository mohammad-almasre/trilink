"""Build unified jobs.json from classified postings — in-scope only."""
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
CLASSIFIED = BASE_DIR / "data" / "processed" / "jobs_classified.json"
OUTPUT = BASE_DIR / "data" / "processed" / "jobs.json"

classified = json.loads(CLASSIFIED.read_text(encoding="utf-8"))

in_scope = [p for p in classified
            if p["sector"] in ("tech", "business_finance")
            and p["seniority_level"] in ("entry", "junior", "mid")]

# Sort by sector, seniority, id
order = {"tech": 0, "business_finance": 1}
sen_order = {"entry": 0, "junior": 1, "mid": 2}
in_scope.sort(key=lambda p: (order.get(p["sector"], 9), sen_order.get(p["seniority_level"], 9), p.get("id", "")))

OUTPUT.write_text(json.dumps(in_scope, ensure_ascii=False, indent=2), encoding="utf-8")

print(f"Saved {len(in_scope)} postings to {OUTPUT}")
real = [p for p in in_scope if p.get("source") != "synthetic"]
synth = [p for p in in_scope if p.get("source") == "synthetic"]
print(f"  Real: {len(real)}, Synthetic: {len(synth)}")

wc = [len(p.get("description", "").split()) for p in in_scope]
print(f"  Word counts: min={min(wc)}, max={max(wc)}, avg={sum(wc)//len(wc)}")
under = sum(1 for w in wc if w < 800)
print(f"  Under 800w: {under}" if under else "  All >= 800 words")

print("\nCell distribution:")
for sector in ["tech", "business_finance"]:
    for sen in ["entry", "junior", "mid"]:
        c = sum(1 for p in in_scope if p["sector"] == sector and p["seniority_level"] == sen)
        print(f"  {sector}/{sen}: {c}")
