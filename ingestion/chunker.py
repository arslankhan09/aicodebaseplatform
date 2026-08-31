from __future__ import annotations

import ast
import hashlib
import json
import re

from dataclasses import dataclass
from pathlib import Path
from typing import Any


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATASET_DIR = BASE_DIR / "dataset"

CODE_METADATA_FILE = (
    BASE_DIR / "ingestion" / "code_metadata.json"
)

OUTPUT_FILE = (
    BASE_DIR / "ingestion" / "chunks.json"
)

# Target size for normal chunks.
# This is character based, not token based.
MAX_CHUNK_CHARS = 6000

# Large chunks are allowed to have some overhead
HARD_MAX_CHUNK_CHARS = 8000

MIN_CHUNK_CHARS = 80


# ============================================================
# Data Model
# ============================================================

@dataclass
class CodeChunk:

    chunk_id: str

    repository: str

    file_path: str

    language: str

    chunk_type: str

    symbol_name: str | None

    class_name: str | None

    parent_symbol: str | None

    start_line: int

    end_line: int

    content: str

    metadata: dict[str, Any]


# ============================================================
# General Utilities
# ============================================================

def normalize_text(text: str) -> str:
    """
    Normalize source code without destroying formatting.
    """

    text = text.replace("\r\n", "\n")
    text = text.replace("\r", "\n")

    return text.rstrip()


def generate_chunk_id(
    repository: str,
    file_path: str,
    chunk_type: str,
    symbol_name: str | None,
    start_line: int,
    end_line: int,
) -> str:
    """
    Generate deterministic chunk ID.

    Same repository + file + symbol + line range
    produces the same ID.
    """

    raw = (
        f"{repository}:"
        f"{file_path}:"
        f"{chunk_type}:"
        f"{symbol_name or ''}:"
        f"{start_line}:"
        f"{end_line}"
    )

    digest = hashlib.sha256(
        raw.encode("utf-8")
    ).hexdigest()[:16]

    return f"chunk_{digest}"


def get_lines(source: str) -> list[str]:
    """
    Convert source into a 1-indexed logical representation.

    lines[0] corresponds to source line 1.
    """

    return source.splitlines()


def extract_line_range(
    lines: list[str],
    start_line: int,
    end_line: int,
) -> str:

    start_index = max(start_line - 1, 0)
    end_index = min(end_line, len(lines))

    return "\n".join(
        lines[start_index:end_index]
    ).rstrip()


def count_chars(text: str) -> int:
    return len(text)


# ============================================================
# Python AST Utilities
# ============================================================

def safe_unparse(
    node: ast.AST | None,
) -> str | None:

    if node is None:
        return None

    try:
        return ast.unparse(node)

    except Exception:
        return None


def get_node_name(
    node: ast.AST,
) -> str | None:

    if isinstance(
        node,
        (
            ast.FunctionDef,
            ast.AsyncFunctionDef,
            ast.ClassDef,
        ),
    ):
        return node.name

    return None


def get_node_type(
    node: ast.AST,
) -> str:

    if isinstance(
        node,
        ast.AsyncFunctionDef,
    ):
        return "async_function"

    if isinstance(
        node,
        ast.FunctionDef,
    ):
        return "function"

    if isinstance(
        node,
        ast.ClassDef,
    ):
        return "class"

    return "unknown"


def get_decorators(
    node: ast.AST,
) -> list[str]:

    decorators = []

    for decorator in getattr(
        node,
        "decorator_list",
        [],
    ):

        value = safe_unparse(
            decorator
        )

        if value:
            decorators.append(value)

    return decorators


def get_function_parameters(
    node: ast.FunctionDef
    | ast.AsyncFunctionDef,
) -> list[str]:

    parameters = []

    args = node.args

    for argument in (
        args.posonlyargs
        + args.args
        + args.kwonlyargs
    ):

        parameters.append(
            argument.arg
        )

    if args.vararg:
        parameters.append(
            f"*{args.vararg.arg}"
        )

    if args.kwarg:
        parameters.append(
            f"**{args.kwarg.arg}"
        )

    return parameters


