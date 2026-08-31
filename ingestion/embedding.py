from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path
from typing import Any

import numpy as np
from dotenv import load_dotenv
from sentence_transformers import SentenceTransformer

# Load .env from the project root (one level above ingestion/)
load_dotenv(Path(__file__).resolve().parent.parent / ".env")

# ============================================================
# Logging
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)s  %(message)s",
    datefmt="%H:%M:%S",
)

log = logging.getLogger(__name__)

# Suppress the very noisy HTTP request logs from huggingface_hub
logging.getLogger("huggingface_hub.utils._http").setLevel(logging.WARNING)
logging.getLogger("huggingface_hub.file_download").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("httpx").setLevel(logging.WARNING)


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_FILE = BASE_DIR / "ingestion" / "chunks.json"

OUTPUT_FILE = BASE_DIR / "ingestion" / "embedded_chunks.json"

# Sentence-transformers model to use.
# BAAI/bge-base-en-v1.5 → 768-dim, strong code+text retrieval
MODEL_NAME = "BAAI/bge-base-en-v1.5"

# Number of texts encoded in one forward pass.
# Reduce if you hit out-of-memory errors.
BATCH_SIZE = 32


# ============================================================
# Helpers
# ============================================================

def _str(value: Any) -> str:
    """
    Safely convert a potentially-None chunk field to a string.

    Returns an empty string instead of the literal "None" so the
    embedding text stays clean.
    """
    if value is None:
        return ""
    return str(value)


# ============================================================
# Embedding Model
# ============================================================

class CodeEmbeddingModel:
    """
    Thin wrapper around SentenceTransformer that:
    - Handles device selection (GPU when available, CPU otherwise).
    - Normalises embeddings to unit length (required for cosine search).
    - Returns a plain float32 NumPy array regardless of ST version.
    """

    def __init__(
        self,
        model_name: str = MODEL_NAME,
        batch_size: int = BATCH_SIZE,
        device: str | None = None,
    ) -> None:
        """
        Args:
            model_name: HuggingFace model identifier.
            batch_size: Texts per forward pass.
            device:     "cuda", "cpu", or None (auto-detect).
        """
        self.model_name = model_name
        self.batch_size = batch_size

        # Check whether the model is already in the local HF cache.
        # If not, warn the user upfront so they aren't confused by a
        # silent download that takes several minutes.
        cache_home = Path(
            os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")
        )
        model_cache = cache_home / "hub" / (
            "models--" + model_name.replace("/", "--")
        )
        if not model_cache.exists():
            print(
                f"\n[INFO] Model '{model_name}' is not cached locally.\n"
                f"       Downloading ~438 MB from HuggingFace Hub.\n"
                f"       This only happens ONCE — subsequent runs use\n"
                f"       the local cache and start instantly.\n"
                f"       Do NOT press Ctrl+C while downloading.\n"
            )
        else:
            log.info("Model found in local cache: %s", model_cache)

        log.info("Loading embedding model: %s", model_name)

        self.model = SentenceTransformer(
            model_name,
            device=device,          # None → auto (GPU if available)
        )

        log.info(
            "Model loaded on device: %s",
            self.model.device,
        )

    # --------------------------------------------------------
    # Embed documents
    # --------------------------------------------------------

    def embed_documents(self, texts: list[str]) -> np.ndarray:
        """
        Encode *texts* into L2-normalised float32 embeddings.

        Args:
            texts: Non-empty list of strings to embed.

        Returns:
            NumPy array of shape (len(texts), embedding_dim).
        """
        if not texts:
            # Return a properly typed empty array; shape[1] access
            # in callers must guard against this.
            return np.empty((0, 0), dtype=np.float32)

        # sentence-transformers >= 3.x returns a Tensor by default.
        # Calling .numpy() after is the stable cross-version approach.
        result = self.model.encode(
            texts,
            batch_size=self.batch_size,
            show_progress_bar=True,
            normalize_embeddings=True,  # cosine ≡ dot-product after this
            convert_to_numpy=True,      # always get ndarray back
        )

        # Ensure float32 regardless of model precision
        return np.array(result, dtype=np.float32)


# ============================================================
# Build Embedding Text
# ============================================================

def build_embedding_text(chunk: dict[str, Any]) -> str:
    """
    Construct the string that is fed to the embedding model.

    We prepend structured context (repository, file, language, etc.)
    before the raw code so the model can distinguish symbols that share
    the same name across different files or repositories.

    None-valued fields are silently converted to empty strings so
    the template never contains the literal word "None".
    """
    repository    = _str(chunk.get("repository"))
    file_path     = _str(chunk.get("file_path"))
    language      = _str(chunk.get("language"))
    chunk_type    = _str(chunk.get("chunk_type"))
    symbol_name   = _str(chunk.get("symbol_name"))
    class_name    = _str(chunk.get("class_name"))
    parent_symbol = _str(chunk.get("parent_symbol"))
    content       = _str(chunk.get("content"))

    parts: list[str] = [
        f"Repository: {repository}",
        f"File: {file_path}",
        f"Language: {language}",
        f"Code Type: {chunk_type}",
    ]

    # Only include optional fields when they are non-empty so the
    # embedding text stays compact.
    if symbol_name:
        parts.append(f"Symbol: {symbol_name}")
    if class_name:
        parts.append(f"Class: {class_name}")
    if parent_symbol:
        parts.append(f"Parent: {parent_symbol}")

    parts.append("")          # blank line before code block
    parts.append("Code:")
    parts.append("")
    parts.append(content)

    return "\n".join(parts).strip()


