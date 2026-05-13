"""Pull CVs from HuggingFace datasets and adapt to Jordanian context."""
import requests, json, sys, os, random, hashlib
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from core.config import RAW_CVS_DIR

API_HF = "https://datasets-server.huggingface.co/rows"

# --- Jordanian context ---
JO_UNIVERSITIES = [
    "University of Jordan", "Jordan University of Science and Technology",
    "German Jordanian University", "Princess Sumaya University for Technology",
    "Hashemite University", "Yarmouk University", "Al-Balqa Applied University",
    "Mutah University", "Philadelphia University", "Applied Science Private University",
    "Middle East University", "Isra University", "Amman Arab University",
]
JO_CITIES = ["Amman", "Irbid", "Zarqa", "Aqaba", "Salt", "Madaba", "Mafraq", "Karak"]
JO_COMPANIES = [
    "Aramex", "Hikma Pharmaceuticals", "Orange Jordan", "Zain Jordan",
    "Bank al Etihad", "Estarta Solutions", "Royal Jordanian", "Mawdoo3",
    "Arab Bank", "Jordan Ahli Bank", "Capital Bank", "Umniah",
    "Tamatem Games", "Atypon", "Optimiza", "Extensya", "KADDB",
    "Greater Amman Municipality", "Jo Academy", "Aspire",
]
FIRST_M = ["Omar", "Ahmad", "Mohammad", "Khaled", "Yousef", "Faisal", "Tariq",
           "Hassan", "Ali", "Mahmoud", "Sami", "Nabil", "Rami", "Zaid", "Anas"]
FIRST_F = ["Lina", "Sara", "Dana", "Reem", "Hala", "Noor", "Aya", "Layla",
           "Rana", "Dina", "Maha", "Sana", "Ghada", "Abeer", "Dalal"]
LAST = ["Al-Masri", "Al-Tarawneh", "Al-Zoubi", "Al-Omari", "Al-Rahahleh",
        "Haddad", "Qasem", "Batayneh", "Jaradat", "Smadi", "Obeidat",
        "Rawashdeh", "Ababneh", "Nsour", "Shatnawi", "Awamleh", "Toukan"]

RELEVANT_TITLES = [
    "developer", "engineer", "analyst", "designer", "devops", "data",
    "tester", "qa", "software", "web", "full stack", "backend", "frontend",
    "mobile", "python", "java", "cloud", "database", "network", "security",
    "project", "manager", "marketing", "finance", "account", "hr", "sales",
    "business", "intern", "trainee", "junior", "operations",
]

random.seed(42)


def jo_name():
    g = random.choice(["m", "f"])
    first = random.choice(FIRST_M if g == "m" else FIRST_F)
    last = random.choice(LAST)
    return first, last


def jo_contact(first, last, city=None):
    city = city or random.choice(JO_CITIES)
    domain = random.choice(["gmail.com", "yahoo.com", "outlook.com"])
    return {
        "name": f"{first} {last}",
        "email": f"{first.lower()}.{last.lower().replace('-', '')}@{domain}",
        "phone": f"+962 7{random.randint(7,9)} {random.randint(100,999)} {random.randint(1000,9999)}",
        "location": f"{city}, Jordan",
    }


def is_relevant(row):
    for exp in row.get("experience") or []:
        if isinstance(exp, dict):
            title = (exp.get("title") or "").lower()
            if any(rt in title for rt in RELEVANT_TITLES):
                return True
    return False


def transform_hf(row, idx):
    first, last = jo_name()
    pi = jo_contact(first, last)

    edu_list = row.get("education") or []
    education = []
    for edu in edu_list[:2]:
        if isinstance(edu, dict):
            deg = edu.get("degree") or {}
            education.append({
                "degree": deg.get("level", "BSc"),
                "field": deg.get("field", "Computer Science"),
                "institution": random.choice(JO_UNIVERSITIES),
                "graduation_year": random.randint(2018, 2025),
            })
    if not education:
        education.append({
            "degree": "BSc",
            "field": random.choice(["Computer Science", "Software Engineering",
                                     "Information Technology", "Business Administration"]),
            "institution": random.choice(JO_UNIVERSITIES),
            "graduation_year": random.randint(2019, 2025),
        })

    experience = []
    for exp in (row.get("experience") or [])[:3]:
        if isinstance(exp, dict):
            experience.append({
                "title": exp.get("title", "Software Developer"),
                "company": random.choice(JO_COMPANIES),
                "duration": exp.get("duration", "1 year"),
                "level": exp.get("level", "entry"),
            })
    if not experience:
        experience.append({
            "title": "Software Developer",
            "company": random.choice(JO_COMPANIES),
            "duration": "1 year",
            "level": "entry",
        })

    sk = row.get("skills") or {}
    tech = sk.get("technical") or {}
    prog = [p["name"] for p in (tech.get("programming_languages") or [])
            if isinstance(p, dict) and p.get("name", "Unknown") != "Unknown"][:8]
    fw = [f["name"] for f in (tech.get("frameworks") or [])
          if isinstance(f, dict) and f.get("name", "Unknown") != "Unknown"][:6]
    tools = [t["name"] for t in (tech.get("tools") or [])
             if isinstance(t, dict) and t.get("name", "Unknown") != "Unknown"][:6]
    soft = [s["name"] for s in (sk.get("soft_skills") or [])
            if isinstance(s, dict) and s.get("name", "Unknown") != "Unknown"][:5]
    if not soft:
        soft = ["Communication", "Teamwork", "Problem Solving"]

    title = experience[0]["title"].lower()
    biz_kw = ["market", "sales", "hr", "account", "financ", "business", "operat", "logist", "procure"]
    sector = "business_finance" if any(k in title for k in biz_kw) else "tech"

    n_exp = len(experience)
    seniority = "mid" if n_exp >= 3 else ("junior" if n_exp >= 1 else "entry")

    cv_id = f"cv_{idx:03d}_{hashlib.md5(pi['name'].encode()).hexdigest()[:6]}"
    return {
        "id": cv_id,
        "personal_info": pi,
        "education": education,
        "experience": experience,
        "skills": {
            "programming_languages": prog,
            "frameworks": fw,
            "tools": tools,
            "soft_skills": soft,
        },
        "languages": [
            {"name": "Arabic", "level": "native"},
            {"name": "English", "level": random.choice(["fluent", "advanced", "intermediate"])},
        ],
        "sector": sector,
        "seniority_level": seniority,
        "source": "hehhe89_adapted",
    }


