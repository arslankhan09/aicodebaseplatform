
from __future__ import annotations

import json
import os

from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

from rag_pipeline import ask_rag
from vector_search import search_code


# ============================================================
# Configuration
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(BASE_DIR)

ENV_FILE = os.path.join(PROJECT_ROOT, ".env")
load_dotenv(ENV_FILE)

MODEL_NAME = "sentence-transformers/all-mpnet-base-v2"

OUTPUT_FILE = os.path.join(
    BASE_DIR,
    "evaluation_results.json",
)

# Similarity thresholds
ANSWER_THRESHOLD = 0.50
CONTEXT_THRESHOLD = 0.45


# ============================================================
# Evaluation Dataset
# ============================================================

EVALUATION_DATASET = [
    {
        "question": "How is audio converted to text?",
        "reference_answer": (
            "Audio is recorded and saved as an audio file. "
            "The audio file is sent to Groq's Whisper model "
            "using the audio transcription API, and the "
            "transcription text is returned."
        ),
        "expected_files": [
            "audio_to_text.py",
            "gardio_app.py"
        ],
    },

    {
        "question": "Which file handles audio transcription?",
        "reference_answer": (
            "The audio transcription functionality is "
            "implemented in audio_to_text.py."
        ),
        "expected_files": [
            "audio_to_text.py"
        ],
    },

    {
        "question": "Which model is used for speech to text?",
        "reference_answer": (
            "The project uses a Groq Whisper model for "
            "speech-to-text transcription."
        ),
        "expected_files": [
            "audio_to_text.py",
            "README.md",
            "gardio_app.py"
        ],
    },

    {
        "question": "How is text converted to speech?",
        "reference_answer": (
            "The project uses text-to-speech libraries such "
            "as gTTS and ElevenLabs to convert text into audio."
        ),
        "expected_files": [
            "text_to_speech.py",
            "gardio_app.py"
        ],
    },

    {
        "question": "What does the AI Vision Assistant do?",
        "reference_answer": (
            "The AI Vision Assistant captures camera snapshots, "
            "accepts voice queries, transcribes audio, analyzes "
            "visual context, and generates spoken responses."
        ),
        "expected_files": [
            "README.md",
            "gardio_app.py",
        ],
    },
]


# ============================================================
# Convert Anything To Text
# ============================================================

def extract_text(value) -> str:
    """
    Convert a RAG answer or normal value into plain text.

    Handles:
        str
        dict with 'answer'
        dict with 'content'
        None
        other values
    """

    if value is None:
        return ""

    # Normal string
    if isinstance(value, str):
        return value.strip()

    # RAG result dictionary
    if isinstance(value, dict):
        # Most important case
        if "answer" in value:
            return str(value["answer"]).strip()

        # Fallback
        if "content" in value:
            return str(value["content"]).strip()

        # Last fallback
        return str(value).strip()

    return str(value).strip()


# ============================================================
# Semantic Similarity
# ============================================================

def semantic_similarity(
    model: SentenceTransformer,
    text_a,
    text_b,
) -> float:
    """
    Calculate semantic similarity between two text values.

    SentenceTransformer receives ONLY strings.
    """

    text_a = extract_text(text_a)
    text_b = extract_text(text_b)

    if not text_a:
        raise ValueError(
            "First text is empty. Cannot calculate similarity."
        )

    if not text_b:
        raise ValueError(
            "Second text is empty. Cannot calculate similarity."
        )

    embeddings = model.encode(
        [text_a, text_b],
        normalize_embeddings=True,
        convert_to_numpy=True,
    )

    # Because embeddings are normalized,
    # dot product = cosine similarity.
    similarity = float(
        embeddings[0] @ embeddings[1]
    )

    # Keep score inside [0, 1]
    similarity = max(0.0, min(1.0, similarity))

    return similarity


# ============================================================
# Retrieval Evaluation
# ============================================================