# ============================================================
# AST Node Extraction
# ============================================================

def get_python_nodes(
    source: str,
) -> tuple[ast.Module | None, list[ast.AST]]:

    try:

        tree = ast.parse(
            source
        )

    except SyntaxError:

        return None, []

    nodes: list[ast.AST] = []

    for node in ast.walk(tree):

        if isinstance(
            node,
            (
                ast.FunctionDef,
                ast.AsyncFunctionDef,
                ast.ClassDef,
            ),
        ):

            nodes.append(node)

    return tree, nodes


# ============================================================
# Python Chunker
# ============================================================

class PythonSemanticChunker:
    """
    AST-aware semantic chunker for Python.

    Strategy:

    1. Functions
    2. Methods
    3. Classes
    4. Module-level code
    5. Large functions/classes split by AST statements
    """

    def __init__(
        self,
        max_chars: int = MAX_CHUNK_CHARS,
    ):

        self.max_chars = max_chars

    # --------------------------------------------------------
    # Main entry
    # --------------------------------------------------------

    def chunk_file(
        self,
        source: str,
        repository: str,
        file_path: str,
        base_metadata: dict[str, Any],
    ) -> list[CodeChunk]:

        source = normalize_text(source)

        lines = get_lines(source)

        tree, nodes = get_python_nodes(
            source
        )

        if tree is None:

            return []

        chunks: list[CodeChunk] = []

        # ----------------------------------------------------
        # Classes
        # ----------------------------------------------------

        class_nodes = [
            node
            for node in nodes
            if isinstance(
                node,
                ast.ClassDef,
            )
        ]

        for class_node in class_nodes:

            class_chunks = (
                self._chunk_class(
                    class_node,
                    source,
                    lines,
                    repository,
                    file_path,
                    base_metadata,
                )
            )

            chunks.extend(
                class_chunks
            )

        # ----------------------------------------------------
        # Top-level functions
        # ----------------------------------------------------

        top_level_functions = [
            node
            for node in tree.body
            if isinstance(
                node,
                (
                    ast.FunctionDef,
                    ast.AsyncFunctionDef,
                ),
            )
        ]

        for function_node in (
            top_level_functions
        ):

            function_chunks = (
                self._chunk_function(
                    function_node,
                    source,
                    lines,
                    repository,
                    file_path,
                    base_metadata,
                    class_name=None,
                )
            )

            chunks.extend(
                function_chunks
            )

        # ----------------------------------------------------
        # Module-level code
        # ----------------------------------------------------

        module_chunks = (
            self._chunk_module_level_code(
                tree,
                source,
                lines,
                repository,
                file_path,
                base_metadata,
            )
        )

        chunks.extend(
            module_chunks
        )

        return self._deduplicate_chunks(
            chunks
        )

    # --------------------------------------------------------
    # Class
    # --------------------------------------------------------

    def _chunk_class(
        self,
        node: ast.ClassDef,
        source: str,
        lines: list[str],
        repository: str,
        file_path: str,
        base_metadata: dict[str, Any],
    ) -> list[CodeChunk]:

        chunks: list[CodeChunk] = []

        start_line = node.lineno

        end_line = getattr(
            node,
            "end_lineno",
            node.lineno,
        )

        content = extract_line_range(
            lines,
            start_line,
            end_line,
        )

        # ----------------------------------------------
        # Normal-sized class
        # ----------------------------------------------

        if (
            count_chars(content)
            <= self.max_chars
        ):

            chunks.append(
                self._create_chunk(
                    repository=repository,
                    file_path=file_path,
                    language="python",
                    chunk_type="class",
                    symbol_name=node.name,
                    class_name=node.name,
                    parent_symbol=None,
                    start_line=start_line,
                    end_line=end_line,
                    content=content,
                    metadata={
                        **base_metadata,
                        "decorators": get_decorators(node),
                        "bases": [
                            safe_unparse(base)
                            for base in node.bases
                        ],
                    },
                )
            )

            return chunks

        # ----------------------------------------------
        # Large class
        # ----------------------------------------------

        # Create class header chunk
        first_body_line = (
            node.body[0].lineno
            if node.body
            else end_line
        )

        header_end = max(
            start_line,
            first_body_line - 1,
        )

        if header_end >= start_line:

            header_content = (
                extract_line_range(
                    lines,
                    start_line,
                    header_end,
                )
            )

            if header_content.strip():

                chunks.append(
                    self._create_chunk(
                        repository=repository,
                        file_path=file_path,
                        language="python",
                        chunk_type="class_header",
                        symbol_name=node.name,
                        class_name=node.name,
                        parent_symbol=None,
                        start_line=start_line,
                        end_line=header_end,
                        content=header_content,
                        metadata={
                            **base_metadata,
                            "decorators": get_decorators(node),
                            "bases": [
                                safe_unparse(base)
                                for base in node.bases
                            ],
                        },
                    )
                )

        # ----------------------------------------------
        # Methods / class members
        # ----------------------------------------------

        for child in node.body:

            if isinstance(
                child,
                (
                    ast.FunctionDef,
                    ast.AsyncFunctionDef,
                ),
            ):

                method_chunks = (
                    self._chunk_function(
                        child,
                        source,
                        lines,
                        repository,
                        file_path,
                        base_metadata,
                        class_name=node.name,
                    )
                )

                chunks.extend(
                    method_chunks
                )

            elif isinstance(
                child,
                (
                    ast.Assign,
                    ast.AnnAssign,
                ),
            ):

                statement_chunk = (
                    self._create_statement_chunk(
                        child,
                        lines,
                        repository,
                        file_path,
                        base_metadata,
                        class_name=node.name,
                        parent_symbol=node.name,
                    )
                )

                if statement_chunk:
                    chunks.append(
                        statement_chunk
                    )

        return chunks

    # --------------------------------------------------------
    # Function / Method
    # --------------------------------------------------------

    def _chunk_function(
        self,
        node: ast.FunctionDef
        | ast.AsyncFunctionDef,
        source: str,
        lines: list[str],
        repository: str,
        file_path: str,
        base_metadata: dict[str, Any],
        class_name: str | None,
    ) -> list[CodeChunk]:

        start_line = node.lineno

        end_line = getattr(
            node,
            "end_lineno",
            node.lineno,
        )

        content = extract_line_range(
            lines,
            start_line,
            end_line,
        )

        chunk_type = (
            "method"
            if class_name
            else "function"
        )

        # ----------------------------------------------------
        # Normal function
        # ----------------------------------------------------

        if (
            count_chars(content)
            <= self.max_chars
        ):

            return [
                self._create_chunk(
                    repository=repository,
                    file_path=file_path,
                    language="python",
                    chunk_type=chunk_type,
                    symbol_name=node.name,
                    class_name=class_name,
                    parent_symbol=class_name,
                    start_line=start_line,
                    end_line=end_line,
                    content=content,
                    metadata={
                        **base_metadata,
                        "parameters":
                            get_function_parameters(
                                node
                            ),
                        "return_annotation":
                            safe_unparse(
                                node.returns
                            ),
                        "decorators":
                            get_decorators(node),
                    },
                )
            ]

        # ----------------------------------------------------
        # Large function
        # ----------------------------------------------------

        return self._split_large_function(
            node,
            lines,
            repository,
            file_path,
            base_metadata,
            class_name,
        )

    # --------------------------------------------------------
    # Large Function Split
    # --------------------------------------------------------

    def _split_large_function(
        self,
        node: ast.FunctionDef
        | ast.AsyncFunctionDef,
        lines: list[str],
        repository: str,
        file_path: str,
        base_metadata: dict[str, Any],
        class_name: str | None,
    ) -> list[CodeChunk]:

        chunks: list[CodeChunk] = []

        statements = list(
            node.body
        )

        current_start: int | None = None
        current_end: int | None = None

        part_index = 0

        for statement in statements:

            statement_start = (
                statement.lineno
            )

            statement_end = getattr(
                statement,
                "end_lineno",
                statement_start,
            )

            if current_start is None:

                current_start = (
                    statement_start
                )

                current_end = (
                    statement_end
                )

                continue

            candidate_start = (
                current_start
            )

            candidate_end = (
                statement_end
            )

            candidate_text = (
                extract_line_range(
                    lines,
                    candidate_start,
                    candidate_end,
                )
            )

            # ----------------------------------------------
            # Keep adding statements while under limit
            # ----------------------------------------------

            if (
                count_chars(candidate_text)
                <= self.max_chars
            ):

                current_end = (
                    statement_end
                )

            else:

                # Flush previous chunk
                previous_content = (
                    extract_line_range(
                        lines,
                        current_start,
                        current_end,
                    )
                )

                if previous_content.strip():

                    chunks.append(
                        self._create_chunk(
                            repository=repository,
                            file_path=file_path,
                            language="python",
                            chunk_type=(
                                "method_part"
                                if class_name
                                else "function_part"
                            ),
                            symbol_name=node.name,
                            class_name=class_name,
                            parent_symbol=class_name,
                            start_line=current_start,
                            end_line=current_end,
                            content=previous_content,
                            metadata={
                                **base_metadata,
                                "part_index":
                                    part_index,
                                "parameters":
                                    get_function_parameters(
                                        node
                                    ),
                                "return_annotation":
                                    safe_unparse(
                                        node.returns
                                    ),
                            },
                        )
                    )

                    part_index += 1

                # Start new chunk
                current_start = (
                    statement_start
                )

                current_end = (
                    statement_end
                )

        # ----------------------------------------------
        # Flush final part
        # ----------------------------------------------

        if (
            current_start is not None
            and current_end is not None
        ):

            final_content = (
                extract_line_range(
                    lines,
                    current_start,
                    current_end,
                )
            )

            if final_content.strip():

                chunks.append(
                    self._create_chunk(
                        repository=repository,
                        file_path=file_path,
                        language="python",
                        chunk_type=(
                            "method_part"
                            if class_name
                            else "function_part"
                        ),
                        symbol_name=node.name,
                        class_name=class_name,
                        parent_symbol=class_name,
                        start_line=current_start,
                        end_line=current_end,
                        content=final_content,
                        metadata={
                            **base_metadata,
                            "part_index":
                                part_index,
                            "parameters":
                                get_function_parameters(
                                    node
                                ),
                            "return_annotation":
                                safe_unparse(
                                    node.returns
                                ),
                        },
                    )
                )

        return chunks

    # --------------------------------------------------------
    # Module-Level Code
    # --------------------------------------------------------

    def _chunk_module_level_code(
        self,
        tree: ast.Module,
        source: str,
        lines: list[str],
        repository: str,
        file_path: str,
        base_metadata: dict[str, Any],
    ) -> list[CodeChunk]:

        chunks: list[CodeChunk] = []

        current_statements: list[ast.AST] = []

        def flush():

            if not current_statements:
                return

            start_line = (
                current_statements[0].lineno
            )

            end_line = getattr(
                current_statements[-1],
                "end_lineno",
                current_statements[-1].lineno,
            )

            content = extract_line_range(
                lines,
                start_line,
                end_line,
            )

            if content.strip():

                chunks.append(
                    self._create_chunk(
                        repository=repository,
                        file_path=file_path,
                        language="python",
                        chunk_type="module",
                        symbol_name=None,
                        class_name=None,
                        parent_symbol=None,
                        start_line=start_line,
                        end_line=end_line,
                        content=content,
                        metadata={
                            **base_metadata
                        },
                    )
                )

            current_statements.clear()

        for node in tree.body:

            # Definitions are handled separately
            if isinstance(
                node,
                (
                    ast.FunctionDef,
                    ast.AsyncFunctionDef,
                    ast.ClassDef,
                ),
            ):

                flush()
                continue

            # Imports can be useful as context
            # but grouping them with unrelated
            # execution code is undesirable.
            if isinstance(
                node,
                (
                    ast.Import,
                    ast.ImportFrom,
                ),
            ):

                current_statements.append(
                    node
                )

                continue

            current_statements.append(
                node
            )

        flush()

        return chunks

    # --------------------------------------------------------
    # Single Statement Chunk
    # --------------------------------------------------------

    def _create_statement_chunk(
        self,
        node: ast.AST,
        lines: list[str],
        repository: str,
        file_path: str,
        base_metadata: dict[str, Any],
        class_name: str | None,
        parent_symbol: str | None,
    ) -> CodeChunk | None:

        start_line = getattr(
            node,
            "lineno",
            None,
        )

        end_line = getattr(
            node,
            "end_lineno",
            start_line,
        )

        if start_line is None:
            return None

        content = extract_line_range(
            lines,
            start_line,
            end_line,
        )

        if not content.strip():
            return None

        return self._create_chunk(
            repository=repository,
            file_path=file_path,
            language="python",
            chunk_type="statement",
            symbol_name=None,
            class_name=class_name,
            parent_symbol=parent_symbol,
            start_line=start_line,
            end_line=end_line,
            content=content,
            metadata=base_metadata,
        )

    # --------------------------------------------------------
    # Create Chunk
    # --------------------------------------------------------

    def _create_chunk(
        self,
        repository: str,
        file_path: str,
        language: str,
        chunk_type: str,
        symbol_name: str | None,
        class_name: str | None,
        parent_symbol: str | None,
        start_line: int,
        end_line: int,
        content: str,
        metadata: dict[str, Any],
    ) -> CodeChunk:

        content = normalize_text(
            content
        )

        chunk_id = generate_chunk_id(
            repository=repository,
            file_path=file_path,
            chunk_type=chunk_type,
            symbol_name=symbol_name,
            start_line=start_line,
            end_line=end_line,
        )

        return CodeChunk(
            chunk_id=chunk_id,
            repository=repository,
            file_path=file_path,
            language=language,
            chunk_type=chunk_type,
            symbol_name=symbol_name,
            class_name=class_name,
            parent_symbol=parent_symbol,
            start_line=start_line,
            end_line=end_line,
            content=content,
            metadata={
                **metadata,
                "character_count":
                    len(content),
            },
        )

    # --------------------------------------------------------
    # Deduplication
    # --------------------------------------------------------

    def _deduplicate_chunks(
        self,
        chunks: list[CodeChunk],
    ) -> list[CodeChunk]:

        unique: dict[str, CodeChunk] = {}

        for chunk in chunks:

            if (
                len(chunk.content.strip())
                < MIN_CHUNK_CHARS
            ):
                continue

            unique[
                chunk.chunk_id
            ] = chunk

        return list(
            unique.values()
        )


