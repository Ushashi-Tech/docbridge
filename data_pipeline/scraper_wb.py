"""
Scraper for West Bengal state government scheme portals.

Sources:
  1. wb.gov.in/government-schemes   — static HTML listing
  2. wbmsc.gov.in                   — Minority Affairs schemes
  3. wbscb.gov.in                   — SC/ST schemes
  4. wbweddingassistance.gov.in     — Rupashree marriage assistance

Strategy: BeautifulSoup HTML parse + requests. Each source has a
different structure so we have a separate parser per site.

Run:
    python scraper_wb.py
"""

import json
import time
import hashlib
import logging
from pathlib import Path

import requests
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

RAW_DIR = Path(__file__).parent.parent / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

HEADERS = {
    "User-Agent": "DocBridge-DataBot/1.0 (student project)",
    "Accept-Language": "en-US,en;q=0.9",
}

TIMEOUT = 20


def get_soup(url: str) -> BeautifulSoup | None:
    try:
        resp = requests.get(url, headers=HEADERS, timeout=TIMEOUT)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "html.parser")
    except requests.RequestException as e:
        log.warning(f"Failed to fetch {url}: {e}")
        return None


def make_id(name: str) -> str:
    return "wb_" + hashlib.md5(name.encode()).hexdigest()[:10]


# ---------------------------------------------------------------------------
# 1. wb.gov.in — main WB government schemes page
# ---------------------------------------------------------------------------

WB_GOV_SCHEMES_URL = "https://wb.gov.in/government-schemes.aspx"