def evaluate_retrieval(
    results: list[dict],
    expected_files: list[str],
) -> dict:

    retrieved_files = [
        result["file_name"]
        for result in results
    ]

    matched_files = [
        file_name
        for file_name in expected_files
        if file_name in retrieved_files
    ]

    # Recall:
    # How many expected files were retrieved?
    recall = (
        len(matched_files) / len(expected_files)
        if expected_files
        else 0.0
    )

    # Precision:
    # How many retrieved files are actually expected?
    relevant_count = sum(
        1
        for result in results
        if result["file_name"] in expected_files
    )

    precision = (
        relevant_count / len(results)
        if results
        else 0.0
    )

    return {
        "retrieved_files": retrieved_files,
        "expected_files": expected_files,
        "matched_files": matched_files,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
    }


# ============================================================
# Evaluate One Question
# ============================================================

def evaluate_question(
    item: dict,
    evaluation_model: SentenceTransformer,
) -> dict:

    question = item["question"]
    reference_answer = item["reference_answer"]
    expected_files = item["expected_files"]

    print("\n" + "=" * 70)
    print(f"QUESTION: {question}")
    print("=" * 70)

    # --------------------------------------------------------
    # 1. Retrieve relevant code
    # --------------------------------------------------------

    print("\n[1/3] Retrieving code...")

    retrieved_results = search_code(
        query=question,
        top_k=5,
    )

    retrieval_metrics = evaluate_retrieval(
        retrieved_results,
        expected_files,
    )

    # --------------------------------------------------------
    # 2. Generate RAG answer
    # --------------------------------------------------------

    print("\n[2/3] Generating RAG answer...")

    generated_answer = ask_rag(question)

    # IMPORTANT:
    # Convert RAG result to plain text before evaluation.
    generated_answer_text = extract_text(
        generated_answer
    )

    if not generated_answer_text:
        generated_answer_text = (
            "No answer was generated."
        )

    # --------------------------------------------------------
    # 3. Evaluate answer
    # --------------------------------------------------------

    print("\n[3/3] Evaluating answer...")

    answer_similarity = semantic_similarity(
        evaluation_model,
        generated_answer_text,
        reference_answer,
    )

    # --------------------------------------------------------
    # Evaluate retrieved context
    # --------------------------------------------------------

    context_scores = []

    for result in retrieved_results:

        content = extract_text(
            result.get("content", "")
        )

        if not content:
            continue

        score = semantic_similarity(
            evaluation_model,
            content,
            reference_answer,
        )

        context_scores.append(score)

    if context_scores:

        best_context_score = max(
            context_scores
        )

        average_context_score = (
            sum(context_scores)
            / len(context_scores)
        )

    else:

        best_context_score = 0.0
        average_context_score = 0.0

    # --------------------------------------------------------
    # Pass / Fail
    # --------------------------------------------------------

    answer_pass = (
        answer_similarity >= ANSWER_THRESHOLD
    )

    context_pass = (
        best_context_score >= CONTEXT_THRESHOLD
    )

    # --------------------------------------------------------
    # Overall score
    # --------------------------------------------------------

    retrieval_score = (
        retrieval_metrics["recall"]
    )

    overall_score = (
        retrieval_score * 0.30
        + answer_similarity * 0.40
        + best_context_score * 0.30
    )

    # --------------------------------------------------------
    # Result
    # --------------------------------------------------------

    evaluation_result = {

        "question": question,

        "reference_answer": reference_answer,

        "generated_answer": generated_answer_text,

        "retrieval": retrieval_metrics,

        "context": {
            "best_similarity": round(
                best_context_score,
                4,
            ),

            "average_similarity": round(
                average_context_score,
                4,
            ),

            "pass": context_pass,
        },

        "answer": {
            "semantic_similarity": round(
                answer_similarity,
                4,
            ),

            "pass": answer_pass,
        },

        "overall_score": round(
            overall_score,
            4,
        ),

        "overall_percentage": round(
            overall_score * 100,
            2,
        ),
    }

    # --------------------------------------------------------
    # Display
    # --------------------------------------------------------

    print("\nGenerated Answer:")
    print(generated_answer_text)

    print("\nEvaluation Metrics:")

    print(
        f"Retrieval Precision : "
        f"{retrieval_metrics['precision']:.2%}"
    )

    print(
        f"Retrieval Recall    : "
        f"{retrieval_metrics['recall']:.2%}"
    )

    print(
        f"Best Context Score  : "
        f"{best_context_score:.2%}"
    )

    print(
        f"Answer Similarity   : "
        f"{answer_similarity:.2%}"
    )

    print(
        f"Overall Score       : "
        f"{overall_score:.2%}"
    )

    return evaluation_result