# ============================================================
# README Chunker
# ============================================================

class MarkdownSemanticChunker:
    """
    Split Markdown by headings.

    Example:

    # Installation
    ...
    
    # Features
    ...
    
    # Architecture
    ...
    """

    HEADING_PATTERN = re.compile(
        r"^(#{1,6})\s+(.+?)\s*$"
    )

    def chunk_file(
        self,
        source: str,
        repository: str,
        file_path: str,
        base_metadata: dict[str, Any],
    ) -> list[CodeChunk]:

        lines = source.splitlines()

        sections: list[
            tuple[int, str, list[str]]
        ] = []

        current_start: int | None = None
        current_title: str | None = None
        current_lines: list[str] = []

        for index, line in enumerate(
            lines,
            start=1,
        ):

            match = self.HEADING_PATTERN.match(
                line
            )

            if match:

                if current_start is not None:

                    sections.append(
                        (
                            current_start,
                            current_title or "",
                            current_lines,
                        )
                    )

                current_start = index
                current_title = match.group(2)
                current_lines = [line]

            elif current_start is not None:

                current_lines.append(line)

        if current_start is not None:

            sections.append(
                (
                    current_start,
                    current_title or "",
                    current_lines,
                )
            )

        # No headings
        if not sections:

            if source.strip():

                return [
                    self._create_markdown_chunk(
                        repository,
                        file_path,
                        1,
                        len(lines),
                        source,
                        None,
                        base_metadata,
                    )
                ]

            return []

        chunks: list[CodeChunk] = []

        for index, (
            start_line,
            title,
            section_lines,
        ) in enumerate(sections):

            end_line = (
                start_line
                + len(section_lines)
                - 1
            )

            content = "\n".join(
                section_lines
            ).strip()

            if not content:
                continue

            chunks.append(
                self._create_markdown_chunk(
                    repository,
                    file_path,
                    start_line,
                    end_line,
                    content,
                    title,
                    {
                        **base_metadata,
                        "section_index": index,
                    },
                )
            )

        return chunks

    def _create_markdown_chunk(
        self,
        repository: str,
        file_path: str,
        start_line: int,
        end_line: int,
        content: str,
        title: str | None,
        metadata: dict[str, Any],
    ) -> CodeChunk:

        chunk_id = generate_chunk_id(
            repository,
            file_path,
            "markdown",
            title,
            start_line,
            end_line,
        )

        return CodeChunk(
            chunk_id=chunk_id,
            repository=repository,
            file_path=file_path,
            language="markdown",
            chunk_type="documentation",
            symbol_name=title,
            class_name=None,
            parent_symbol=None,
            start_line=start_line,
            end_line=end_line,
            content=content,
            metadata={
                **metadata,
                "character_count":
                    len(content),
            },
        )


