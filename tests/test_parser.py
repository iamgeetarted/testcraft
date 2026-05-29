"""Tests for testcraft.parser — AST-based source analysis."""

from __future__ import annotations

import textwrap
from pathlib import Path

import pytest

from testcraft.parser import (
    ClassInfo,
    FunctionInfo,
    ModuleInfo,
    find_python_files,
    parse_source_file,
)

_SAMPLE_SOURCE = textwrap.dedent("""
    \"\"\"Sample module.\"\"\"

    def add(x: int, y: int) -> int:
        \"\"\"Return x + y.\"\"\"
        return x + y

    async def fetch(url: str) -> str:
        \"\"\"Fetch a URL asynchronously.\"\"\"
        return url

    def _private() -> None:
        pass

    class Calculator:
        \"\"\"A simple calculator.\"\"\"

        def __init__(self, initial: int = 0) -> None:
            self.value = initial

        def add(self, n: int) -> int:
            \"\"\"Add n to the current value.\"\"\"
            self.value += n
            return self.value

        def reset(self) -> None:
            self.value = 0
""").strip()


@pytest.fixture
def tmp_py_file(tmp_path: Path) -> Path:
    src = tmp_path / "sample.py"
    src.write_text(_SAMPLE_SOURCE)
    return src


def test_parse_returns_module_info(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    assert isinstance(info, ModuleInfo)
    assert info.module_name == "sample"


def test_parse_extracts_module_docstring(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    assert info.docstring == "Sample module."


def test_parse_extracts_top_level_functions(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    names = {f.name for f in info.functions}
    assert "add" in names
    assert "fetch" in names
    assert "_private" in names


def test_parse_detects_async_functions(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    fetch = next(f for f in info.functions if f.name == "fetch")
    assert fetch.is_async is True
    add_fn = next(f for f in info.functions if f.name == "add")
    assert add_fn.is_async is False


def test_parse_extracts_return_annotation(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    add_fn = next(f for f in info.functions if f.name == "add")
    assert add_fn.return_annotation == "int"


def test_parse_extracts_argument_annotations(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    add_fn = next(f for f in info.functions if f.name == "add")
    assert any("int" in a for a in add_fn.args)


def test_parse_extracts_function_docstring(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    add_fn = next(f for f in info.functions if f.name == "add")
    assert "Return x + y" in add_fn.docstring


def test_parse_extracts_class(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    assert len(info.classes) == 1
    cls = info.classes[0]
    assert isinstance(cls, ClassInfo)
    assert cls.name == "Calculator"


def test_parse_extracts_class_docstring(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    cls = info.classes[0]
    assert "simple calculator" in cls.docstring


def test_parse_extracts_class_methods(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    cls = info.classes[0]
    method_names = {m.name for m in cls.methods}
    assert "__init__" in method_names
    assert "add" in method_names
    assert "reset" in method_names


def test_parse_raises_on_syntax_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text("def broken(\n")
    with pytest.raises(ValueError, match="Syntax error"):
        parse_source_file(bad)


def test_parse_source_snippet_non_empty(tmp_py_file: Path) -> None:
    info = parse_source_file(tmp_py_file)
    add_fn = next(f for f in info.functions if f.name == "add")
    assert len(add_fn.source_snippet) > 0


def test_find_python_files_excludes_test_files(tmp_path: Path) -> None:
    (tmp_path / "foo.py").write_text("x = 1")
    (tmp_path / "test_foo.py").write_text("x = 1")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_bar.py").write_text("x = 1")

    found = find_python_files(tmp_path, exclude_tests=True)
    names = {f.name for f in found}
    assert "foo.py" in names
    assert "test_foo.py" not in names
    assert "test_bar.py" not in names


def test_find_python_files_includes_tests_when_opted_in(tmp_path: Path) -> None:
    (tmp_path / "foo.py").write_text("x = 1")
    (tmp_path / "test_foo.py").write_text("x = 1")

    found = find_python_files(tmp_path, exclude_tests=False)
    names = {f.name for f in found}
    assert "test_foo.py" in names


def test_find_python_files_skips_hidden_dirs(tmp_path: Path) -> None:
    hidden = tmp_path / ".venv"
    hidden.mkdir()
    (hidden / "hidden_module.py").write_text("x = 1")
    (tmp_path / "visible.py").write_text("x = 1")

    found = find_python_files(tmp_path)
    names = {f.name for f in found}
    assert "visible.py" in names
    assert "hidden_module.py" not in names
