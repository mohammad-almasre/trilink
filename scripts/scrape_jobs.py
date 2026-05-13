"""
Stage 1 — Targeted job scraping from Akhtaboot (+ Bayt attempt).

Usage:
    python scripts/scrape_jobs.py                    # full scrape
    python scripts/scrape_jobs.py --test              # test: 1 keyword, max 5 postings
    python scripts/scrape_jobs.py --source akhtaboot  # akhtaboot only
    python scripts/scrape_jobs.py --source bayt        # bayt only
"""

import argparse
import asyncio
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote_plus, urljoin

# Fix Windows console encoding for Arabic text
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from playwright.async_api import async_playwright, TimeoutError as PWTimeout

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
AKHTABOOT_DIR = BASE_DIR / "data" / "raw" / "akhtaboot"
BAYT_DIR = BASE_DIR / "data" / "raw" / "bayt"

SEARCH_QUERIES = [
    "junior data analyst",
    "data analyst",
    "junior software engineer",
    "fresh graduate developer",
    "software engineer",
    "junior accountant",
    "accountant",
    "junior marketing",
    "marketing coordinator",
    "QA tester",
    "quality assurance",
    "business analyst",
    "HR assistant",
    "human resources",
    "digital marketing",
]

AKHTABOOT_BASE = "https://www.akhtaboot.com"
BAYT_BASE = "https://www.bayt.com"

REQUEST_DELAY = 2.0       # seconds between requests (Akhtaboot)
BAYT_DELAY = 5.0           # seconds between requests (Bayt)
BAYT_TIMEOUT_MIN = 20      # time-box for Bayt in minutes
BAYT_MIN_POSTINGS = 30     # abandon Bayt if fewer than this

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def posting_id(url: str) -> str:
    """Derive a stable ID from a URL."""
    return hashlib.md5(url.encode()).hexdigest()[:12]


def save_posting(directory: Path, posting: dict) -> Path:
    """Save a single posting as JSON. Returns the file path."""
    directory.mkdir(parents=True, exist_ok=True)
    pid = posting.get("id", posting_id(posting.get("url", "")))
    fp = directory / f"{pid}.json"
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(posting, f, ensure_ascii=False, indent=2)
    return fp


# ============================= AKHTABOOT ====================================

async def akhtaboot_search_page(page, keyword: str, page_num: int = 1) -> list[dict]:
    """Fetch one page of Akhtaboot search results and return listing stubs."""
    url = (
        f"{AKHTABOOT_BASE}/en/jordan/jobs"
        f"?search[keywords]={quote_plus(keyword)}"
        f"&per_page=50&page={page_num}"
    )
    print(f"  [akhtaboot] Fetching search: keyword='{keyword}' page={page_num}")
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        await page.wait_for_timeout(2000)  # let JS render
    except PWTimeout:
        print(f"  [akhtaboot] Timeout on search page, skipping")
        return []

    # Extract job detail links — they are relative paths like
    # /en/jordan/jobs/amman/166854-SCADA-...
    # Must filter out social share links (facebook, twitter, etc.) and pagination
    all_links = await page.eval_on_selector_all(
        "a[href]",
        """els => els.map(e => e.getAttribute('href'))
                   .filter(h => h && h.startsWith('/en/jordan/jobs/') && /\\/\\d+/.test(h))"""
    )

    stubs = []
    seen_hrefs = set()
    for href in all_links:
        full_url = AKHTABOOT_BASE + href
        if full_url in seen_hrefs:
            continue
        seen_hrefs.add(full_url)
        stubs.append({"url": full_url})

    print(f"  [akhtaboot] Found {len(stubs)} listing links on page {page_num}")
    return stubs


