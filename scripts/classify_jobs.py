"""
Stage 2 — Rule-based classification of scraped job postings.

Uses career_level field (from Akhtaboot) + title/industry keywords
for fast, offline classification without API calls.

LLM classification kept as optional --llm flag for refinement when quota allows.

Output:
  data/processed/jobs_classified.json     — all postings with tags
  data/processed/jobs_low_confidence.json — postings with confidence < 0.6
"""

import glob
import json
import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import unquote

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIRS = [
    BASE_DIR / "data" / "raw" / "akhtaboot",
    BASE_DIR / "data" / "raw" / "bayt",
    BASE_DIR / "data" / "raw" / "manual",
    BASE_DIR / "data" / "raw" / "synthetic",
]
OUT_CLASSIFIED = BASE_DIR / "data" / "processed" / "jobs_classified.json"
OUT_LOW_CONF = BASE_DIR / "data" / "processed" / "jobs_low_confidence.json"


# ---------------------------------------------------------------------------
# Seniority mapping from Akhtaboot career_level field
# ---------------------------------------------------------------------------
SENIORITY_RULES = [
    (["entry level", "fresh graduate", "student"], "entry"),
    (["internship", "intern"], "entry"),
    (["junior"], "junior"),
    (["mid career", "mid-career", "intermediate", "experienced non manager", "experienced non-manager"], "mid"),
    (["senior", "manager", "management", "director", "executive"], "senior"),
]


def classify_seniority(career_level: str, title: str, years_exp: str) -> tuple[str, float]:
    """Classify seniority from career_level + title + years_experience."""
    cl = career_level.strip().lower()
    tl = title.strip().lower()

    # 1. Strong prior: career_level field
    if cl:
        for keywords, level in SENIORITY_RULES:
            if any(k in cl for k in keywords):
                return level, 0.95

    # 2. Title keywords
    if any(k in tl for k in ["intern", "internship", "trainee", "fresh graduate"]):
        return "entry", 0.85
    if "junior" in tl or "jr " in tl or "jr." in tl:
        return "junior", 0.85
    if any(k in tl for k in ["senior", "sr ", "sr.", "lead", "principal", "director", "manager", "head of"]):
        return "senior", 0.85

    # 3. Years of experience field
    if years_exp:
        # Try to extract numbers
        nums = re.findall(r"\d+", years_exp)
        if nums:
            min_yr = int(nums[0])
            if min_yr <= 1:
                return "entry", 0.7
            elif min_yr <= 3:
                return "junior", 0.7
            elif min_yr <= 6:
                return "mid", 0.7
            else:
                return "senior", 0.7

    return "unknown", 0.4


# ---------------------------------------------------------------------------
# Sector classification
# ---------------------------------------------------------------------------
TECH_KEYWORDS = [
    "software", "developer", "engineer", "programming", "coding",
    "data analyst", "data scientist", "data engineer",
    "ict", "information technology",
    "devops", "sysadmin", "system admin", "network",
    "cybersecurity", "security analyst",
    "qa ", "quality assurance", "tester", "testing",
    "web developer", "frontend", "backend", "fullstack", "full stack",
    "mobile developer", "android", "ios developer",
    "ui/ux", "ux design", "ui design",
    "graphic design", "digital design",
    "scada", "automation", "plc", "embedded",
    "cloud", "aws", "azure", "database", "dba",
    "ai ", "machine learning", "artificial intelligence",
    "telecom", "telecommunications",
]

BIZ_KEYWORDS = [
    "accountant", "accounting", "finance", "financial",
    "marketing", "digital marketing", "social media",
    "sales", "business development",
    "hr ", "human resources", "recruitment", "talent",
    "procurement", "purchasing", "supply chain",
    "logistics", "operations manager", "operations officer",
    "business analyst", "business admin",
    "bank", "banking", "investment",
    "audit", "auditor", "compliance",
    "consulting", "consultant",
    "project manager",  # in corporate context
    "accounts payable", "accounts receivable", "payroll",
    "tax assistant", "tax analyst", "treasury",
    "credit officer", "credit analyst", "loan",
    "customer service", "branch service", "teller",
    "budget analyst", "cost accountant",
    "office manager", "facilities coordinator",
    "insurance operations", "trade finance",
    "risk management", "regulatory compliance",
]

EDUCATION_KEYWORDS = [
    "teacher", "instructor", "lecturer", "professor",
    "school", "education", "academic", "curriculum",
    "counselor", "tutor",
]

HEALTHCARE_KEYWORDS = [
    "nurse", "doctor", "physician", "medical",
    "hospital", "health", "biomedical", "pharmacy",
    "physiotherapy", "clinical",
]


