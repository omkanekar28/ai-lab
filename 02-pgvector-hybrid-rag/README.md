# pgvector Hybrid RAG

A minimal hybrid search demo combining dense vector similarity (`pgvector` HNSW) and sparse full-text search (PostgreSQL GIN `tsvector`) with Reciprocal Rank Fusion (RRF) and `tenant_id` filtering.

## Project Structure

- `docker-compose.yml` — PostgreSQL 16 with the `pgvector` extension (`pgvector/pgvector:pg16`)
- `settings.py` — Shared database URL (`DB_URL`) and embedding model name (`MODEL_NAME`)
- `ingest.py` — Creates the `chunks` table with HNSW + GIN indexes and ingests sample data
- `search.py` — Hybrid RRF search (`hybrid_search`), FastAPI `/search` endpoint, and sample CLI queries
- `requirements.txt` — Python dependencies

## Setup & Usage

1. **Start PostgreSQL:**
   ```bash
   docker compose up -d
   ```

2. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

3. **Ingest sample chunks:**
   ```bash
   python ingest.py
   ```

4. **Run search:**
   - **CLI sample queries:**
     ```bash
     python search.py
     ```
   - **FastAPI server:**
     ```bash
     uvicorn search:app --reload
     ```
     Then query:
     ```
     GET http://localhost:8000/search?q=ERR-5042&tenant_id=acme&top_k=3
     ```
