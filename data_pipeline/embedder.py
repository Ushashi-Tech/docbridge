"""
Embed all processed schemes and build a FAISS index.

Model: paraphrase-multilingual-MiniLM-L12-v2
  - 50MB, supports 50+ languages including Hindi and Bengali
  - Fast CPU inference (~2000 docs/min)
  - 384-dimensional vectors

Output:
  data/faiss_index/schemes.index   — FAISS IVFFlat index
  data/faiss_index/metadata.json   — id → scheme metadata mapping

Run:
    python embedder.py
    python embedder.py --batch-size 64 --force
"""

import argparse
import json
import logging
import time
from pathlib import Path

import numpy as np

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

PROCESSED_DIR = Path(__file__).parent.parent / "data" / "processed"
INDEX_DIR     = Path(__file__).parent.parent / "data" / "faiss_index"
INDEX_DIR.mkdir(parents=True, exist_ok=True)

MODEL_NAME    = "paraphrase-multilingual-MiniLM-L12-v2"
INDEX_PATH    = INDEX_DIR / "schemes.index"
META_PATH     = INDEX_DIR / "metadata.json"
EMBED_DIM     = 384


def load_schemes() -> list[dict]:
    path = PROCESSED_DIR / "schemes_all.json"
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run processor.py first."
        )
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def embed_texts(texts: list[str], model, batch_size: int) -> np.ndarray:
    """Embed in batches, show progress."""
    all_embeddings = []
    total_batches  = (len(texts) + batch_size - 1) // batch_size

    for i in range(0, len(texts), batch_size):
        batch = texts[i : i + batch_size]
        batch_num = i // batch_size + 1
        log.info(f"Embedding batch {batch_num}/{total_batches} ({len(batch)} texts)...")
        start = time.time()
        embs = model.encode(
            batch,
            convert_to_numpy=True,
            normalize_embeddings=True,   # cosine sim via dot product
            show_progress_bar=False,
        )
        elapsed = time.time() - start
        log.info(f"  Batch {batch_num} done in {elapsed:.1f}s")
        all_embeddings.append(embs)

    return np.vstack(all_embeddings).astype("float32")


def build_index(embeddings: np.ndarray) -> "faiss.Index":
    import faiss

    n, d = embeddings.shape
    log.info(f"Building FAISS index: {n} vectors × {d} dimensions")

    if n < 100:
        # Small dataset — flat index (exact search, no training needed)
        index = faiss.IndexFlatIP(d)          # Inner Product = cosine (normalized)
    else:
        # Larger dataset — IVF for speed
        nlist  = min(100, n // 10)
        quant  = faiss.IndexFlatIP(d)
        index  = faiss.IndexIVFFlat(quant, d, nlist, faiss.METRIC_INNER_PRODUCT)
        log.info(f"Training IVF index with nlist={nlist}...")
        index.train(embeddings)
        index.nprobe = 10                     # search 10 cells at query time

    index.add(embeddings)
    log.info(f"Index built: {index.ntotal} vectors stored")
    return index


def save_index(index, schemes: list[dict]):
    import faiss

    faiss.write_index(index, str(INDEX_PATH))
    log.info(f"FAISS index saved → {INDEX_PATH}")

    # Metadata: map integer index position → scheme (without chunk_text to save space)
    metadata = []
    for s in schemes:
        metadata.append({
            "id":               s["id"],
            "name":             s["name"],
            "name_bengali":     s.get("name_bengali"),
            "ministry":         s["ministry"],
            "state":            s["state"],
            "category":         s["category"],
            "description":      s["description"][:300],
            "benefits":         s["benefits"][:300],
            "eligibility_text": s["eligibility_text"][:300],
            "documents_required": s["documents_required"],
            "application_process": s["application_process"][:400],
            "official_url":     s["official_url"],
            "office_contact":   s.get("office_contact"),
            "eligibility_rules": s.get("eligibility_rules", {}),
            "source":           s.get("source", ""),
        })

    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)
    log.info(f"Metadata saved → {META_PATH} ({len(metadata)} entries)")


def main():
    parser = argparse.ArgumentParser(description="Embed schemes and build FAISS index")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--force", action="store_true",
                        help="Rebuild index even if it exists")
    args = parser.parse_args()

    if INDEX_PATH.exists() and META_PATH.exists() and not args.force:
        log.info("Index already exists. Use --force to rebuild.")
        return

    # Lazy imports (heavy libraries)
    try:
        from sentence_transformers import SentenceTransformer
        import faiss
    except ImportError:
        log.error(
            "Missing dependencies. Install:\n"
            "  pip install sentence-transformers faiss-cpu"
        )
        raise

    schemes = load_schemes()
    log.info(f"Loaded {len(schemes)} schemes for embedding")

    texts = [s["chunk_text"] for s in schemes]

    log.info(f"Loading embedding model: {MODEL_NAME}")
    model = SentenceTransformer(MODEL_NAME)

    embeddings = embed_texts(texts, model, args.batch_size)
    log.info(f"Embeddings shape: {embeddings.shape}")

    index = build_index(embeddings)
    save_index(index, schemes)
    log.info("Embedding pipeline complete!")


if __name__ == "__main__":
    main()