def transform_corpus(row_dict, idx):
    first, last = jo_name()
    pi = jo_contact(first, last)
    domain = row_dict["Domain"]
    seniority_raw = str(row_dict.get("Job_type", "Entry-level")).lower()
    seniority = "mid" if "senior" in seniority_raw else ("junior" if "mid" in seniority_raw else "entry")

    skills_text = str(row_dict.get("Skills and Achievements", ""))
    skill_words = [w.strip() for w in skills_text.split(",") if w.strip()][:8]

    field_map = {"Banking": "Banking & Finance", "Finance": "Finance",
                 "ACCOUNTANT": "Accounting"}
    cv_id = f"cv_{idx:03d}_{hashlib.md5(pi['name'].encode()).hexdigest()[:6]}"
    return {
        "id": cv_id,
        "personal_info": pi,
        "education": [{
            "degree": "BSc",
            "field": field_map.get(domain, "Business Administration"),
            "institution": random.choice(JO_UNIVERSITIES),
            "graduation_year": random.randint(2016, 2024),
        }],
        "experience": [{
            "title": domain.title() + " Specialist",
            "company": random.choice(JO_COMPANIES),
            "duration": f"{random.randint(1,5)} years",
            "level": seniority,
        }],
        "skills": {
            "programming_languages": ["MS Excel", "MS Office"],
            "frameworks": [],
            "tools": skill_words[:4],
            "soft_skills": skill_words[4:8] if len(skill_words) > 4 else ["Communication", "Teamwork"],
        },
        "languages": [
            {"name": "Arabic", "level": "native"},
            {"name": "English", "level": random.choice(["fluent", "advanced"])},
        ],
        "sector": "business_finance",
        "seniority_level": seniority,
        "source": "careercorpus_adapted",
    }


def main():
    # --- Pull from hehhe89 ---
    print("Pulling from hehhe89/resumes...")
    all_rows = []
    for offset in range(0, 500, 100):
        r = requests.get(API_HF, params={
            "dataset": "hehhe89/resumes", "config": "default",
            "split": "train", "offset": offset, "length": 100,
        }, timeout=30)
        rows = [row["row"] for row in r.json().get("rows", [])]
        all_rows.extend(rows)
        print(f"  offset={offset}: +{len(rows)}, total={len(all_rows)}")

    relevant = [r for r in all_rows if is_relevant(r)]
    print(f"Relevant CVs: {len(relevant)}")

    cvs = []
    for i, row in enumerate(relevant[:40]):
        cvs.append(transform_hf(row, i + 1))
    print(f"Transformed {len(cvs)} tech CVs")

    # --- Pull from CareerCorpus ---
    import pandas as pd
    corpus_path = os.getenv("CAREER_CORPUS_XLSX", "").strip()
    if not corpus_path:
        print("Skipping CareerCorpus: set CAREER_CORPUS_XLSX to an .xlsx path to include business/finance CVs")
        df = None
    else:
        df = pd.read_excel(corpus_path)
    if df is not None:
        biz = df[df["Domain"].isin(["Banking", "Finance", "ACCOUNTANT"])].head(15)
        for _, row in biz.iterrows():
            idx = len(cvs) + 1
            cvs.append(transform_corpus(row.to_dict(), idx))
    print(f"After optional CareerCorpus: {len(cvs)} total CVs")

    # --- Stats ---
    from collections import Counter
    sectors = Counter(cv["sector"] for cv in cvs)
    levels = Counter(cv["seniority_level"] for cv in cvs)
    sources = Counter(cv["source"] for cv in cvs)
    print(f"\nSectors: {dict(sectors)}")
    print(f"Levels: {dict(levels)}")
    print(f"Sources: {dict(sources)}")

    # --- Save ---
    outdir = RAW_CVS_DIR
    outdir.mkdir(parents=True, exist_ok=True)
    for cv in cvs:
        path = outdir / f"{cv['id']}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(cv, f, ensure_ascii=False, indent=2)

    print(f"\nSaved {len(cvs)} CV files to {outdir}")
    sample = cvs[0]
    print(f"Sample: {sample['personal_info']['name']} | {sample['experience'][0]['title']} @ {sample['experience'][0]['company']}")
    sample2 = cvs[-1]
    print(f"Sample: {sample2['personal_info']['name']} | {sample2['experience'][0]['title']} @ {sample2['experience'][0]['company']}")


if __name__ == "__main__":
    main()
