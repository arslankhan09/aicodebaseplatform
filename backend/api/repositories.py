from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException

from backend.api.auth import get_current_user
from backend.db.database import get_connection


router = APIRouter(
    prefix="/api/repositories",
    tags=["Repositories"],
)


# ============================================================
# GET REPOSITORIES
# ============================================================

@router.get("")
def get_repositories(
    current_user=Depends(get_current_user),
):
    try:
        with get_connection() as conn:
            with conn.cursor() as cur:

                cur.execute(
                    """
                    SELECT
                        id,
                        name,
                        created_at,
                        updated_at
                    FROM repositories
                    ORDER BY id ASC;
                    """
                )

                rows = cur.fetchall()

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Failed to load repositories.",
        ) from exc

    repositories = []

    for row in rows:
        repositories.append(
            {
                "id": row[0],
                "name": row[1],
                "created_at": row[2],
                "updated_at": row[3],
            }
        )

    return repositories