# ============================================================
# Notebook Chunker
# ============================================================

class NotebookSemanticChunker:
    """
    Convert Jupyter notebook cells into semantic chunks.

    Code cells -> code
    Markdown cells -> documentation
    """

    def chunk_file(
        self,
        source: str,
        repository: str,
        file_path: str,
        base_metadata: dict[str, Any],
    ) -> list[CodeChunk]:

        try:

            notebook = json.loads(
                source
            )

        except json.JSONDecodeError:

            return []

        cells = notebook.get(
            "cells",
            [],
        )

        chunks: list[CodeChunk] = []

        for index, cell in enumerate(
            cells
        ):

            cell_type = cell.get(
                "cell_type"
            )

            source_lines = cell.get(
                "source",
                [],
            )

            if isinstance(
                source_lines,
                list,
            ):

                content = "".join(
                    source_lines
                )

            else:

                content = str(
                    source_lines
                )

            content = normalize_text(
                content
            )

            if not content.strip():
                continue

            if cell_type == "code":

                chunk_type = (
                    "notebook_code"
                )

                language = "python"

            elif cell_type == "markdown":

                chunk_type = (
                    "notebook_markdown"
                )

                language = "markdown"

            else:

                chunk_type = (
                    "notebook_other"
                )

                language = "unknown"

            chunk_id = generate_chunk_id(
                repository,
                file_path,
                chunk_type,
                f"cell_{index}",
                index + 1,
                index + 1,
            )

            chunks.append(
                CodeChunk(
                    chunk_id=chunk_id,
                    repository=repository,
                    file_path=file_path,
                    language=language,
                    chunk_type=chunk_type,
                    symbol_name=f"cell_{index}",
                    class_name=None,
                    parent_symbol=None,
                    start_line=index + 1,
                    end_line=index + 1,
                    content=content,
                    metadata={
                        **base_metadata,
                        "cell_index": index,
                        "cell_type": cell_type,
                        "character_count":
                            len(content),
                    },
                )
            )

        return chunks


