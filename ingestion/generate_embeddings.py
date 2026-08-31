from __future__ import annotations

import logging
import os
import sys

import psycopg
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer


# ============================================================
# Logging
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    datefmt="%H:%M:%S",
)

log = logging.getLogger(__name__)


# ============================================================
# Configuration
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

ENV_FILE = os.path.join(
    PROJECT_ROOT,
    ".env",
)

load_dotenv(ENV_FILE)

DATABASE_URL = os.getenv("DATABASE_URL")

MODEL_NAME = "sentence-transformers/all-mpnet-base-v2"

BATCH_SIZE = 8


# ============================================================
# Generate Embeddings
# ============================================================

def generate_embeddings() -> None:

    if not DATABASE_URL:
        log.error(
            "DATABASE_URL is not set. "
            "Check your .env file."
        )
        sys.exit(1)

    print("\n" + "=" * 50)
    print("  Code Embedding Generation")
    print("=" * 50)

    # --------------------------------------------------------
    # Load embedding model
    # --------------------------------------------------------

    print(f"Loading model: {MODEL_NAME}")

    model = SentenceTransformer(MODEL_NAME)

    print("Embedding model loaded.")

    # --------------------------------------------------------
    # Connect to PostgreSQL
    # --------------------------------------------------------

    try:
        with psycopg.connect(DATABASE_URL) as conn:

            with conn.cursor() as cur:

                cur.execute(
                    """
                    SELECT
                        id,
                        content
                    FROM code_chunks
                    WHERE embedding IS NULL
                    ORDER BY id;
                    """
                )

                rows = cur.fetchall()

                print(
                    f"Chunks requiring embeddings: {len(rows)}"
                )

                if not rows:
                    print(
                        "All chunks already have embeddings."
                    )
                    return

                # ------------------------------------------------
                # Process in batches
                # ------------------------------------------------

                total = len(rows)

                for start in range(
                    0,
                    total,
                    BATCH_SIZE,
                ):

                    batch = rows[
                        start:start + BATCH_SIZE
                    ]

                    chunk_ids = [
                        row[0]
                        for row in batch
                    ]

                    contents = [
                        row[1]
                        for row in batch
                    ]

                    embeddings = model.encode(
                        contents,
                        normalize_embeddings=True,
                        show_progress_bar=False,
                    )

                    for chunk_id, embedding in zip(
                        chunk_ids,
                        embeddings,
                    ):

                        vector = embedding.tolist()

                        if len(vector) != 768:
                            raise ValueError(
                                f"Expected 768 dimensions, "
                                f"got {len(vector)}."
                            )

                        cur.execute(
                            """
                            UPDATE code_chunks
                            SET embedding = %s::vector
                            WHERE id = %s;
                            """,
                            (
                                str(vector),
                                chunk_id,
                            ),
                        )

                    conn.commit()

                    processed = min(
                        start + BATCH_SIZE,
                        total,
                    )

                    log.info(
                        "Embedded %d/%d chunks",
                        processed,
                        total,
                    )

    except psycopg.Error as exc:

        log.error(
            "Database error: %s",
            exc,
        )

        sys.exit(1)

    print("\n" + "=" * 50)
    print("  Embedding Generation Complete")
    print("=" * 50)
    print(f"Embeddings generated : {total}")
    print("=" * 50)


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    generate_embeddings()