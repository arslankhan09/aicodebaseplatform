from __future__ import annotations

import os
import sys

import psycopg
from dotenv import load_dotenv
# pyrefly: ignore [missing-import]
from sentence_transformers import SentenceTransformer


# ============================================================
# Configuration
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)
ENV_FILE = os.path.join(PROJECT_ROOT, ".env")

load_dotenv(ENV_FILE)

DATABASE_URL = os.getenv("DATABASE_URL")

MODEL_NAME = "sentence-transformers/all-mpnet-base-v2"
TOP_K = 5


# ============================================================
# Generate Query Embedding
# ============================================================

def generate_query_embedding(
    model: SentenceTransformer,
    query: str,
) -> list[float]:

    embedding = model.encode(
        query,
        normalize_embeddings=True,
    )

    vector = embedding.tolist()

    if len(vector) != 768:
        raise ValueError(
            f"Expected 768 dimensions, got {len(vector)}"
        )

    return vector


# ============================================================
# Vector Search
# ============================================================

def search_code(
    query: str,
    top_k: int = TOP_K,
) -> list[dict]:
    """
    Search the codebase using pgvector similarity search.

    Returns:
        List of relevant code chunks.
    """

    if not DATABASE_URL:
        raise ValueError(
            "DATABASE_URL is not set in .env"
        )

    print("\nLoading embedding model...")

    model = SentenceTransformer(MODEL_NAME)

    print("Model loaded.")

    # --------------------------------------------------------
    # Generate query embedding
    # --------------------------------------------------------

    query_embedding = generate_query_embedding(
        model,
        query,
    )

    # --------------------------------------------------------
    # PostgreSQL vector search
    # --------------------------------------------------------

    try:

        with psycopg.connect(DATABASE_URL) as conn:

            with conn.cursor() as cur:

                cur.execute(
                    """
                    SELECT
                        cc.id,
                        cc.file_id,
                        f.file_name,
                        r.name AS repository,
                        cc.chunk_type,
                        cc.start_line,
                        cc.end_line,
                        cc.content,
                        cc.embedding <=> %s::vector AS distance

                    FROM code_chunks AS cc

                    JOIN files AS f
                        ON cc.file_id = f.id

                    JOIN repositories AS r
                        ON f.repository_id = r.id

                    WHERE cc.embedding IS NOT NULL

                    ORDER BY cc.embedding <=> %s::vector

                    LIMIT %s;
                    """,
                    (
                        str(query_embedding),
                        str(query_embedding),
                        top_k),
                    ),
                

                rows = cur.fetchall()

    except psycopg.Error as exc:

        print("\nDatabase error:")
        print(exc)

        raise

    # --------------------------------------------------------
    # Convert database rows to dictionaries
    # --------------------------------------------------------

    results = []

    for row in rows:

        (
            chunk_id,
            file_id,
            file_name,
            repository,
            chunk_type,
            start_line,
            end_line,
            content,
            distance,
        ) = row

        results.append(
            {
                "chunk_id": chunk_id,
                "file_id": file_id,
                "file_name": file_name,
                "repository": repository,
                "chunk_type": chunk_type,
                "start_line": start_line,
                "end_line": end_line,
                "content": content,
                "distance": float(distance),
            }
        )

    return results


# ============================================================
# Test Search
# ============================================================

def main() -> None:

    query = input(
        "\nEnter your code search query: "
    ).strip()

    if not query:

        print("Query cannot be empty.")
        sys.exit(1)

    results = search_code(query)

    print("\n" + "=" * 60)
    print("  Search Results")
    print("=" * 60)

    if not results:

        print("\nNo results found.")
        return

    for rank, result in enumerate(
        results,
        start=1,
    ):

        print(f"\n[{rank}] {result['file_name']}")
        print(
            f"Repository : "
            f"{result['repository']}"
        )

        print(
            f"Chunk ID   : "
            f"{result['chunk_id']}"
        )

        print(
            f"Lines      : "
            f"{result['start_line']}-"
            f"{result['end_line']}"
        )

        print(
            f"Distance   : "
            f"{result['distance']:.4f}"
        )

        print("-" * 60)

        print(
            result["content"][:500]
        )


if __name__ == "__main__":
    main()