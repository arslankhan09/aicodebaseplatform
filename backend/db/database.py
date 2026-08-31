from __future__ import annotations

import psycopg

from backend.core.config import DATABASE_URL


def get_connection():
    if not DATABASE_URL:
        raise ValueError(
            "DATABASE_URL is not set in .env"
        )

    return psycopg.connect(DATABASE_URL)