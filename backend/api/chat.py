from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.api.auth import get_current_user


# ============================================================
# ROUTER
# ============================================================

router = APIRouter(
    prefix="/api/codebase",
    tags=["Codebase Chat"],
)


# ============================================================
# REQUEST SCHEMA
# ============================================================

class ChatRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        description="Natural-language question about the codebase.",
    )

    repository_id: int | str | None = None

    repository: str | None = None


# ============================================================
# RAG IMPORT
# ============================================================

try:
    from ingestion.rag_pipeline import ask_rag

except ImportError as exc:
    ask_rag = None
    RAG_IMPORT_ERROR = exc

else:
    RAG_IMPORT_ERROR = None


# ============================================================
# CHAT ENDPOINT
# ============================================================

@router.post("/chat")
def chat(
    request: ChatRequest,
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Ask a natural-language question about the indexed codebase.

    Flow:

        React
          ↓
        FastAPI
          ↓
        JWT authentication
          ↓
        ask_rag()
          ↓
        Vector retrieval
          ↓
        LLM
          ↓
        Answer + sources
          ↓
        React
    """

    # --------------------------------------------------------
    # Validate question
    # --------------------------------------------------------

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty.",
        )

    # --------------------------------------------------------
    # Check RAG import
    # --------------------------------------------------------

    if ask_rag is None:
        raise HTTPException(
            status_code=500,
            detail=(
                "RAG pipeline could not be imported. "
                "Check ingestion/rag_pipeline.py. "
                f"Original error: {RAG_IMPORT_ERROR}"
            ),
        )

    # --------------------------------------------------------
    # Run RAG
    # --------------------------------------------------------

    try:
        rag_result = ask_rag(question)

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"RAG generation failed: {str(exc)}",
        ) from exc

    # --------------------------------------------------------
    # Normalize RAG response
    # --------------------------------------------------------

    if isinstance(rag_result, dict):

        answer = (
            rag_result.get("answer")
            or rag_result.get("response")
            or rag_result.get("generated_answer")
            or ""
        )

        sources = (
            rag_result.get("sources")
            or rag_result.get("context")
            or rag_result.get("retrieved_chunks")
            or []
        )

        return {
            "question": question,
            "answer": answer,
            "sources": sources,
            "repository_id": request.repository_id,
            "repository": request.repository,
        }

    # --------------------------------------------------------
    # If RAG returns a plain string
    # --------------------------------------------------------

    return {
        "question": question,
        "answer": str(rag_result),
        "sources": [],
        "repository_id": request.repository_id,
        "repository": request.repository,
    }