# ============================================================
# Run Full Evaluation
# ============================================================

def run_evaluation() -> None:

    print("\n" + "=" * 70)
    print("                  RAG EVALUATION")
    print("=" * 70)

    print("\nLoading evaluation model...")

    evaluation_model = SentenceTransformer(
        MODEL_NAME
    )

    print("Evaluation model loaded.")

    all_results = []

    # --------------------------------------------------------
    # Run every test
    # --------------------------------------------------------

    for index, item in enumerate(
        EVALUATION_DATASET,
        start=1,
    ):

        print(
            f"\n\n######## TEST "
            f"{index}/{len(EVALUATION_DATASET)} ########"
        )

        result = evaluate_question(
            item,
            evaluation_model,
        )

        all_results.append(
            result
        )

    # --------------------------------------------------------
    # Calculate averages
    # --------------------------------------------------------

    total = len(all_results)

    if total == 0:
        print("No evaluation results.")
        return

    avg_precision = sum(
        result["retrieval"]["precision"]
        for result in all_results
    ) / total

    avg_recall = sum(
        result["retrieval"]["recall"]
        for result in all_results
    ) / total

    avg_context = sum(
        result["context"]["best_similarity"]
        for result in all_results
    ) / total

    avg_answer = sum(
        result["answer"]["semantic_similarity"]
        for result in all_results
    ) / total

    avg_overall = sum(
        result["overall_score"]
        for result in all_results
    ) / total

    summary = {

        "total_questions": total,

        "average_retrieval_precision": round(
            avg_precision,
            4,
        ),

        "average_retrieval_recall": round(
            avg_recall,
            4,
        ),

        "average_context_similarity": round(
            avg_context,
            4,
        ),

        "average_answer_similarity": round(
            avg_answer,
            4,
        ),

        "average_overall_score": round(
            avg_overall,
            4,
        ),

        "average_overall_percentage": round(
            avg_overall * 100,
            2,
        ),
    }

    # --------------------------------------------------------
    # Save JSON
    # --------------------------------------------------------

    output = {
        "summary": summary,
        "tests": all_results,
    }

    with open(
        OUTPUT_FILE,
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            output,
            file,
            indent=4,
            ensure_ascii=False,
        )

    # --------------------------------------------------------
    # Final report
    # --------------------------------------------------------

    print("\n\n" + "=" * 70)
    print("                 EVALUATION SUMMARY")
    print("=" * 70)

    print(
        f"\nQuestions evaluated : {total}"
    )

    print(
        f"Retrieval Precision : "
        f"{avg_precision:.2%}"
    )

    print(
        f"Retrieval Recall    : "
        f"{avg_recall:.2%}"
    )

    print(
        f"Context Similarity  : "
        f"{avg_context:.2%}"
    )

    print(
        f"Answer Similarity   : "
        f"{avg_answer:.2%}"
    )

    print(
        f"Overall RAG Score   : "
        f"{avg_overall:.2%}"
    )

    print(
        "\nDetailed results saved to:"
    )

    print(OUTPUT_FILE)

    print("\n" + "=" * 70)


# ============================================================
# Main
# ============================================================

if __name__ == "__main__":
    run_evaluation()