def classify_sector(title: str, industry: str, description: str) -> tuple[str, str, float]:
    """
    Classify sector and role_family from title + industry + description.
    Returns (sector, role_family, confidence).
    """
    tl = title.strip().lower()
    ind = industry.strip().lower()
    desc = description.strip().lower()[:500]
    combined = f"{tl} {ind} {desc}"

    # Decode URL-encoded titles
    if "%D" in title or "%d" in title:
        tl = unquote(title).lower()
        combined = f"{tl} {ind} {desc}"

    # --- Check if title is strongly tech (overrides industry) ---
    title_is_tech = any(k in tl for k in [
        "software", "developer", ".net", "data analyst", "data scientist",
        "qa ", "tester", "devops", "cybersecurity", "dlp", "data loss",
        "mobile engineer", "mobile software", "frontend", "backend",
        "cloud", "sysadmin", "system admin", "network engineer", "network support",
        "security analyst", "it support", "help desk", "database admin",
    ])
    title_is_biz = any(k in tl for k in [
        "accountant", "finance officer", "finance assistant", "financial analyst",
        "credit", "sales", "marketing",
        "hr officer", "hr assistant", "procurement", "logistics", "business analyst",
        "audit", "compliance", "complaints", "accounts payable", "accounts receivable",
        "payroll", "tax assistant", "treasury", "teller", "customer service",
        "branch service", "budget analyst", "office manager", "facilities",
        "insurance operations", "trade finance", "risk management",
        "loan processing", "banking operations",
    ])

    # --- Industry field: strong prior, but title can override ---
    if any(k in ind for k in ["information technology", "telecom", "software"]):
        sector = "tech"
        conf = 0.9
    elif any(k in ind for k in ["banking", "finance", "accounting", "insurance"]):
        # Banking industry — but tech roles in banks are still tech
        if title_is_tech:
            sector = "tech"
            conf = 0.9
        else:
            sector = "business_finance"
            conf = 0.9
    elif any(k in ind for k in ["education", "school", "academic", "edtech"]):
        # Education industry — but biz roles at EdTech are still biz
        if title_is_biz:
            sector = "business_finance"
            conf = 0.85
        elif title_is_tech:
            sector = "tech"
            conf = 0.85
        else:
            sector = "other"
            conf = 0.9
    elif any(k in ind for k in ["healthcare", "medical", "hospital"]):
        sector = "other"
        conf = 0.9
    elif any(k in ind for k in ["pharmaceutical"]):
        # Pharma/corporate — biz roles (accountant, HR, etc.) are business_finance
        if title_is_biz:
            sector = "business_finance"
            conf = 0.85
        elif title_is_tech:
            sector = "tech"
            conf = 0.85
        else:
            sector = "other"
            conf = 0.9
    elif any(k in ind for k in ["non-profit", "ngo", "humanitarian", "social services",
                                  "government", "international development"]):
        # NGO industry — classify by title, but with "other" as default
        # Override to tech/biz if the TITLE matches
        title_tech = sum(1 for k in TECH_KEYWORDS if k in tl)
        title_biz = sum(1 for k in BIZ_KEYWORDS if k in tl)
        if title_is_tech:
            sector = "tech"
            conf = 0.7
        elif title_is_biz or title_biz >= 1:
            sector = "business_finance"
            conf = 0.8
        elif title_tech >= 2:
            sector = "tech"
            conf = 0.7
        else:
            sector = "other"
            conf = 0.8
    else:
        # No industry field — use title-focused classification
        # Priority: check title keywords first, then description
        title_tech = sum(1 for k in TECH_KEYWORDS if k in tl)
        title_biz = sum(1 for k in BIZ_KEYWORDS if k in tl)
        title_edu = sum(1 for k in EDUCATION_KEYWORDS if k in tl)
        title_health = sum(1 for k in HEALTHCARE_KEYWORDS if k in tl)

        # Description as secondary signal (lower weight)
        desc_tech = sum(1 for k in TECH_KEYWORDS if k in desc) * 0.3
        desc_biz = sum(1 for k in BIZ_KEYWORDS if k in desc) * 0.3

        scores = {
            "tech": title_tech + desc_tech,
            "business_finance": title_biz + desc_biz,
            "other_edu": title_edu,
            "other_health": title_health,
        }
        best = max(scores, key=scores.get)
        best_val = scores[best]

        if best_val == 0:
            sector = "other"
            conf = 0.5
        elif best in ("other_edu", "other_health"):
            sector = "other"
            conf = min(0.9, 0.6 + best_val * 0.1)
        else:
            sector = best
            conf = min(0.9, 0.6 + best_val * 0.1)

    # --- Role family ---
    role_family = infer_role_family(tl)

    return sector, role_family, conf