# ============================================================
# Convert Dataclass
# ============================================================

def chunk_to_dict(
    chunk: CodeChunk,
) -> dict[str, Any]:

    return {
        "chunk_id": chunk.chunk_id,

        "repository": chunk.repository,

        "file_path": chunk.file_path,

        "language": chunk.language,

        "chunk_type": chunk.chunk_type,

        "symbol_name": chunk.symbol_name,

        "class_name": chunk.class_name,

        "parent_symbol": chunk.parent_symbol,

        "start_line": chunk.start_line,

        "end_line": chunk.end_line,

        "content": chunk.content,

        "metadata": chunk.metadata,
    }


# ============================================================
# Read Source File
# ============================================================

def read_source_file(
    repository: str,
    file_path: str,
) -> str | None:

    full_path = (
        DATASET_DIR
        / repository
        / file_path
    )

    if not full_path.exists():
        return None

    try:

        return full_path.read_text(
            encoding="utf-8",
            errors="ignore",
        )

    except OSError:

        return None


# ============================================================
# Main Processing
# ============================================================

def process_file(
    item: dict[str, Any],
) -> list[CodeChunk]:

    if item.get("status") != "success":

        return []

    repository = item[
        "repository"
    ]

    file_info = item[
        "file"
    ]

    file_path = file_info[
        "file_path"
    ]

    extension = file_info[
        "extension"
    ].lower()

    source = read_source_file(
        repository,
        file_path,
    )

    if source is None:

        print(
            f"[SKIP] Cannot read: "
            f"{repository}/{file_path}"
        )

        return []

    base_metadata = {
        "file_size":
            file_info.get(
                "file_size"
            ),
        "original_line_count":
            file_info.get(
                "line_count"
            ),
    }

    # --------------------------------------------------------
    # Python
    # --------------------------------------------------------

    if extension == ".py":

        chunker = (
            PythonSemanticChunker()
        )

        return chunker.chunk_file(
            source=source,
            repository=repository,
            file_path=file_path,
            base_metadata=base_metadata,
        )

    # --------------------------------------------------------
    # Markdown
    # --------------------------------------------------------

    if extension == ".md":

        chunker = (
            MarkdownSemanticChunker()
        )

        return chunker.chunk_file(
            source=source,
            repository=repository,
            file_path=file_path,
            base_metadata=base_metadata,
        )

    # --------------------------------------------------------
    # Jupyter Notebook
    # --------------------------------------------------------

    if extension == ".ipynb":

        chunker = (
            NotebookSemanticChunker()
        )

        return chunker.chunk_file(
            source=source,
            repository=repository,
            file_path=file_path,
            base_metadata=base_metadata,
        )

    # --------------------------------------------------------
    # Unsupported language for now
    # --------------------------------------------------------

    return []