# ============================================================
# Load Chunks
# ============================================================

def load_chunks() -> list[dict[str, Any]]:
    """
    Read *chunks.json* produced by the chunker pipeline.

    Raises:
        FileNotFoundError: When the input file is missing.
        ValueError:        When the file does not contain a JSON list.
        json.JSONDecodeError: When the file is malformed JSON.
    """
    if not INPUT_FILE.exists():
        raise FileNotFoundError(
            f"Input file not found:\n{INPUT_FILE}\n\n"
            "Run `ingestion/chunker.py` first to generate chunks."
        )

    log.info("Loading chunks from: %s", INPUT_FILE)

    with INPUT_FILE.open("r", encoding="utf-8") as fh:
        data = json.load(fh)

    if not isinstance(data, list):
        raise ValueError(
            f"Expected a JSON list in {INPUT_FILE}, "
            f"got {type(data).__name__}."
        )

    log.info("Loaded %d chunks.", len(data))
    return data


# ============================================================
# Save Embeddings
# ============================================================

def save_embeddings(
    chunks: list[dict[str, Any]],
    embeddings: np.ndarray,
) -> None:
    """
    Write chunks extended with their embeddings to *OUTPUT_FILE*.

    Args:
        chunks:     Original chunk dicts from chunks.json.
        embeddings: Float32 array, shape (len(chunks), dim).

    Raises:
        ValueError: When lengths do not match (prevents silent data loss).
    """
    if len(chunks) != len(embeddings):
        raise ValueError(
            f"Mismatch: {len(chunks)} chunks but "
            f"{len(embeddings)} embeddings."
        )

    dim = int(embeddings.shape[1]) if embeddings.ndim == 2 else 0

    output: list[dict[str, Any]] = []

    for chunk, embedding in zip(chunks, embeddings):
        output.append(
            {
                **chunk,
                "embedding":           embedding.tolist(),
                "embedding_model":     MODEL_NAME,
                "embedding_dimension": dim,
            }
        )

    OUTPUT_FILE.parent.mkdir(parents=True, exist_ok=True)

    log.info("Saving %d embedded chunks to: %s", len(output), OUTPUT_FILE)

    with OUTPUT_FILE.open("w", encoding="utf-8") as fh:
        json.dump(output, fh, indent=2, ensure_ascii=False)

    log.info("Save complete.")


# ============================================================
# Main
# ============================================================

def main() -> None:

    print("\n" + "=" * 44)
    print("  Code Embedding Pipeline")
    print("=" * 44 + "\n")

    # --------------------------------------------------------
    # Load chunks
    # --------------------------------------------------------

    try:
        chunks = load_chunks()
    except FileNotFoundError as exc:
        log.error(str(exc))
        sys.exit(1)
    except (ValueError, json.JSONDecodeError) as exc:
        log.error("Failed to parse chunks.json: %s", exc)
        sys.exit(1)

    if not chunks:
        log.warning("chunks.json is empty — nothing to embed.")
        return

    print(f"Chunks loaded     : {len(chunks)}")

    # --------------------------------------------------------
    # Build embedding documents
    # --------------------------------------------------------

    log.info("Building embedding texts...")

    texts = [build_embedding_text(chunk) for chunk in chunks]

    # --------------------------------------------------------
    # Load model & generate embeddings
    # --------------------------------------------------------

    embedding_model = CodeEmbeddingModel()

    log.info("Generating embeddings for %d texts...", len(texts))

    embeddings = embedding_model.embed_documents(texts)

    # --------------------------------------------------------
    # Guard: empty result (should not happen, but be defensive)
    # --------------------------------------------------------

    if embeddings.size == 0:
        log.error("Embedding returned an empty array. Aborting.")
        sys.exit(1)

    # --------------------------------------------------------
    # Report
    # --------------------------------------------------------

    print(f"\nEmbedding summary:")
    print(f"  Chunks     : {embeddings.shape[0]}")
    print(f"  Dimension  : {embeddings.shape[1]}")
    print(f"  Shape      : {embeddings.shape}")
    print(f"  dtype      : {embeddings.dtype}")

    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

    try:
        save_embeddings(chunks, embeddings)
    except ValueError as exc:
        log.error(str(exc))
        sys.exit(1)

    print("\n" + "=" * 44)
    print("  Embedding completed successfully")
    print("=" * 44)
    print(f"\nOutput: {OUTPUT_FILE}\n")


if __name__ == "__main__":
    main()
