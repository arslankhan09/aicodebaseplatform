from __future__ import annotations

import ast
import json
import sys
from pathlib import Path
from typing import Any


# ============================================================
# Configuration
# ============================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATASET_DIR = BASE_DIR / "dataset"
METADATA_FILE = BASE_DIR / "ingestion" / "metadata.json"
OUTPUT_FILE = BASE_DIR / "ingestion" / "code_metadata.json"


# ============================================================
# Utility Functions
# ============================================================

def safe_unparse(node: ast.AST | None) -> str | None:
    """
    Convert an AST node back to readable Python source.

    ast.unparse() is available in Python 3.9+.
    """
    if node is None:
        return None

    try:
        return ast.unparse(node)
    except Exception:
        return None


def get_docstring(node: ast.AST) -> str | None:
    """Return the docstring of a function/class/module."""
    try:
        return ast.get_docstring(node, clean=True)
    except Exception:
        return None


def get_decorators(node: ast.AST) -> list[str]:
    """Extract decorators from a function/class."""
    decorators = []

    for decorator in getattr(node, "decorator_list", []):
        value = safe_unparse(decorator)

        if value:
            decorators.append(value)

    return decorators


def get_parameters(node: ast.FunctionDef | ast.AsyncFunctionDef) -> list[dict]:
    """
    Extract function parameters including:
    positional
    keyword-only
    *args
    **kwargs
    """

    args = node.args
    parameters: list[dict] = []

    positional_args = args.posonlyargs + args.args

    defaults_start = len(positional_args) - len(args.defaults)

    for index, argument in enumerate(positional_args):

        default = None

        if index >= defaults_start:
            default_node = args.defaults[index - defaults_start]
            default = safe_unparse(default_node)

        parameters.append(
            {
                "name": argument.arg,
                "annotation": safe_unparse(argument.annotation),
                "default": default,
                "kind": (
                    "positional_only"
                    if index < len(args.posonlyargs)
                    else "positional_or_keyword"
                ),
            }
        )

    # *args
    if args.vararg:
        parameters.append(
            {
                "name": args.vararg.arg,
                "annotation": safe_unparse(args.vararg.annotation),
                "default": None,
                "kind": "var_positional",
            }
        )

    # Keyword-only arguments
    for index, argument in enumerate(args.kwonlyargs):

        default = None

        if index < len(args.kw_defaults):
            default_node = args.kw_defaults[index]

            if default_node is not None:
                default = safe_unparse(default_node)

        parameters.append(
            {
                "name": argument.arg,
                "annotation": safe_unparse(argument.annotation),
                "default": default,
                "kind": "keyword_only",
            }
        )

    # **kwargs
    if args.kwarg:
        parameters.append(
            {
                "name": args.kwarg.arg,
                "annotation": safe_unparse(args.kwarg.annotation),
                "default": None,
                "kind": "var_keyword",
            }
        )

    return parameters


# ============================================================
# Import Extraction
# ============================================================

def extract_imports(tree: ast.AST) -> list[dict]:
    imports = []

    for node in ast.walk(tree):

        if isinstance(node, ast.Import):

            for alias in node.names:
                imports.append(
                    {
                        "type": "import",
                        "module": alias.name,
                        "alias": alias.asname,
                        "line": node.lineno,
                    }
                )

        elif isinstance(node, ast.ImportFrom):

            module = node.module or ""

            imports.append(
                {
                    "type": "from_import",
                    "module": module,
                    "names": [
                        {
                            "name": alias.name,
                            "alias": alias.asname,
                        }
                        for alias in node.names
                    ],
                    "level": node.level,
                    "line": node.lineno,
                }
            )

    return imports


# ============================================================
# Function Call Extraction
# ============================================================

class FunctionCallVisitor(ast.NodeVisitor):

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def visit_Call(self, node: ast.Call) -> None:

        function_name = safe_unparse(node.func)

        if function_name:
            self.calls.append(
                {
                    "name": function_name,
                    "line": node.lineno,
                    "end_line": getattr(
                        node,
                        "end_lineno",
                        node.lineno,
                    ),
                }
            )

        self.generic_visit(node)


# ============================================================
# Function / Method Extraction
# ============================================================