# ---------------------------------------------------------------------------
# Role family inference
# ---------------------------------------------------------------------------
ROLE_PATTERNS = [
    (r"software\s*(developer|engineer)", "software_engineer"),
    (r"data\s*(analyst|scientist|engineer)", "data_analyst"),
    (r"(web|frontend|backend|full.?stack)\s*developer", "web_developer"),
    (r"qa|quality\s*assurance|tester", "qa_tester"),
    (r"(graphic|digital)\s*design", "graphic_designer"),
    (r"\bict\b|\bit\s+(supervisor|manager|officer|admin)", "it_specialist"),
    (r"scada|automation\s*engineer", "automation_engineer"),
    (r"network\s*(engineer|admin)", "network_engineer"),
    (r"cybersecurity|security\s*analyst", "security_analyst"),
    (r"accountant|accounting", "accountant"),
    (r"finance\s*(officer|analyst|manager)", "finance_officer"),
    (r"marketing|digital\s*marketing", "marketing_specialist"),
    (r"sales\s*(manager|officer|specialist|representative)", "sales_representative"),
    (r"human\s*resources|hr\s*(officer|assistant|manager)", "hr_specialist"),
    (r"procurement|purchasing", "procurement_officer"),
    (r"logistics|supply\s*chain", "logistics_officer"),
    (r"operations\s*manager", "operations_manager"),
    (r"business\s*analyst", "business_analyst"),
    (r"project\s*(manager|officer|coordinator|leader)", "project_manager"),
    (r"teacher|instructor", "teacher"),
    (r"nurse|nursing", "nurse"),
    (r"doctor|physician", "doctor"),
    (r"counselor", "counselor"),
    (r"volunteer", "volunteer"),
    (r"intern", "intern"),
    (r"communication", "communications_officer"),
    (r"coordinator", "coordinator"),
]


def infer_role_family(title_lower: str) -> str:
    """Infer role_family from job title."""
    for pattern, family in ROLE_PATTERNS:
        if re.search(pattern, title_lower):
            return family
    # Fallback: snake_case the title
    clean = re.sub(r"[^a-z\s]", "", title_lower).strip()
    return "_".join(clean.split()[:3]) if clean else "unknown"


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    # Load all raw postings
    all_postings = []
    for raw_dir in RAW_DIRS:
        for fp in sorted(glob.glob(str(raw_dir / "*.json"))):
            with open(fp, encoding="utf-8") as f:
                all_postings.append(json.load(f))

    print(f"Loaded {len(all_postings)} raw postings for classification.\n")

    classified = []
    low_confidence = []

    for i, posting in enumerate(all_postings, 1):
        title = posting.get("title", "")
        career_level = posting.get("career_level", "")
        years_exp = posting.get("years_experience", "")
        industry = posting.get("industry", "")
        description = posting.get("description", "")

        # Decode URL-encoded title for display
        display_title = unquote(title)[:50] if "%D" in title else title[:50]

        # Classify
        seniority, sen_conf = classify_seniority(career_level, title, years_exp)
        sector, role_family, sec_conf = classify_sector(title, industry, description)

        confidence = round(min(sen_conf, sec_conf), 2)

        tagged = {**posting}
        tagged["sector"] = sector
        tagged["seniority_level"] = seniority
        tagged["role_family"] = role_family
        tagged["confidence"] = confidence

        classified.append(tagged)
        if confidence < 0.6:
            low_confidence.append(tagged)

        icon = {"tech": "T", "business_finance": "B", "other": "O"}.get(sector, "?")
        flag = " ⚠LOW" if confidence < 0.6 else ""
        print(f"  [{i:2d}/{len(all_postings)}] [{icon}] {sector:18s} / {seniority:7s} / {role_family:25s}  conf={confidence}  {display_title}{flag}")

    # Save
    OUT_CLASSIFIED.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_CLASSIFIED, "w", encoding="utf-8") as f:
        json.dump(classified, f, ensure_ascii=False, indent=2)
    with open(OUT_LOW_CONF, "w", encoding="utf-8") as f:
        json.dump(low_confidence, f, ensure_ascii=False, indent=2)

    # Summary
    print(f"\n{'='*60}")
    print(f"CLASSIFICATION COMPLETE")
    print(f"{'='*60}")
    print(f"  Total classified:  {len(classified)}")
    print(f"  Low confidence:    {len(low_confidence)}")

    sector_counts = Counter(p["sector"] for p in classified)
    seniority_counts = Counter(p["seniority_level"] for p in classified)
    role_counts = Counter(p["role_family"] for p in classified)

    print(f"\n  --- Sector ---")
    for s, c in sector_counts.most_common():
        print(f"    {s:20s}: {c}")

    print(f"\n  --- Seniority ---")
    for s, c in seniority_counts.most_common():
        print(f"    {s:12s}: {c}")

    print(f"\n  --- Top 10 role families ---")
    for r, c in role_counts.most_common(10):
        print(f"    {r:30s}: {c}")

    # Cross-tab: sector × seniority
    print(f"\n  --- Sector × Seniority (in-scope only) ---")
    print(f"  {'':20s} {'entry':>6s} {'junior':>7s} {'mid':>5s} {'senior':>7s} {'unkn':>5s} {'total':>6s}")
    for sector in ["tech", "business_finance", "other"]:
        row = {s: 0 for s in ["entry", "junior", "mid", "senior", "unknown"]}
        for p in classified:
            if p["sector"] == sector:
                row[p["seniority_level"]] = row.get(p["seniority_level"], 0) + 1
        total = sum(row.values())
        print(f"  {sector:20s} {row['entry']:6d} {row['junior']:7d} {row['mid']:5d} {row['senior']:7d} {row['unknown']:5d} {total:6d}")

    print(f"\nSaved to:")
    print(f"  {OUT_CLASSIFIED}")
    print(f"  {OUT_LOW_CONF}")


if __name__ == "__main__":
    main()
