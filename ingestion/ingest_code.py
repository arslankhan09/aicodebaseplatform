from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv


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

BASE_DIR = Path(__file__).resolve().parent

PROJECT_ROOT = BASE_DIR.parent
DATASET_DIR = PROJECT_ROOT / "dataset"

ENV_FILE = PROJECT_ROOT / ".env"

load_dotenv(ENV_FILE)

DATABASE_URL = os.getenv("DATABASE_URL")


# ============================================================
# Chunk Configuration
# ============================================================

CHUNK_SIZE = 100
CHUNK_OVERLAP = 10


# ============================================================
# Allowed Extensions
# ============================================================

ALLOWED_EXTENSIONS = {
    ".py",
    ".js",
    ".jsx",
    ".ts",
    ".tsx",
    ".java",
    ".cpp",
    ".c",
    ".go",
    ".rs",
    ".md",
    ".json",
    ".yaml",
    ".yml",
}


# ============================================================
# Read File
# ============================================================

def read_file(file_path: Path) -> str:
    """Read source file safely."""

    return file_path.read_text(
        encoding="utf-8",
        errors="ignore",
    )


# ============================================================
# Create Chunks
# ============================================================

def create_chunks(content: str) -> list[dict]:
    """
    Split source code into overlapping line-based chunks.
    """

    lines = content.splitlines()

    if not lines:
        return []

    chunks = []

    start = 0

    while start < len(lines):

        end = min(
            start + CHUNK_SIZE,
            len(lines),
        )

        chunk_content = "\n".join(
            lines[start:end]
        )

        chunks.append(
            {
                "content": chunk_content,
                "start_line": start + 1,
                "end_line": end,
            }
        )

        if end >= len(lines):
            break

        start = end - CHUNK_OVERLAP

    return chunks


# ============================================================
# Get File ID
# ============================================================

def get_file_id(
    cur: psycopg.Cursor,
    repository_name: str,
    file_path: str,
) -> int | None:
    """
    Find file ID using repository name and file path.
    """

    cur.execute(
        """
        SELECT f.id
        FROM files f
        JOIN repositories r
            ON r.id = f.repository_id
        WHERE r.name = %s
          AND f.file_path = %s;
        """,
        (
            repository_name,
            file_path,
        ),
    )

    row = cur.fetchone()

    if row is None:
        return None

    return row[0]


# ============================================================
# Delete Existing Chunks
# ============================================================

def delete_existing_chunks(
    cur: psycopg.Cursor,
    file_id: int,
) -> None:
    """
    Remove old chunks before re-ingestion.

    This makes the ingestion script safe to run again.
    """

    cur.execute(
        """
        DELETE FROM code_chunks
        WHERE file_id = %s;
        """,
        (file_id,),
    )


# ============================================================
# Insert Chunk
# ============================================================

def insert_chunk(
    cur: psycopg.Cursor,
    file_id: int,
    chunk: dict,
) -> None:
    """Insert one code chunk."""

    cur.execute(
        """
        INSERT INTO code_chunks (
            file_id,
            symbol_id,
            chunk_type,
            content,
            start_line,
            end_line,
            purpose
        )
        VALUES (
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s
        );
        """,
        (
            file_id,
            None,
            "code",
            chunk["content"],
            chunk["start_line"],
            chunk["end_line"],
            "source code chunk",
        ),
    )


# ============================================================
# Process Repository
# ============================================================

def process_repository(
    conn: psycopg.Connection,
    repository_path: Path,
) -> tuple[int, int]:
    """
    Process all supported files inside one repository.

    Returns:
        files_processed, chunks_created
    """

    files_processed = 0
    chunks_created = 0

    repository_name = repository_path.name

    log.info(
        "Processing repository: %s",
        repository_name,
    )

    for file_path in repository_path.rglob("*"):

        if not file_path.is_file():
            continue

        if file_path.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue

        relative_path = str(
            file_path.relative_to(repository_path)
        )

        try:
            content = read_file(file_path)

            chunks = create_chunks(content)

            with conn.transaction():

                with conn.cursor() as cur:

                    file_id = get_file_id(
                        cur,
                        repository_name,
                        relative_path,
                    )

                    if file_id is None:
                        log.warning(
                            "File not found in database: %s / %s",
                            repository_name,
                            relative_path,
                        )
                        continue

                    delete_existing_chunks(
                        cur,
                        file_id,
                    )

                    for chunk in chunks:
                        insert_chunk(
                            cur,
                            file_id,
                            chunk,
                        )

            files_processed += 1
            chunks_created += len(chunks)

            log.info(
                "  %-40s → %d chunks",
                relative_path,
                len(chunks),
            )

        except Exception as exc:
            log.error(
                "Failed: %s / %s → %s",
                repository_name,
                relative_path,
                exc,
            )

    return files_processed, chunks_created


# ============================================================
# Main Ingestion
# ============================================================

def ingest_code() -> None:
    """Read repositories and populate code_chunks."""

    if not DATABASE_URL:
        log.error(
            "DATABASE_URL is not set. "
            "Add it to your .env file."
        )
        sys.exit(1)

    if not DATASET_DIR.exists():
        log.error(
            "Dataset directory not found: %s",
            DATASET_DIR,
        )
        sys.exit(1)

    print("\n" + "=" * 50)
    print("  Code Chunk Ingestion")
    print("=" * 50)

    total_files = 0
    total_chunks = 0

    try:
        with psycopg.connect(DATABASE_URL) as conn:

            repositories = [
                path
                for path in DATASET_DIR.iterdir()
                if path.is_dir()
            ]

            if not repositories:
                log.warning(
                    "No repositories found in %s",
                    DATASET_DIR,
                )
                return

            for repository_path in repositories:

                files, chunks = process_repository(
                    conn,
                    repository_path,
                )

                total_files += files
                total_chunks += chunks

    except psycopg.OperationalError as exc:
        log.error(
            "Cannot connect to database: %s",
            exc,
        )
        sys.exit(1)

    print("\n" + "=" * 50)
    print("  Code Ingestion Complete")
    print("=" * 50)
    print(f"Files processed : {total_files}")
    print(f"Chunks created  : {total_chunks}")
    print("=" * 50)


# ============================================================
# Entry Point
# ============================================================

if __name__ == "__main__":
    ingest_code()