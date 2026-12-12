import psycopg
from fastapi import FastAPI, Query
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from settings import DB_URL, MODEL_NAME

app = FastAPI(title="pgvector Hybrid RAG Search")
model = SentenceTransformer(MODEL_NAME)

HYBRID_RRF_SQL = """
WITH semantic AS (
    SELECT
        id,
        ROW_NUMBER() OVER (ORDER BY embedding <=> %s::vector ASC) AS rank
    FROM chunks
    WHERE tenant_id = %s
    ORDER BY embedding <=> %s::vector ASC
    LIMIT 20
),
keyword AS (
    SELECT
        id,
        ROW_NUMBER() OVER (ORDER BY ts_rank(fts, plainto_tsquery('english', %s)) DESC) AS rank
    FROM chunks
    WHERE tenant_id = %s
      AND fts @@ plainto_tsquery('english', %s)
    ORDER BY ts_rank(fts, plainto_tsquery('english', %s)) DESC
    LIMIT 20
)
SELECT
    c.id,
    c.content,
    COALESCE(1.0 / (60 + s.rank), 0.0) + COALESCE(1.0 / (60 + k.rank), 0.0) AS rrf_score,
    s.rank AS semantic_rank,
    k.rank AS keyword_rank
FROM chunks c
LEFT JOIN semantic s ON c.id = s.id
LEFT JOIN keyword k ON c.id = k.id
WHERE s.id IS NOT NULL OR k.id IS NOT NULL
ORDER BY rrf_score DESC
LIMIT %s;
"""


def hybrid_search(query: str, tenant_id: str = "acme", top_k: int = 3) -> list[dict]:
    query_emb = model.encode([query], normalize_embeddings=True)[0].tolist()

    with psycopg.connect(DB_URL) as conn:
        register_vector(conn)
        with conn.cursor() as cur:
            cur.execute(
                HYBRID_RRF_SQL,
                (query_emb, tenant_id, query_emb, query, tenant_id, query, query, top_k),
            )
            rows = cur.fetchall()

    return [
        {
            "id": r[0],
            "content": r[1],
            "rrf_score": round(float(r[2]), 5),
            "semantic_rank": r[3],
            "keyword_rank": r[4],
        }
        for r in rows
    ]


@app.get("/search")
def search_endpoint(
    q: str = Query(..., description="User search query"),
    tenant_id: str = Query("acme"),
    top_k: int = Query(3),
):
    return {"query": q, "tenant_id": tenant_id, "results": hybrid_search(q, tenant_id, top_k)}


if __name__ == "__main__":
    for test_q in [
        "How do I get my money back?",  # Pure semantic match ("Refunds")
        "ERR-5042",                      # Exact error code match (keyword boost)
        "GPU memory crash error",        # Both semantic + keyword overlap
    ]:
        print(f"\nQuery: '{test_q}'")
        for hit in hybrid_search(test_q):
            print(" ", hit)