async def akhtaboot_detail(page, url: str) -> dict | None:
    """Scrape a single Akhtaboot job detail page."""
    try:
        await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
        # Wait for h1 to appear (the job title)
        try:
            await page.wait_for_selector("h1", timeout=5_000)
        except PWTimeout:
            pass
        await page.wait_for_timeout(1000)
    except PWTimeout:
        print(f"  [akhtaboot] Timeout on detail page: {url}")
        return None

    # Extract content from the page using line-by-line field parsing
    data = await page.evaluate(r"""() => {
        let title = (document.querySelector('h1') || {}).textContent || '';
        title = title.trim();

        let bodyText = document.body.innerText || '';

        // Split into lines and build a label->value map from "Label:\nValue" patterns
        // Akhtaboot uses a pattern where label and value are on adjacent lines
        let lines = bodyText.split('\n').map(l => l.trim()).filter(l => l);
        let fields = {};
        const labels = {
            'Company': 'company',
            'Industry': 'industry',
            'Job Location': 'location',
            'Career Level': 'career_level',
            'Date Posted': 'date_posted',
            'Ref. Number': 'ref_number',
            'Years of Experience': 'years_experience',
            'Degree': 'degree',
        };

        for (let i = 0; i < lines.length - 1; i++) {
            // Check if this line matches a known label (with or without colon)
            let line = lines[i].replace(/:$/, '').trim();
            if (labels[line]) {
                fields[labels[line]] = lines[i + 1].trim();
            }
        }

        // Extract the job description — everything after "Job Description and Requirements"
        let descStart = bodyText.indexOf('Job Description');
        let descEnd = bodyText.indexOf('Apply Now', descStart > 0 ? descStart : 0);
        if (descEnd < descStart) descEnd = bodyText.length;
        let description = '';
        if (descStart > 0) {
            description = bodyText.substring(descStart, Math.min(descStart + 4000, descEnd > descStart ? descEnd : descStart + 4000));
        } else {
            // Fallback: grab body text after the metadata section
            description = bodyText.substring(0, 4000);
        }

        return {
            title: title,
            ...fields,
            description: description,
        };
    }""")

    if not data:
        print(f"  [akhtaboot] No data from {url}, skipping")
        return None

    # Fallback: extract title from URL if h1 was empty
    if not data.get("title"):
        # URL pattern: .../166877--Shelter-Technical-Assistant-Amman-at--Company
        slug = url.split("/")[-1]
        # Remove ref number prefix and -at-Company suffix
        slug = re.sub(r"^\d+-*", "", slug)
        slug = re.sub(r"-at-.*$", "", slug, flags=re.IGNORECASE)
        data["title"] = slug.replace("-", " ").strip()
        if not data["title"]:
            print(f"  [akhtaboot] No title found on {url}, skipping")
            return None

    # Build the posting object
    posting = {
        "id": posting_id(url),
        "source": "akhtaboot",
        "url": url,
        "title": data.get("title", ""),
        "company": data.get("company", ""),
        "location": data.get("location", ""),
        "date_posted": data.get("date_posted", ""),
        "ref_number": data.get("ref_number", ""),
        "career_level": data.get("career_level", ""),
        "years_experience": data.get("years_experience", ""),
        "degree": data.get("degree", ""),
        "industry": data.get("industry", ""),
        "description": data.get("description", "")[:4000],
        "scraped_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }

    return posting


async def scrape_akhtaboot(*, test_mode: bool = False) -> list[dict]:
    """
    Scrape Akhtaboot Jordan jobs.
    In test mode: 1 keyword, max 5 postings.
    """
    queries = SEARCH_QUERIES[:1] if test_mode else SEARCH_QUERIES
    max_detail = 5 if test_mode else 999

    all_stubs: dict[str, dict] = {}  # url -> stub, for dedup

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        # --- Phase A: collect all listing URLs across keywords ---
        for kw in queries:
            for pg in range(1, 4):  # max 3 pages per keyword
                stubs = await akhtaboot_search_page(page, kw, pg)
                for s in stubs:
                    all_stubs[s["url"]] = s
                if len(stubs) < 10:
                    break  # no more pages
                await asyncio.sleep(REQUEST_DELAY)

        # Also scrape the unfiltered Jordan jobs listing to catch everything
        print("\n  [akhtaboot] Also scraping unfiltered /en/jordan/jobs ...")
        if True:
            max_pages = 2 if test_mode else 5
            for pg in range(1, max_pages + 1):
                url = f"{AKHTABOOT_BASE}/en/jordan/jobs?per_page=50&page={pg}"
                print(f"  [akhtaboot] Fetching unfiltered page {pg}")
                try:
                    await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                    await page.wait_for_timeout(2000)
                except PWTimeout:
                    break

                detail_links = await page.eval_on_selector_all(
                    "a[href]",
                    """els => els.map(e => e.getAttribute('href'))
                               .filter(h => h && h.startsWith('/en/jordan/jobs/') && /\\/\\d+/.test(h))"""
                )
                count_new = 0
                for href in detail_links:
                    full_url = AKHTABOOT_BASE + href
                    if full_url not in all_stubs:
                        all_stubs[full_url] = {"url": full_url}
                        count_new += 1
                print(f"  [akhtaboot] Page {pg}: {count_new} new listings")
                if count_new == 0:
                    break
                await asyncio.sleep(REQUEST_DELAY)

        print(f"\n  [akhtaboot] Total unique listing URLs: {len(all_stubs)}")

        # --- Phase B: scrape detail pages ---
        postings = []
        urls = list(all_stubs.keys())[:max_detail]
        for i, url in enumerate(urls, 1):
            print(f"  [akhtaboot] Detail {i}/{len(urls)}: {url.split('/')[-1][:60]}")
            posting = await akhtaboot_detail(page, url)
            if posting:
                fp = save_posting(AKHTABOOT_DIR, posting)
                postings.append(posting)
                print(f"    -> saved: {posting['title'][:50]} @ {posting.get('company', '?')[:30]}")
            await asyncio.sleep(REQUEST_DELAY)

        await browser.close()

    print(f"\n  [akhtaboot] DONE. Scraped {len(postings)} postings.")
    return postings


# ============================= BAYT =========================================

async def scrape_bayt(*, test_mode: bool = False) -> list[dict]:
    """
    Attempt to scrape Bayt.com Jordan jobs with Playwright.
    Time-boxed to BAYT_TIMEOUT_MIN minutes. Abandons if blocked.
    """
    queries = SEARCH_QUERIES[:2] if test_mode else SEARCH_QUERIES
    start_time = time.time()
    deadline = start_time + BAYT_TIMEOUT_MIN * 60

    postings = []

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)  # headless (non-headless can't spawn in sandbox)
        context = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/125.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
        )
        page = await context.new_page()

        blocked = False
        for kw in queries:
            if time.time() > deadline:
                print(f"  [bayt] Time limit reached ({BAYT_TIMEOUT_MIN}min). Stopping.")
                break

            url = (
                f"{BAYT_BASE}/en/jordan/jobs/"
                f"?filters%5Bjb_keywords_text%5D%5B0%5D={quote_plus(kw)}"
            )
            print(f"  [bayt] Searching: '{kw}'")
            try:
                resp = await page.goto(url, wait_until="domcontentloaded", timeout=30_000)
                if resp and resp.status == 403:
                    print(f"  [bayt] 403 Forbidden. Site is blocking us.")
                    blocked = True
                    break
                await page.wait_for_timeout(3000)
            except PWTimeout:
                print(f"  [bayt] Timeout on search page")
                continue

            # Check for CAPTCHA or block page
            content = await page.content()
            if "captcha" in content.lower() or "blocked" in content.lower():
                print(f"  [bayt] CAPTCHA/block detected. Abandoning Bayt.")
                blocked = True
                break

            # Collect all job detail URLs from the search page first
            detail_urls = await page.eval_on_selector_all(
                "a[href]",
                """els => els.map(e => e.getAttribute('href'))
                           .filter(h => h && h.includes('/en/jordan/jobs/') && /\\/\\d+/.test(h))"""
            )
            # Deduplicate
            detail_urls = list(dict.fromkeys(detail_urls))
            print(f"  [bayt] Found {len(detail_urls)} job links for '{kw}'")

            for href in detail_urls[:10]:  # limit per keyword
                if time.time() > deadline:
                    break

                detail_url = urljoin(BAYT_BASE, href)
                if detail_url in {p["url"] for p in postings}:
                    continue

                try:
                    resp = await page.goto(detail_url, wait_until="domcontentloaded", timeout=20_000)
                    if resp and resp.status == 403:
                        print(f"  [bayt] 403 on detail page. Blocked.")
                        blocked = True
                        break
                    await page.wait_for_timeout(2000)
                except PWTimeout:
                    continue

                title_el = await page.query_selector("h1")
                title = await title_el.inner_text() if title_el else ""
                body = await page.inner_text("body")

                if title:
                    posting = {
                        "id": posting_id(detail_url),
                        "source": "bayt",
                        "url": detail_url,
                        "title": title.strip(),
                        "company": "",
                        "location": "",
                        "description": body[:4000] if body else "",
                        "scraped_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    }
                    save_posting(BAYT_DIR, posting)
                    postings.append(posting)
                    print(f"    -> saved: {title.strip()[:50]}")

                await asyncio.sleep(BAYT_DELAY)

            if blocked:
                break

        if blocked:
            print(f"\n  [bayt] BLOCKED. Got {len(postings)} postings before block.")
        else:
            print(f"\n  [bayt] Done. Scraped {len(postings)} postings.")

        if len(postings) < BAYT_MIN_POSTINGS:
            print(f"  [bayt] Below threshold ({BAYT_MIN_POSTINGS}). Bayt data may be insufficient.")

        await browser.close()

    return postings


# ============================= MAIN =========================================

async def main():
    parser = argparse.ArgumentParser(description="Stage 1: Scrape Jordanian job postings")
    parser.add_argument("--test", action="store_true", help="Test mode: 1 keyword, max 5 postings")
    parser.add_argument(
        "--source",
        choices=["akhtaboot", "bayt", "all"],
        default="all",
        help="Which source to scrape (default: all)",
    )
    args = parser.parse_args()

    total = []

    if args.source in ("akhtaboot", "all"):
        print("=" * 60)
        print("STAGE 1A: AKHTABOOT SCRAPING")
        print("=" * 60)
        akhtaboot_postings = await scrape_akhtaboot(test_mode=args.test)
        total.extend(akhtaboot_postings)

    if args.source in ("bayt", "all"):
        print("\n" + "=" * 60)
        print("STAGE 1B: BAYT SCRAPING (time-boxed)")
        print("=" * 60)
        bayt_postings = await scrape_bayt(test_mode=args.test)
        total.extend(bayt_postings)

    # Summary
    print("\n" + "=" * 60)
    print("SCRAPING SUMMARY")
    print("=" * 60)
    sources = {}
    for p in total:
        src = p.get("source", "unknown")
        sources[src] = sources.get(src, 0) + 1
    for src, count in sorted(sources.items()):
        print(f"  {src}: {count} postings")
    print(f"  TOTAL: {len(total)} postings")
    print(f"\nFiles saved to:")
    print(f"  {AKHTABOOT_DIR}")
    print(f"  {BAYT_DIR}")


if __name__ == "__main__":
    asyncio.run(main())
