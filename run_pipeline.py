#!/usr/bin/env python3
"""
DocBridge — Week 1 Data Pipeline Runner
Runs: scrape → process → embed → verify

Usage:
    python run_pipeline.py                  # full pipeline
    python run_pipeline.py --skip-scrape    # process + embed only (use existing raw data)
    python run_pipeline.py --only-embed     # just rebuild the FAISS index
"""

import argparse
import json
import logging
import subprocess
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

BASE_DIR      = Path(__file__).parent
RAW_DIR       = BASE_DIR / "data" / "raw"
PROCESSED_DIR = BASE_DIR / "data" / "processed"
INDEX_DIR     = BASE_DIR / "data" / "faiss_index"


def run_step(script: str, args: list[str] = []):
    cmd = [sys.executable, str(BASE_DIR / "data_pipeline" / script)] + args
    log.info(f"Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=False)
    if result.returncode != 0:
        log.error(f"{script} failed with code {result.returncode}")
        sys.exit(result.returncode)
    log.info(f"{script} completed OK")


def verify():
    """Quick sanity check after pipeline run."""
    log.info("--- Verification ---")

    processed = PROCESSED_DIR / "schemes_all.json"
    if processed.exists():
        with open(processed) as f:
            schemes = json.load(f)
        log.info(f"Processed schemes: {len(schemes)}")

        # Show breakdown
        from collections import Counter
        states = Counter(s["state"] for s in schemes)
        cats   = Counter(s["category"] for s in schemes)
        log.info(f"Top states: {dict(states.most_common(5))}")
        log.info(f"Top categories: {dict(cats.most_common(5))}")

        # Sample
        if schemes:
            s = schemes[0]
            log.info(f"Sample scheme: '{s['name']}' | state={s['state']} | source={s['source']}")
    else:
        log.warning("No processed schemes found!")

    index_file = INDEX_DIR / "schemes.index"
    meta_file  = INDEX_DIR / "metadata.json"
    if index_file.exists() and meta_file.exists():
        size_mb = index_file.stat().st_size / 1e6
        with open(meta_file) as f:
            meta = json.load(f)
        log.info(f"FAISS index: {size_mb:.1f} MB | {len(meta)} entries in metadata")
    else:
        log.warning("FAISS index not found!")


def test_retrieval():
    """Test a sample query against the built index."""
    try:
        from sentence_transformers import SentenceTransformer
        import faiss
        import numpy as np
    except ImportError:
        log.warning("Cannot run retrieval test — install sentence-transformers + faiss-cpu")
        return

    index_file = INDEX_DIR / "schemes.index"
    meta_file  = INDEX_DIR / "metadata.json"
    if not index_file.exists():
        log.warning("Index not found — skipping retrieval test")
        return

    log.info("--- Retrieval Test ---")
    index = faiss.read_index(str(index_file))
    with open(meta_file, encoding="utf-8") as f:
        metadata = json.load(f)

    model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

    test_queries = [
        "financial help for girl students in West Bengal",
        "পশ্চিমবঙ্গে কৃষকদের জন্য সাহায্য",       # Bengali: help for farmers in WB
        "health insurance scheme for poor families",
        "housing scheme for rural areas",
    ]

    for query in test_queries:
        vec = model.encode([query], normalize_embeddings=True).astype("float32")
        distances, indices = index.search(vec, k=3)
        log.info(f"\nQuery: '{query}'")
        for rank, (idx, dist) in enumerate(zip(indices[0], distances[0]), 1):
            if idx < len(metadata):
                m = metadata[idx]
                log.info(f"  #{rank} (score={dist:.3f}): {m['name']} [{m['state']}]")


def main():
    parser = argparse.ArgumentParser(description="DocBridge pipeline runner")
    parser.add_argument("--skip-scrape",  action="store_true",
                        help="Skip scraping, use existing raw data")
    parser.add_argument("--only-embed",   action="store_true",
                        help="Only run the embedder (skip scrape + process)")
    parser.add_argument("--wb-only",      action="store_true",
                        help="Only scrape WB schemes (faster for testing)")
    parser.add_argument("--limit",        type=int, default=500,
                        help="Max schemes to scrape from myscheme.gov.in")
    args = parser.parse_args()

    log.info("=== DocBridge Week 1 Pipeline ===")
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    if not args.only_embed and not args.skip_scrape:
        log.info("Step 1: Scrape WB schemes (curated + wb.gov.in)...")
        run_step("scraper_wb.py")

        if not args.wb_only:
            log.info("Step 2: Scrape myscheme.gov.in (central + all states)...")
            run_step("scraper_myscheme.py",
                     ["--state", "all", "--limit", str(args.limit)])

            log.info("Step 3: Scrape WB-specific schemes from myscheme.gov.in...")
            run_step("scraper_myscheme.py",
                     ["--state", "west_bengal", "--limit", "200"])

    if not args.only_embed:
        log.info("Step 4: Process + clean all raw data...")
        run_step("processor.py")

    log.info("Step 5: Embed and build FAISS index...")
    run_step("embedder.py", ["--force"])

    log.info("Step 6: Verify...")
    verify()

    log.info("Step 7: Test retrieval quality...")
    test_retrieval()

    log.info("=== Pipeline complete! ===")
    log.info(f"Next step: Run the FastAPI server (Week 2)")


if __name__ == "__main__":
    main()
