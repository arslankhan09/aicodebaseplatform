from __future__ import annotations

import json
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

METADATA_FILE = BASE_DIR / "metadata.json"

# .env is in the project root
ENV_FILE = BASE_DIR.parent / ".env"

load_dotenv(ENV_FILE)

DATABASE_URL = os.getenv("DATABASE_URL")


# ============================================================
# Load Metadata
# ============================================================

def load_metadata() -> list[dict]:
    """
    Read metadata.json produced by scanner.py.
    """

    if not METADATA_FILE.exists():
        raise FileNotFoundError(
            f"Metadata file not found: {METADATA_FILE}\n"
            "Run `ingestion/scanner.py` first."
        )

    with METADATA_FILE.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, list):
        raise ValueError(
            f"Expected a JSON list in {METADATA_FILE}, "
            f"got {type(data).__name__}."
        )

    return data


# ============================================================
# Database Helpers
# ============================================================

def _upsert_repository(
    cur: psycopg.Cursor,
    cache: dict[str, int],
    name: str,
) -> int:
    """
    Insert repository if it doesn't exist.

    If repository already exists, update updated_at
    and return its ID.
    """

    if name in cache:
        return cache[name]

    cur.execute(
        """
        INSERT INTO repositories (name)
        VALUES (%s)
        ON CONFLICT (name)
        DO UPDATE SET
            updated_at = CURRENT_TIMESTAMP
        RETURNING id;
        """,
        (name,),
    )

    row = cur.fetchone()

    if row is None:
        raise RuntimeError(
            f"Could not retrieve repository ID for: {name}"
        )

    repository_id: int = row[0]

    cache[name] = repository_id

    return repository_id


def _upsert_file(
    cur: psycopg.Cursor,
    repository_id: int,
    item: dict,
) -> None:
    """
    Insert or update a file row.

    The combination of repository_id + file_path
    uniquely identifies a file inside a repository.
    """

    cur.execute(
        """
        INSERT INTO files (
            repository_id,
            file_path,
            file_name,
            extension,
            language,
            file_size,
            line_count
        )
        VALUES (
            %s,
            %s,
            %s,
            %s,
            %s,
            %s,
            %s
        )
        ON CONFLICT (repository_id, file_path)
        DO UPDATE SET
            file_name = EXCLUDED.file_name,
            extension = EXCLUDED.extension,
            language = EXCLUDED.language,
            file_size = EXCLUDED.file_size,
            line_count = EXCLUDED.line_count,
            updated_at = CURRENT_TIMESTAMP;
        """,
        (
            repository_id,
            item["file_path"],
            item["file_name"],
            item["extension"],
            item["language"],
            item["file_size"],
            item["line_count"],
        ),
    )


# ============================================================
# Metadata Ingestion
# ============================================================

def ingest_metadata() -> None:
    """
    Load metadata.json and insert/update repository
    and file records in PostgreSQL.
    """

    # --------------------------------------------------------
    # Check DATABASE_URL
    # --------------------------------------------------------

    if not DATABASE_URL:
        log.error(
            "DATABASE_URL is not set. "
            "Add it to your .env file and try again."
        )
        sys.exit(1)

    # --------------------------------------------------------
    # Load metadata
    # --------------------------------------------------------

    try:
        metadata = load_metadata()

    except (
        FileNotFoundError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        log.error("Failed to load metadata: %s", exc)
        sys.exit(1)

    # --------------------------------------------------------
    # Header
    # --------------------------------------------------------

    print("\n" + "=" * 44)
    print("  Metadata Ingestion")
    print("=" * 44)

    print(f"Records to process : {len(metadata)}")

    # Don't print the password
    database_target = DATABASE_URL.split("@")[-1]

    print(f"Target database    : {database_target}")

    # --------------------------------------------------------
    # Counters
    # --------------------------------------------------------

    succeeded = 0
    failed = 0

    repository_cache: dict[str, int] = {}

    # --------------------------------------------------------
    # Database connection
    # --------------------------------------------------------

    try:
        with psycopg.connect(DATABASE_URL) as conn:

            for index, item in enumerate(metadata, start=1):

                repository_name = item.get(
                    "repository",
                    "",
                )

                file_path = item.get(
                    "file_path",
                    "?",
                )

                # ------------------------------------------------
                # Validate repository name
                # ------------------------------------------------

                if not repository_name:
                    log.warning(
                        "Record %d has no repository field. "
                        "Skipping.",
                        index,
                    )

                    failed += 1
                    continue

                try:

                    # --------------------------------------------
                    # One transaction per file
                    # --------------------------------------------

                    with conn.transaction():

                        with conn.cursor() as cur:

                            # -------------------------------
                            # Repository
                            # -------------------------------

                            repository_id = _upsert_repository(
                                cur=cur,
                                cache=repository_cache,
                                name=repository_name,
                            )

                            # -------------------------------
                            # File
                            # -------------------------------

                            _upsert_file(
                                cur=cur,
                                repository_id=repository_id,
                                item=item,
                            )

                    succeeded += 1

                    log.info(
                        "[%d/%d] %s / %s",
                        index,
                        len(metadata),
                        repository_name,
                        file_path,
                    )

                except (KeyError, psycopg.Error) as exc:

                    failed += 1

                    log.warning(
                        "Record %d (%s / %s) failed: %s",
                        index,
                        repository_name,
                        file_path,
                        exc,
                    )

                    # --------------------------------------------
                    # PostgreSQL diagnostics
                    # --------------------------------------------

                    if isinstance(exc, psycopg.Error):

                        log.warning(
                            "SQLSTATE: %s",
                            exc.sqlstate,
                        )

                        log.warning(
                            "DETAIL: %s",
                            exc.diag.message_detail,
                        )

                        log.warning(
                            "CONSTRAINT: %s",
                            exc.diag.constraint_name,
                        )

                        log.warning(
                            "TABLE: %s",
                            exc.diag.table_name,
                        )

                        log.warning(
                            "COLUMN: %s",
                            exc.diag.column_name,
                        )

    except psycopg.OperationalError as exc:

        log.error(
            "Cannot connect to the database: %s",
            exc,
        )

        log.error(
            "Check that DATABASE_URL in your .env is correct "
            "and that PostgreSQL is running.",
        )

        sys.exit(1)

    # --------------------------------------------------------
    # Summary
    # --------------------------------------------------------

    print("\n" + "=" * 44)
    print("  Ingestion complete")
    print("=" * 44)

    print(f"Succeeded : {succeeded}")
    print(f"Failed    : {failed}")
    print(f"Total     : {len(metadata)}")

    print()


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    ingest_metadata()