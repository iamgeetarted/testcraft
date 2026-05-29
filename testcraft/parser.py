"""AST-based Python source analyzer: extract functions and classes for test generation."""

from __future__ import annotations

import ast
import textwrap
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class FunctionInfo:
    """Metadata extracted from a Python function definition."""

    name: str
    args: list[str]
    return_annotation: str
    docstring: str
    decorators: list[str]
    is_async: bool
    line_no: int
    source_snippet: str


@dataclass
class ClassInfo:
    """Metadata extracted from a Python class definition."""

    name: str
    bases: list[str]
    docstring: str
    methods: list[FunctionInfo]
    line_no: int


@dataclass
class ModuleInfo:
    """All extracted information from a Python source file."""

    path: Path
    module_name: str
    docstring: str
    functions: list[FunctionInfo] = field(default_factory=list)
    classes: list[ClassInfo] = field(default_factory=list)
    imports: list[str] = field(default_factory=list)


def _annotation_str(node: ast.expr | None) -> str:
    if node is None:
        return ""
    try:
        return ast.unparse(node)
    except Exception:
        return "?"


def _extract_function(
    node: ast.FunctionDef | ast.AsyncFunctionDef,
    source_lines: list[str],
) -> FunctionInfo:
    args: list[str] = []
    for arg in node.args.args:
        ann = _annotation_str(arg.annotation)
        args.append(f"{arg.arg}: {ann}" if ann else arg.arg)
    if node.args.vararg:
        ann = _annotation_str(node.args.vararg.annotation)
        args.append(f"*{node.args.vararg.arg}" + (f": {ann}" if ann else ""))
    for arg in node.args.kwonlyargs:
        ann = _annotation_str(arg.annotation)
        args.append(f"{arg.arg}: {ann}" if ann else arg.arg)
    if node.args.kwarg:
        ann = _annotation_str(node.args.kwarg.annotation)
        args.append(f"**{node.args.kwarg.arg}" + (f": {ann}" if ann else ""))

    docstring = ast.get_docstring(node) or ""
    decorators = [ast.unparse(d) for d in node.decorator_list]
    return_ann = _annotation_str(node.returns)

    start = node.lineno - 1
    end = min(start + 20, len(source_lines))
    snippet = textwrap.dedent("".join(source_lines[start:end])).strip()

    return FunctionInfo(
        name=node.name,
        args=args,
        return_annotation=return_ann,
        docstring=docstring,
        decorators=decorators,
        is_async=isinstance(node, ast.AsyncFunctionDef),
        line_no=node.lineno,
        source_snippet=snippet,
    )


def _extract_class(node: ast.ClassDef, source_lines: list[str]) -> ClassInfo:
    bases = [ast.unparse(b) for b in node.bases]
    docstring = ast.get_docstring(node) or ""
    methods: list[FunctionInfo] = []
    for item in node.body:
        if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
            methods.append(_extract_function(item, source_lines))
    return ClassInfo(
        name=node.name,
        bases=bases,
        docstring=docstring,
        methods=methods,
        line_no=node.lineno,
    )


def parse_source_file(path: Path) -> ModuleInfo:
    """Parse a Python source file and return structured metadata for test generation."""
    source = path.read_text(encoding="utf-8", errors="replace")
    source_lines = source.splitlines(keepends=True)

    try:
        tree = ast.parse(source, filename=str(path))
    except SyntaxError as e:
        raise ValueError(f"Syntax error in {path}: {e}") from e

    module_name = path.stem
    docstring = ast.get_docstring(tree) or ""

    imports: list[str] = []
    functions: list[FunctionInfo] = []
    classes: list[ClassInfo] = []

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            try:
                imports.append(ast.unparse(node))
            except Exception:
                pass

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            functions.append(_extract_function(node, source_lines))
        elif isinstance(node, ast.ClassDef):
            classes.append(_extract_class(node, source_lines))

    return ModuleInfo(
        path=path,
        module_name=module_name,
        docstring=docstring,
        functions=functions,
        classes=classes,
        imports=imports,
    )


def find_python_files(path: Path, exclude_tests: bool = True) -> list[Path]:
    """Recursively find Python source files, optionally skipping test files."""
    files: list[Path] = []
    for p in sorted(path.rglob("*.py")):
        if exclude_tests and (p.name.startswith("test_") or "tests" in p.parts):
            continue
        if any(part.startswith(".") for part in p.parts):
            continue
        if "__pycache__" in p.parts:
            continue
        files.append(p)
    return files
