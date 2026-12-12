import psycopg
from pgvector.psycopg import register_vector
from sentence_transformers import SentenceTransformer

from settings import DB_URL, MODEL_NAME

SAMPLE_CHUNKS = [
    ("acme", "Refunds are permitted within 30 days of purchase with a valid receipt."),
    ("acme", "Enterprise SLA guarantees 99.95% uptime and 15-minute incident response."),
    ("acme", "Error ERR-5042 occurs when the GPU worker pool exceeds VRAM allocation."),
    ("acme", "To reset your API key, navigate to Settings > Security > Rotate Credentials."),
    ("acme", "Annual billing subscriptions receive a 20% discount compared to monthly plans."),
    ("beta", "Confidential Beta Corp roadmap: launching Q3 voice assistant."),
]


def main() -> None:
    print(f"Loading embedding model ({MODEL_NAME})...")
    model = SentenceTransformer(MODEL_NAME)

    with psycopg.connect(DB_URL, autocommit=True) as conn:
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        register_vector(conn)

        conn.execute("DROP TABLE IF EXISTS chunks;")
        conn.execute("""
            CREATE TABLE chunks (
                id SERIAL PRIMARY KEY,
                tenant_id TEXT NOT NULL,
                content TEXT NOT NULL,
                embedding vector(384) NOT NULL,
                fts tsvector GENERATED ALWAYS AS (to_tsvector('english', content)) STORED
            );
        """)

        # 1. HNSW index for dense cosine distance (<=>)
        conn.execute("""
            CREATE INDEX chunks_emb_idx
            ON chunks USING hnsw (embedding vector_cosine_ops);
        """)

        # 2. GIN index for sparse full-text search (@@)
        conn.execute("""
            CREATE INDEX chunks_fts_idx
            ON chunks USING gin (fts);
        """)

        texts = [row[1] for row in SAMPLE_CHUNKS]
        embeddings = model.encode(texts, normalize_embeddings=True)

        with conn.cursor() as cur:
            for (tenant_id, content), emb in zip(SAMPLE_CHUNKS, embeddings):
                cur.execute(
                    "INSERT INTO chunks (tenant_id, content, embedding) VALUES (%s, %s, %s);",
                    (tenant_id, content, emb.tolist()),
                )

    print(f"Ingested {len(SAMPLE_CHUNKS)} chunks with HNSW + GIN indexes.")


if __name__ == "__main__":
    main()
