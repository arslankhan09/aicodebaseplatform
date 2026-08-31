from __future__ import annotations

import os
from typing import Any

import psycopg
from dotenv import load_dotenv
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

DEFAULT_TOP_K = 5

EMBEDDING_DIMENSION = 768

# Maximum allowed cosine distance.
# Lower distance = more similar.
MAX_DISTANCE = 0.75


# ============================================================
# Embedding Model
# ============================================================

_model: SentenceTransformer | None = None


def get_embedding_model() -> SentenceTransformer:
    """
    Load the embedding model once and reuse it.
    """

    global _model

    if _model is None:
        print("Loading embedding model...")

        _model = SentenceTransformer(MODEL_NAME)

        print("Embedding model loaded.")

    return _model


# ============================================================
# Generate Query Embedding
# ============================================================

def generate_query_embedding(query: str) -> list[float]:
    """
    Convert a natural-language query into a
    normalized 768-dimensional embedding.
    """

    if not query.strip():
        raise ValueError("Query cannot be empty.")

    model = get_embedding_model()

    embedding = model.encode(
        query,
        normalize_embeddings=True,
    )

    vector = embedding.tolist()

    if len(vector) != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Expected {EMBEDDING_DIMENSION} dimensions, "
            f"got {len(vector)}"
        )

    return vector


# ============================================================
# Vector Search
# ============================================================

def search_code(
    query: str,
    top_k: int = DEFAULT_TOP_K,
    max_distance: float = MAX_DISTANCE,
) -> list[dict[str, Any]]:
    """
    Search code chunks using PostgreSQL + pgvector.

    Retrieval process:

        Query
          ↓
        Query Embedding
          ↓
        pgvector similarity search
          ↓
        Top-K candidates
          ↓
        Distance threshold
          ↓
        Relevant chunks

    Lower distance means higher similarity.

    Returns a list of dictionaries containing:

        - chunk_id
        - file_id
        - file_name
        - repository
        - chunk_type
        - start_line
        - end_line
        - content
        - distance
    """

    # --------------------------------------------------------
    # Validation
    # --------------------------------------------------------

    if not DATABASE_URL:
        raise ValueError(
            "DATABASE_URL is not set in .env"
        )

    if not query.strip():
        raise ValueError(
            "Query cannot be empty."
        )

    if top_k <= 0:
        raise ValueError(
            "top_k must be greater than 0."
        )

    if max_distance <= 0:
        raise ValueError(
            "max_distance must be greater than 0."
        )

    # --------------------------------------------------------
    # Generate query embedding
    # --------------------------------------------------------

    query_embedding = generate_query_embedding(query)

    vector_string = str(query_embedding)

    # --------------------------------------------------------
    # PostgreSQL + pgvector
    # --------------------------------------------------------

    sql = """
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

        WHERE
            cc.embedding IS NOT NULL

        ORDER BY
            cc.embedding <=> %s::vector

        LIMIT %s;
    """

    with psycopg.connect(DATABASE_URL) as conn:

        with conn.cursor() as cur:

            cur.execute(
                sql,
                (
                    vector_string,
                    vector_string,
                    top_k,
                ),
            )

            rows = cur.fetchall()

    # --------------------------------------------------------
    # Convert database rows
    # --------------------------------------------------------

    results: list[dict[str, Any]] = []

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

        distance = float(distance)

        # ----------------------------------------------------
        # Distance Threshold
        # ----------------------------------------------------

        if distance > max_distance:
            continue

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
                "distance": distance,
            }
        )

    return results


# ============================================================
# Test
# ============================================================

def main() -> None:

    print("=" * 60)
    print("Codebase Vector Search")
    print("=" * 60)

    print(
        f"\nDistance threshold: {MAX_DISTANCE}"
    )

    query = input(
        "\nEnter your code search query: "
    ).strip()

    if not query:
        print("Query cannot be empty.")
        return

    results = search_code(
        query=query,
        top_k=DEFAULT_TOP_K,
        max_distance=MAX_DISTANCE,
    )

    print("\n" + "=" * 60)
    print("Search Results")
    print("=" * 60)

    if not results:

        print(
            "\nNo relevant results found."
        )

        print(
            f"All results had distance > "
            f"{MAX_DISTANCE}"
        )

        return

    print(
        f"\nFound {len(results)} relevant "
        f"chunks."
    )

    for rank, result in enumerate(
        results,
        start=1,
    ):

        print(
            f"\n[{rank}] "
            f"{result['file_name']}"
        )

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


# ============================================================
# Entry Point
# ============================================================

if __name__ == "__main__":
    main()