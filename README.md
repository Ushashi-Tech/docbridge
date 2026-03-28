# DocBridge

> AI-powered government scheme navigator for citizens of India.
> Ask in Bengali or Hindi — get personalised eligibility, documents needed, and step-by-step guidance.

---

## Project structure

```
docbridge/
├── data_pipeline/
│   ├── scraper_myscheme.py   # Scrapes myscheme.gov.in API
│   ├── scraper_wb.py         # West Bengal schemes (curated + scraped)
│   ├── processor.py          # Cleans + merges all raw data
│   └── embedder.py           # Embeds chunks, builds FAISS index
├── data/
│   ├── raw/                  # Raw scraped JSON files
│   ├── processed/            # Cleaned schemes_all.json
│   └── faiss_index/          # schemes.index + metadata.json
├── schemas/
│   └── scheme.py             # Pydantic Scheme model
├── run_pipeline.py           # One-command pipeline runner
└── requirements.txt
```

---

## Week 1 setup — data pipeline

### 1. Install dependencies

```bash
# Create virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate

# Install
pip install -r requirements.txt
```

### 2. Run the full pipeline

```bash
# Full pipeline: scrape → process → embed → verify
python run_pipeline.py

# Faster option for first test (WB schemes only, no network scraping wait)
python run_pipeline.py --skip-scrape --only-embed
# Note: this uses curated WB schemes only (6 schemes) — run full pipeline for 500+

# WB-only scrape (skip myscheme.gov.in for faster iteration)
python run_pipeline.py --wb-only

# Limit myscheme.gov.in scraping
python run_pipeline.py --limit 100
```

### 3. What the pipeline produces

After a successful run:
```
data/raw/
  schemes_wb.json          # 150+ WB schemes (6 curated + scraped)
  myscheme_all.json        # 500+ central schemes
  myscheme_west_bengal.json # WB-specific from myscheme

data/processed/
  schemes_all.json         # Merged, cleaned, deduplicated
  stats.json               # Breakdown by state and category

data/faiss_index/
  schemes.index            # FAISS IVFFlat index (~50MB for 500 schemes)
  metadata.json            # Scheme metadata for result display
```

### 4. Verify retrieval manually

```python
from sentence_transformers import SentenceTransformer
import faiss, json, numpy as np

index = faiss.read_index("data/faiss_index/schemes.index")
meta  = json.load(open("data/faiss_index/metadata.json"))
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

query = "আমি কি কন্যাশ্রী পাওয়ার যোগ্য?"  # Am I eligible for Kanyashree?
vec   = model.encode([query], normalize_embeddings=True).astype("float32")
_, indices = index.search(vec, k=5)
for i in indices[0]:
    print(meta[i]["name"], "|", meta[i]["state"])
```

---

## Week 2 (coming next)
- FastAPI RAG backend (`/query`, `/eligibility` endpoints)
- LangChain RAG chain
- Bengali/Hindi output via IndicTrans2
