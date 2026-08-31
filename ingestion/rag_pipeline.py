from __future__ import annotations

from typing import Any

from ingestion.vector_search import search_code
from ingestion.groq_llm import generate_answer


# ============================================================
# Configuration
# ============================================================

DEFAULT_TOP_K = 5


# ============================================================
# Build Context
# ============================================================

def build_context(
    results: list[dict[str, Any]]
) -> str:
    """
    Convert retrieved code chunks into
    structured LLM context.
    """

    context_parts: list[str] = []

    for index, result in enumerate(
        results,
        start=1,
    ):

        context_parts.append(
            f"""
--- CODE CHUNK {index} ---

Repository:
{result["repository"]}

File:
{result["file_name"]}

Lines:
{result["start_line"]}-{result["end_line"]}

Chunk Type:
{result["chunk_type"]}

Vector Distance:
{result["distance"]:.4f}

Code:
{result["content"]}
"""
        )

    return "\n".join(
        context_parts
    )


# ============================================================
# RAG Query
# ============================================================

def ask_rag(
    question: str,
    top_k: int = DEFAULT_TOP_K,
) -> dict[str, Any]:
    """
    Complete RAG pipeline:

        Question
            ↓
        Vector Search
            ↓
        Context
            ↓
        Groq
            ↓
        Answer + Sources
    """

    if not question.strip():
        raise ValueError(
            "Question cannot be empty."
        )

    # --------------------------------------------------------
    # Retrieval
    # --------------------------------------------------------

    results = search_code(
        query=question,
        top_k=top_k,
    )

    if not results:

        return {
            "question": question,
            "answer": (
                "I could not find relevant code "
                "in the codebase."
            ),
            "sources": [],
        }

    # --------------------------------------------------------
    # Build Context
    # --------------------------------------------------------

    context = build_context(
        results
    )

    # --------------------------------------------------------
    # Generate Answer
    # --------------------------------------------------------

    answer = generate_answer(
        question=question,
        context=context,
    )

    # --------------------------------------------------------
    # Sources
    # --------------------------------------------------------

    sources = []

    for result in results:

        sources.append(
            {
                "chunk_id": result["chunk_id"],
                "file_id": result["file_id"],
                "file_name": result["file_name"],
                "repository": result["repository"],
                "start_line": result["start_line"],
                "end_line": result["end_line"],
                "distance": result["distance"],
            }
        )

    return {
        "question": question,
        "answer": answer,
        "sources": sources,
    }


# ============================================================
# CLI Test
# ============================================================

def main() -> None:

    print("=" * 60)
    print("Codebase RAG Assistant")
    print("=" * 60)

    question = input(
        "\nAsk a question about your codebase: "
    ).strip()

    if not question:
        print("Question cannot be empty.")
        return

    print("\nSearching codebase...")

    result = ask_rag(
        question=question,
        top_k=5,
    )

    print("\n" + "=" * 60)
    print("Answer")
    print("=" * 60)

    print(
        result["answer"]
    )

    print("\n" + "=" * 60)
    print("Sources")
    print("=" * 60)

    for index, source in enumerate(
        result["sources"],
        start=1,
    ):

        print(
            f"\n[{index}] "
            f"{source['file_name']}"
        )

        print(
            f"Repository : "
            f"{source['repository']}"
        )

        print(
            f"Lines      : "
            f"{source['start_line']}-"
            f"{source['end_line']}"
        )

        print(
            f"Distance   : "
            f"{source['distance']:.4f}"
        )


if __name__ == "__main__":
    main()

