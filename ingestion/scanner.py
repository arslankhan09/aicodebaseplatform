from pathlib import Path
import json


# =========================
# Configuration
# =========================

DATASET_DIR = Path(__file__).resolve().parent / "../dataset"
OUTPUT_FILE = Path(__file__).resolve().parent / "metadata.json"
ALLOWED_EXTENSIONS = {
    # Python
    ".py",

    # JavaScript / TypeScript
    ".js",
    ".jsx",
    ".ts",
    ".tsx",

    # Other programming languages
    ".java",
    ".cpp",
    ".c",
    ".go",
    ".rs",

    # Documentation
    ".md",

    # Configuration
    ".json",
    ".yaml",
    ".yml",

    # Jupyter notebooks
    ".ipynb",
}

IGNORED_DIRECTORIES = {
    ".git",
    "node_modules",
    "__pycache__",
    ".venv",
    "venv",
    "env",
    "dist",
    "build",
    "coverage",
}

IGNORED_FILES = {
    ".env",
}


# =========================
# Language Detection
# =========================

LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".java": "java",
    ".cpp": "cpp",
    ".c": "c",
    ".go": "go",
    ".rs": "rust",
    ".md": "markdown",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
}


def get_language(extension: str) -> str:
    return LANGUAGE_MAP.get(extension, "unknown")


# =========================
# File Scanner
# =========================

def scan_repository(repo_path: Path):

    files_metadata = []

    for file_path in repo_path.rglob("*"):

        # Skip directories
        if not file_path.is_file():
            continue

        # Check ignored directories
        if any(
            ignored_dir in file_path.parts
            for ignored_dir in IGNORED_DIRECTORIES
        ):
            continue

        # Check ignored files
        if file_path.name in IGNORED_FILES:
            continue

        extension = file_path.suffix.lower()

        # Only process allowed files
        if extension not in ALLOWED_EXTENSIONS:
            continue

        try:
            file_size = file_path.stat().st_size

            # Read file to count lines
            content = file_path.read_text(
                encoding="utf-8",
                errors="ignore"
            )

            line_count = len(content.splitlines())

            metadata = {
                "repository": repo_path.name,
                "file_path": str(file_path.relative_to(repo_path)),
                "file_name": file_path.name,
                "extension": extension,
                "language": get_language(extension),
                "file_size": file_size,
                "line_count": line_count,
            }

            files_metadata.append(metadata)

        except Exception as e:
            print(f"Could not process: {file_path}")
            print(f"Error: {e}")

    return files_metadata


# =========================
# Main
# =========================

def main():

    all_metadata = []

    print("\nStarting repository scan...\n")

    for repo_path in DATASET_DIR.iterdir():

        if not repo_path.is_dir():
            continue

        print(f"Scanning: {repo_path.name}")

        repo_files = scan_repository(repo_path)

        print(f"  Valid files: {len(repo_files)}")

        all_metadata.extend(repo_files)

    # Save metadata
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(
            all_metadata,
            f,
            indent=4,
            ensure_ascii=False
        )

    print("\n==============================")
    print("Scanning completed")
    print("==============================")
    print(f"Total files: {len(all_metadata)}")
    print(f"Metadata saved to: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