# Manually curated high-priority WB schemes (fallback + supplement to scrape)
# These are the most-searched schemes by WB citizens — add these even if
# the scraper misses them.
WB_PRIORITY_SCHEMES = [
    {
        "id":        make_id("Kanyashree Prakalpa"),
        "name":      "Kanyashree Prakalpa",
        "name_bengali": "কন্যাশ্রী প্রকল্প",
        "ministry":  "Women & Child Development and Social Welfare, WB",
        "state":     "West Bengal",
        "category":  "education",
        "description": "Financial assistance to girls aged 13-18 to keep them in school and prevent child marriage.",
        "benefits":  "Annual scholarship of Rs 1000 for girls aged 13-18 in school. One-time grant of Rs 25000 at age 18 if unmarried and in education/vocational training.",
        "eligibility_text": "Girl students aged 13-18 years enrolled in Class 8-12 or equivalent vocational course in West Bengal. Family annual income below Rs 1,20,000. Girl must be unmarried at time of one-time grant.",
        "documents_required": [
            "Birth certificate",
            "School enrollment certificate",
            "Income certificate from BDO/SDO",
            "Bank account in girl's name",
            "Aadhaar card",
            "Caste certificate (if applicable)",
        ],
        "application_process": "Apply through school. Principal fills K1 form for annual scholarship and K2 form for one-time grant. Submit to Block Development Officer (BDO) or Sub-Divisional Officer (SDO).",
        "official_url": "https://wbkanyashree.gov.in",
        "office_contact": "District Social Welfare Officer",
        "eligibility_rules": {
            "gender": "female",
            "min_age": 13,
            "max_age": 18,
            "max_income": 120000,
            "state": "West Bengal",
        },
        "source": "curated_wb",
    },
    {
        "id":        make_id("Rupashree Prakalpa"),
        "name":      "Rupashree Prakalpa",
        "name_bengali": "রূপশ্রী প্রকল্প",
        "ministry":  "Women & Child Development, WB",
        "state":     "West Bengal",
        "category":  "social_welfare",
        "description": "One-time financial grant to economically distressed families for marriage of adult daughters.",
        "benefits":  "One-time financial assistance of Rs 25,000 at the time of marriage.",
        "eligibility_text": "Bride must be 18 years or above. Family annual income below Rs 1,50,000. WB domicile required. Applicable for Hindu, Muslim, Christian, Sikh, Jain, Buddhist communities.",
        "documents_required": [
            "Age proof of bride (birth certificate/school certificate)",
            "Income certificate from BDO",
            "Domicile certificate",
            "Aadhaar card",
            "Bank account details (bride's name)",
            "Ration card",
        ],
        "application_process": "Apply online at wbrupashree.gov.in or at nearest BDO office at least 30 days before marriage. Application must be submitted before marriage date.",
        "official_url": "https://wbrupashree.gov.in",
        "office_contact": "Block Development Officer (BDO)",
        "eligibility_rules": {
            "gender": "female",
            "min_age": 18,
            "max_income": 150000,
            "state": "West Bengal",
        },
        "source": "curated_wb",
    },
    {
        "id":        make_id("Swasthya Sathi"),
        "name":      "Swasthya Sathi",
        "name_bengali": "স্বাস্থ্য সাথী",
        "ministry":  "Health & Family Welfare, WB",
        "state":     "West Bengal",
        "category":  "health",
        "description": "Universal health insurance scheme for all families in West Bengal providing cashless treatment.",
        "benefits":  "Cashless treatment up to Rs 5,00,000 per family per year. Covers pre and post hospitalisation. All government and empanelled private hospitals.",
        "eligibility_text": "All families of West Bengal are eligible. Female member of family is primary card holder. Covers entire family including dependent parents.",
        "documents_required": [
            "Aadhaar card",
            "Voter ID or ration card",
            "Passport size photograph",
            "Family composition certificate",
        ],
        "application_process": "Enroll at nearest Duare Sarkar camp, government hospital, or BDO office. Card issued in female head of family's name.",
        "official_url": "https://swasthyasathi.gov.in",
        "office_contact": "Block Health Officer / Duare Sarkar camp",
        "eligibility_rules": {
            "state": "West Bengal",
        },
        "source": "curated_wb",
    },
    {
        "id":        make_id("Krishak Bandhu"),
        "name":      "Krishak Bandhu",
        "name_bengali": "কৃষক বন্ধু",
        "ministry":  "Agriculture, WB",
        "state":     "West Bengal",
        "category":  "agriculture",
        "description": "Financial support to farmers in West Bengal for cultivation and death benefit to farming families.",
        "benefits":  "Rs 10,000 per acre per year (min Rs 4,000 for less than 1 acre) in two instalments. Death benefit of Rs 2,00,000 to family of farmer aged 18-60.",
        "eligibility_text": "Farmers with land registered in West Bengal. Land must be in farmer's name or joint patta. Age 18-60 for death benefit component.",
        "documents_required": [
            "Land records (patta)",
            "Aadhaar card",
            "Bank account details",
            "Voter ID",
        ],
        "application_process": "Register at Krishak Bandhu portal or nearest Agricultural office. Bring land documents and Aadhaar.",
        "official_url": "https://krishakbandhu.net",
        "office_contact": "Block Agricultural Officer",
        "eligibility_rules": {
            "state": "West Bengal",
            "min_age": 18,
            "max_age": 60,
            "occupation": "farmer",
        },
        "source": "curated_wb",
    },
    {
        "id":        make_id("Lakshmir Bhandar"),
        "name":      "Lakshmir Bhandar",
        "name_bengali": "লক্ষ্মীর ভান্ডার",
        "ministry":  "Women & Child Development, WB",
        "state":     "West Bengal",
        "category":  "social_welfare",
        "description": "Monthly financial support to female head of household in West Bengal.",
        "benefits":  "Rs 1,000 per month for SC/ST women. Rs 500 per month for general category women.",
        "eligibility_text": "Female head of household aged 25-60 years in West Bengal. Family not covered by any central government pension scheme. Must have Swasthya Sathi card.",
        "documents_required": [
            "Aadhaar card",
            "Swasthya Sathi card",
            "Bank account (in applicant's name)",
            "Voter ID",
            "Caste certificate (for SC/ST higher amount)",
        ],
        "application_process": "Apply at Duare Sarkar camp or online at lakshmibhandar.wb.gov.in",
        "official_url": "https://lakshmibhandar.wb.gov.in",
        "office_contact": "Duare Sarkar camp / BDO office",
        "eligibility_rules": {
            "gender": "female",
            "min_age": 25,
            "max_age": 60,
            "state": "West Bengal",
        },
        "source": "curated_wb",
    },
    {
        "id":        make_id("Taruner Swapna"),
        "name":      "Taruner Swapna (Students Credit Card)",
        "name_bengali": "তরুণের স্বপ্ন",
        "ministry":  "Higher Education, WB",
        "state":     "West Bengal",
        "category":  "education",
        "description": "Low-interest education loan for students of West Bengal for higher education.",
        "benefits":  "Education loan up to Rs 10,00,000 at 4% simple interest. No collateral required. Repayment starts after completion of course.",
        "eligibility_text": "Students who have passed HS or equivalent from WB board. Domicile of West Bengal. Admitted to recognized institution in India or abroad. Age up to 40 years.",
        "documents_required": [
            "HS marksheet and certificate",
            "Admission letter from institution",
            "Aadhaar card",
            "Domicile certificate",
            "Income certificate (family)",
            "Bank account details",
        ],
        "application_process": "Apply at wb.gov.in/wbscc or nearest branch of WB State Co-operative Credit Society.",
        "official_url": "https://wb.gov.in/wbscc",
        "office_contact": "WB State Co-operative Credit Society",
        "eligibility_rules": {
            "state": "West Bengal",
            "max_age": 40,
        },
        "source": "curated_wb",
    },
]