class FunctionVisitor(ast.NodeVisitor):

    def __init__(self) -> None:
        self.functions: list[dict] = []
        self.classes: list[dict] = []
        self._processed_methods: set[ast.AST] = set()

    def extract_function(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
        class_name: str | None = None,
    ) -> dict:

        call_visitor = FunctionCallVisitor()

        for child in node.body:
            call_visitor.visit(child)

        function_type = (
            "async_function"
            if isinstance(node, ast.AsyncFunctionDef)
            else "function"
        )

        if class_name:
            function_type = (
                "async_method"
                if isinstance(node, ast.AsyncFunctionDef)
                else "method"
            )

        return {
            "name": node.name,
            "type": function_type,
            "class_name": class_name,

            "start_line": node.lineno,
            "end_line": getattr(
                node,
                "end_lineno",
                node.lineno,
            ),

            "parameters": get_parameters(node),

            "return_annotation": safe_unparse(
                node.returns
            ),

            "decorators": get_decorators(node),

            "docstring": get_docstring(node),

            "calls": call_visitor.calls,
        }

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        # Avoid duplicating class methods as top-level standalone functions
        if node not in self._processed_methods:
            self.functions.append(
                self.extract_function(node)
            )

        # Continue walking so nested functions/classes are also detected
        self.generic_visit(node)

    def visit_AsyncFunctionDef(
        self,
        node: ast.AsyncFunctionDef,
    ) -> None:
        # Avoid duplicating class methods as top-level standalone functions
        if node not in self._processed_methods:
            self.functions.append(
                self.extract_function(node)
            )

        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:

        class_info = {
            "name": node.name,

            "start_line": node.lineno,
            "end_line": getattr(
                node,
                "end_lineno",
                node.lineno,
            ),

            "bases": [
                safe_unparse(base)
                for base in node.bases
                if safe_unparse(base)
            ],

            "decorators": get_decorators(node),

            "docstring": get_docstring(node),

            "methods": [],
        }

        for child in node.body:

            if isinstance(
                child,
                (ast.FunctionDef, ast.AsyncFunctionDef),
            ):
                self._processed_methods.add(child)
                method = self.extract_function(
                    child,
                    class_name=node.name,
                )

                class_info["methods"].append(method)

                self.functions.append(method)

        self.classes.append(class_info)

        self.generic_visit(node)


# ============================================================
# Python File Parser
# ============================================================

def parse_python_file(
    file_path: Path,
    repository: str,
) -> dict[str, Any]:

    try:

        source = file_path.read_text(
            encoding="utf-8",
            errors="ignore",
        )

    except OSError as exc:

        return {
            "status": "error",
            "repository": repository,
            "error_type": "file_read_error",
            "error": str(exc),
        }

    try:

        tree = ast.parse(
            source,
            filename=str(file_path),
        )

    except SyntaxError as exc:

        return {
            "status": "error",
            "repository": repository,
            "error_type": "syntax_error",
            "error": str(exc),
            "line": exc.lineno,
            "offset": exc.offset,
        }

    function_visitor = FunctionVisitor()

    function_visitor.visit(tree)

    imports = extract_imports(tree)

    relative_path = file_path.relative_to(
        DATASET_DIR / repository
    )

    return {
        "status": "success",

        "repository": repository,

        "file": {
            "file_name": file_path.name,
            "file_path": str(relative_path),
            "extension": file_path.suffix.lower(),
            "language": "python",
            "file_size": file_path.stat().st_size,
            "line_count": len(source.splitlines()),
        },

        "imports": imports,

        "classes": function_visitor.classes,

        "functions": function_visitor.functions,
    }


# ============================================================
# Parse Repository
# ============================================================

def parse_repository(repository_path: Path) -> list[dict]:

    results = []

    python_files = repository_path.rglob("*.py")

    for file_path in python_files:

        # Skip common generated/dependency folders
        ignored_directories = {
            ".git",
            ".venv",
            "venv",
            "__pycache__",
            "node_modules",
            "dist",
            "build",
        }

        if any(
            directory in file_path.parts
            for directory in ignored_directories
        ):
            continue

        print(
            f"Parsing: "
            f"{repository_path.name}/"
            f"{file_path.relative_to(repository_path)}"
        )

        result = parse_python_file(
            file_path=file_path,
            repository=repository_path.name,
        )

        results.append(result)

    return results


# ============================================================
# Main
# ============================================================

def main() -> None:

    if not DATASET_DIR.exists():

        print(
            f"Dataset directory not found: "
            f"{DATASET_DIR}"
        )

        sys.exit(1)

    print("\n======================================")
    print("AI Codebase AST Parser")
    print("======================================\n")

    all_results: list[dict] = []

    repositories = [
        path
        for path in DATASET_DIR.iterdir()
        if path.is_dir()
    ]

    if not repositories:

        print("No repositories found.")

        sys.exit(1)

    for repository_path in repositories:

        print(
            f"\nRepository: "
            f"{repository_path.name}"
        )

        results = parse_repository(
            repository_path
        )

        all_results.extend(results)

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_FILE.open(
        "w",
        encoding="utf-8",
    ) as file:

        json.dump(
            all_results,
            file,
            indent=4,
            ensure_ascii=False,
        )

    successful = sum(
        1
        for item in all_results
        if item.get("status") == "success"
    )

    failed = len(all_results) - successful

    print("\n======================================")
    print("AST parsing completed")
    print("======================================")
    print(f"Python files: {len(all_results)}")
    print(f"Successful:    {successful}")
    print(f"Failed:        {failed}")
    print(f"\nOutput: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
