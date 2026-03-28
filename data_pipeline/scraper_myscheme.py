"""
Scraper for myscheme.gov.in — India's official scheme portal.

myscheme.gov.in has a public REST API (no auth needed) that returns
structured JSON for all central + state schemes. This is the cleanest
data source and should be scraped first.

Run:
    python scraper_myscheme.py --state all --limit 500
    python scraper_myscheme.py --state west_bengal --limit 200
"""

import argparse
import json
import time
import hashlib
import logging
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

# myscheme public API endpoints
BASE_API     = "https://api.myscheme.gov.in/search/v4/schemes"
DETAIL_API   = "https://api.myscheme.gov.in/search/v4/scheme"
PAGE_SIZE    = 50

# State codes used by myscheme API
STATE_CODES = {
    "all":          None,
    "west_bengal":  "WB",
    "maharashtra":  "MH",
    "uttar_pradesh":"UP",
    "karnataka":    "KA",
    "tamil_nadu":   "TN",
    "central":      "Central",
}

HEADERS = {
    "User-Agent": "DocBridge-DataBot/1.0 (student research project; usashi.saha.15@gmail.com)",
    "Accept":     "application/json",
}


def make_session() -> requests.Session:
    s = requests.Session()
    retry = Retry(total=5, backoff_factor=1.5,
                  status_forcelist=[429, 500, 502, 503, 504])
    s.mount("https://", HTTPAdapter(max_retries=retry))
    s.headers.update(HEADERS)
    return s


def fetch_scheme_list(session: requests.Session, state_code: str | None,
                      page: int) -> dict:
    params = {"keyword": "", "page": page, "size": PAGE_SIZE, "lang": "en"}
    if state_code and state_code != "Central":
        params["state"] = state_code
    elif state_code == "Central":
        params["schemeType"] = "Central"
    resp = session.get(BASE_API, params=params, timeout=15)
    resp.raise_for_status()
    return resp.json()


def fetch_scheme_detail(session: requests.Session, slug: str) -> dict:
    resp = session.get(f"{DETAIL_API}/{slug}", timeout=15)
    resp.raise_for_status()
    return resp.json()


def parse_scheme(raw: dict) -> dict:
    """Normalise a raw myscheme API record into our Scheme-compatible dict."""
    slug     = raw.get("slug", "")
    scheme_id = hashlib.md5(slug.encode()).hexdigest()[:12]

    # Eligibility fields vary — try multiple keys
    elig_items = raw.get("eligibility", [])
    if isinstance(elig_items, list):
        elig_text = " ".join(
            item.get("description", "") for item in elig_items
        )
    else:
        elig_text = str(elig_items)

    # Benefits
    benefit_items = raw.get("benefits", [])
    if isinstance(benefit_items, list):
        benefits_text = " ".join(
            item.get("description", "") for item in benefit_items
        )
    else:
        benefits_text = str(benefit_items)

    # Documents
    doc_items = raw.get("documents", [])
    if isinstance(doc_items, list):
        docs = [d.get("documentName", str(d)) for d in doc_items]
    else:
        docs = []

    # Application process
    proc_items = raw.get("applicationProcess", [])
    if isinstance(proc_items, list):
        proc_text = " ".join(
            step.get("description", "") for step in proc_items
        )
    else:
        proc_text = str(proc_items)

    # Eligibility rules (structured)
    rules: dict = {}
    for e in (elig_items if isinstance(elig_items, list) else []):
        field = e.get("field", "").lower()
        value = e.get("value", "")
        if "age" in field:
            try:
                rules["max_age"] = int(value)
            except (ValueError, TypeError):
                pass
        if "income" in field or "annual" in field:
            try:
                rules["max_income"] = int(str(value).replace(",", ""))
            except (ValueError, TypeError):
                pass
        if "gender" in field:
            rules["gender"] = str(value).lower()
        if "caste" in field or "category" in field:
            if isinstance(value, list):
                rules["caste"] = value
            else:
                rules["caste"] = [str(value)]

    state_raw = raw.get("state", "Central")
    if isinstance(state_raw, list):
        state_val = state_raw[0] if state_raw else "Central"
    else:
        state_val = str(state_raw)

    return {
        "id":                  scheme_id,
        "name":                raw.get("schemeName", raw.get("name", "Untitled")),
        "name_bengali":        raw.get("schemeNameBengali"),
        "ministry":            raw.get("ministry", raw.get("department", "Unknown")),
        "state":               state_val,
        "category":            raw.get("category", "General"),
        "description":         raw.get("briefDescription",
                                        raw.get("schemeDescription", "")),
        "benefits":            benefits_text,
        "eligibility_text":    elig_text,
        "documents_required":  docs,
        "application_process": proc_text,
        "official_url":        raw.get("schemeUrl",
                                        f"https://www.myscheme.gov.in/schemes/{slug}"),
        "office_contact":      raw.get("contact"),
        "eligibility_rules":   rules,
        "source":              "myscheme.gov.in",
        "slug":                slug,
    }


def scrape(state_code: str | None, limit: int) -> list[dict]:
    session = make_session()
    schemes: list[dict] = []
    page = 1

    log.info(f"Starting scrape | state={state_code or 'all'} | limit={limit}")

    while len(schemes) < limit:
        try:
            data = fetch_scheme_list(session, state_code, page)
        except requests.RequestException as e:
            log.error(f"List fetch failed at page {page}: {e}")
            break

        items = data.get("data", {}).get("schemes", [])
        if not items:
            log.info("No more schemes returned — scrape complete.")
            break

        total_reported = data.get("data", {}).get("total", "?")
        log.info(f"Page {page} | got {len(items)} | total reported: {total_reported}")

        for item in items:
            if len(schemes) >= limit:
                break
            slug = item.get("slug", "")

            # Optionally fetch detail page for richer data
            try:
                detail_data = fetch_scheme_detail(session, slug)
                raw = detail_data.get("data", item)
                raw.setdefault("slug", slug)
            except requests.RequestException:
                raw = item  # fall back to list-level data

            parsed = parse_scheme(raw)
            schemes.append(parsed)
            time.sleep(0.3)  # polite delay

        page += 1
        time.sleep(1)

    log.info(f"Scraped {len(schemes)} schemes total.")
    return schemes


def save(schemes: list[dict], state_label: str):
    out_path = RAW_DIR / f"myscheme_{state_label}.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(schemes, f, ensure_ascii=False, indent=2)
    log.info(f"Saved {len(schemes)} schemes → {out_path}")


def main():
    parser = argparse.ArgumentParser(description="Scrape myscheme.gov.in")
    parser.add_argument("--state",  default="all",
                        choices=list(STATE_CODES.keys()),
                        help="State to scrape (default: all)")
    parser.add_argument("--limit",  type=int, default=500,
                        help="Max number of schemes to fetch (default: 500)")
    args = parser.parse_args()

    state_code = STATE_CODES[args.state]
    schemes = scrape(state_code, args.limit)
    save(schemes, args.state)


if __name__ == "__main__":
    main()
