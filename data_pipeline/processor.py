"""
Merge + clean all raw scraped JSON files into a single
processed/schemes_all.json ready for embedding.

Run:
    python processor.py
"""

import json
import logging
import re
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

RAW_DIR       = Path(__file__).parent.parent / "data" / "raw"
PROCESSED_DIR = Path(__file__).parent.parent / "data" / "processed"
PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

REQUIRED_FIELDS = ["id", "name", "ministry", "state", "category",
                   "description", "benefits", "eligibility_text",
                   "documents_required", "official_url"]


def clean_text(text: str | None) -> str:
    if not text:
        return ""
    text = re.sub(r"\s+", " ", str(text)).strip()
    text = re.sub(r"[^\x00-\x7F\u0980-\u09FF\u0900-\u097F]", "", text)
    return text


def clean_scheme(raw: dict) -> dict | None:
    """Validate and clean a single scheme record. Returns None if invalid."""
    for field in REQUIRED_FIELDS:
        if not raw.get(field):
            log.debug(f"Skipping scheme missing '{field}': {raw.get('name','?')}")
            return None

    # Description must have meaningful content
    if len(str(raw.get("description", ""))) < 20:
        return None

    cleaned = {
        "id":                  str(raw["id"]),
        "name":                clean_text(raw["name"]),
        "name_bengali":        clean_text(raw.get("name_bengali")),
        "ministry":            clean_text(raw["ministry"]),
        "state":               clean_text(raw["state"]),
        "category":            clean_text(raw.get("category", "General")).lower(),
        "description":         clean_text(raw["description"]),
        "benefits":            clean_text(raw.get("benefits", "")),
        "eligibility_text":    clean_text(raw.get("eligibility_text", "")),
        "documents_required":  [clean_text(d) for d in
                                 raw.get("documents_required", []) if d],
        "application_process": clean_text(raw.get("application_process", "")),
        "official_url":        str(raw.get("official_url", "")),
        "office_contact":      clean_text(raw.get("office_contact")),
        "eligibility_rules":   raw.get("eligibility_rules") or {},
        "source":              str(raw.get("source", "unknown")),
    }
    return cleaned


def make_chunk_text(scheme: dict) -> str:
    """The text that gets embedded into FAISS vectors."""
    docs = ", ".join(scheme["documents_required"]) or "Contact office for details"
    bengali_name = f" ({scheme['name_bengali']})" if scheme.get("name_bengali") else ""
    return f"""Scheme name: {scheme['name']}{bengali_name}
Ministry / Department: {scheme['ministry']}
State: {scheme['state']}
Category: {scheme['category']}

What is this scheme: {scheme['description']}

Benefits provided: {scheme['benefits']}

Who can apply (eligibility): {scheme['eligibility_text']}

Documents needed: {docs}

How to apply: {scheme['application_process']}

Official website: {scheme['official_url']}
"""


def load_all_raw() -> list[dict]:
    all_raw: list[dict] = []
    for json_file in sorted(RAW_DIR.glob("*.json")):
        with open(json_file, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            all_raw.extend(data)
        elif isinstance(data, dict):
            all_raw.append(data)
        log.info(f"Loaded {len(data) if isinstance(data, list) else 1} records from {json_file.name}")
    return all_raw


def deduplicate(schemes: list[dict]) -> list[dict]:
    seen_ids:   set[str] = set()
    seen_names: set[str] = set()
    unique: list[dict] = []
    for s in schemes:
        key_name = s["name"].lower().strip()
        if s["id"] in seen_ids or key_name in seen_names:
            continue
        seen_ids.add(s["id"])
        seen_names.add(key_name)
        unique.append(s)
    return unique


def process():
    raw = load_all_raw()
    log.info(f"Total raw records: {len(raw)}")

    cleaned = [c for r in raw if (c := clean_scheme(r)) is not None]
    log.info(f"After cleaning: {len(cleaned)}")

    unique = deduplicate(cleaned)
    log.info(f"After deduplication: {len(unique)}")

    # Add chunk_text field for embedder
    for s in unique:
        s["chunk_text"] = make_chunk_text(s)

    # Save
    out_path = PROCESSED_DIR / "schemes_all.json"
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(unique, f, ensure_ascii=False, indent=2)
    log.info(f"Saved {len(unique)} processed schemes → {out_path}")

    # Save stats
    from collections import Counter
    by_state    = Counter(s["state"] for s in unique)
    by_category = Counter(s["category"] for s in unique)
    stats = {
        "total": len(unique),
        "by_state": dict(by_state.most_common(20)),
        "by_category": dict(by_category.most_common(20)),
    }
    stats_path = PROCESSED_DIR / "stats.json"
    with open(stats_path, "w") as f:
        json.dump(stats, f, indent=2)
    log.info(f"Stats: {stats['total']} schemes across {len(by_state)} states")
    return unique


if __name__ == "__main__":
    process()