# ============================================================
# Entry Point
# ============================================================

def main() -> None:

    print(
        "\n========================================"
    )
    print(
        "Semantic Code Chunker"
    )
    print(
        "========================================\n"
    )

    if not CODE_METADATA_FILE.exists():

        raise FileNotFoundError(
            f"Missing: "
            f"{CODE_METADATA_FILE}"
        )

    with CODE_METADATA_FILE.open(
        "r",
        encoding="utf-8",
    ) as file:

        metadata = json.load(
            file
        )

    all_chunks: list[CodeChunk] = []

    total_files = len(
        metadata
    )

    processed_files = 0

    for item in metadata:

        repository = item.get(
            "repository",
            "unknown",
        )

        file_info = item.get(
            "file",
            {},
        )

        file_path = file_info.get(
            "file_path",
            "unknown",
        )

        print(
            f"[PROCESS] "
            f"{repository}/"
            f"{file_path}"
        )

        chunks = process_file(
            item
        )

        all_chunks.extend(
            chunks
        )

        processed_files += 1

        print(
            f"          "
            f"chunks: {len(chunks)}"
        )

    # --------------------------------------------------------
    # Save
    # --------------------------------------------------------

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output = [
        chunk_to_dict(chunk)
        for chunk in all_chunks
    ]

    with OUTPUT_FILE.open(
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
    # Statistics
    # --------------------------------------------------------

    chunk_types: dict[str, int] = {}

    for chunk in all_chunks:

        chunk_types[
            chunk.chunk_type
        ] = (
            chunk_types.get(
                chunk.chunk_type,
                0,
            )
            + 1
        )

    print(
        "\n========================================"
    )
    print(
        "Chunking completed"
    )
    print(
        "========================================"
    )

    print(
        f"Files processed: "
        f"{processed_files}/{total_files}"
    )

    print(
        f"Total chunks: "
        f"{len(all_chunks)}"
    )

    print(
        "\nChunk types:"
    )

    for chunk_type, count in sorted(
        chunk_types.items()
    ):

        print(
            f"  {chunk_type}: {count}"
        )

    print(
        f"\nOutput:"
        f" {OUTPUT_FILE}"
    )


if __name__ == "__main__":
    main()