def scrape_wb_gov(limit: int = 100) -> list[dict]:
    """Scrape wb.gov.in scheme listing page."""
    log.info("Scraping wb.gov.in schemes page...")
    soup = get_soup(WB_GOV_SCHEMES_URL)
    schemes = []

    if soup:
        # WB gov lists schemes in <a> tags inside scheme-listing divs
        links = soup.select("div.scheme-list a, ul.scheme-links li a, .schemes-content a")
        log.info(f"Found {len(links)} potential scheme links on wb.gov.in")

        for link in links[:limit]:
            name = link.get_text(strip=True)
            href = link.get("href", "")
            if not name or len(name) < 5:
                continue
            if not href.startswith("http"):
                href = "https://wb.gov.in" + href

            # Try to fetch detail page
            detail_soup = get_soup(href)
            description = ""
            if detail_soup:
                content_div = detail_soup.select_one(
                    "div.scheme-detail, div.content-area, article, main"
                )
                if content_div:
                    description = content_div.get_text(separator=" ", strip=True)[:1000]

            schemes.append({
                "id":                  make_id(name),
                "name":                name,
                "name_bengali":        None,
                "ministry":            "Government of West Bengal",
                "state":               "West Bengal",
                "category":            "General",
                "description":         description or f"Government scheme: {name}",
                "benefits":            "",
                "eligibility_text":    "",
                "documents_required":  [],
                "application_process": "",
                "official_url":        href,
                "office_contact":      None,
                "eligibility_rules":   {},
                "source":              "wb.gov.in",
            })
            time.sleep(0.5)

    log.info(f"Scraped {len(schemes)} schemes from wb.gov.in")
    return schemes


def get_wb_schemes(limit: int = 150) -> list[dict]:
    """Combine curated priority schemes + scraped schemes."""
    scraped = scrape_wb_gov(limit)

    # Deduplicate by name
    seen_names = {s["name"].lower() for s in WB_PRIORITY_SCHEMES}
    deduped_scraped = [s for s in scraped
                       if s["name"].lower() not in seen_names]

    all_schemes = WB_PRIORITY_SCHEMES + deduped_scraped
    log.info(f"Total WB schemes: {len(all_schemes)} "
             f"({len(WB_PRIORITY_SCHEMES)} curated + {len(deduped_scraped)} scraped)")
    return all_schemes


def main():
    schemes = get_wb_schemes()
    out_path = RAW_DIR / "schemes_wb.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(schemes, f, ensure_ascii=False, indent=2)
    log.info(f"Saved {len(schemes)} WB schemes → {out_path}")


if __name__ == "__main__":
    main()
