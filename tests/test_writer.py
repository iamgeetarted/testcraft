"""Tests for testcraft.writer — file path computation and test file writing."""

from __future__ import annotations

from pathlib import Path

import pytest

from testcraft.writer import test_file_path, write_tests


def test_test_file_path_names_with_test_prefix(tmp_path: Path) -> None:
    source = tmp_path / "utils.py"
    out = test_file_path(source, output_dir=None, source_root=tmp_path)
    assert out.name == "test_utils.py"


def test_test_file_path_default_goes_into_tests_dir(tmp_path: Path) -> None:
    source = tmp_path / "utils.py"
    out = test_file_path(source, output_dir=None, source_root=tmp_path)
    assert "tests" in out.parts


def test_test_file_path_custom_output_dir(tmp_path: Path) -> None:
    source = tmp_path / "src" / "utils.py"
    out_dir = tmp_path / "my_tests"
    out = test_file_path(source, output_dir=out_dir, source_root=tmp_path / "src")
    assert out.parent == out_dir
    assert out.name == "test_utils.py"


def test_test_file_path_preserves_subdirectory_structure(tmp_path: Path) -> None:
    source = tmp_path / "src" / "api" / "handlers.py"
    out_dir = tmp_path / "tests"
    out = test_file_path(source, output_dir=out_dir, source_root=tmp_path / "src")
    assert out.name == "test_handlers.py"
    assert "api" in out.parts


def test_write_tests_creates_file_with_content(tmp_path: Path) -> None:
    source = tmp_path / "utils.py"
    source.write_text("def add(x, y): return x + y")
    content = "import pytest\n\ndef test_add():\n    assert True\n"
    out = write_tests(source, content, output_dir=None, source_root=tmp_path)
    assert out.exists()
    assert out.read_text() == content


def test_write_tests_creates_parent_directories(tmp_path: Path) -> None:
    source = tmp_path / "src" / "deep" / "module.py"
    source.parent.mkdir(parents=True)
    source.write_text("x = 1")
    content = "# generated tests\n"
    out = write_tests(source, content, output_dir=None, source_root=tmp_path / "src")
    assert out.exists()


def test_write_tests_overwrites_existing_file(tmp_path: Path) -> None:
    source = tmp_path / "foo.py"
    source.write_text("x = 1")
    out_dir = tmp_path / "tests"
    out_dir.mkdir()
    out_path = out_dir / "test_foo.py"
    out_path.write_text("old content")

    write_tests(source, "new content", output_dir=out_dir, source_root=tmp_path)
    assert out_path.read_text() == "new content"


def test_write_tests_returns_path_to_created_file(tmp_path: Path) -> None:
    source = tmp_path / "bar.py"
    source.write_text("x = 1")
    out = write_tests(source, "test code", output_dir=None, source_root=tmp_path)
    assert isinstance(out, Path)
    assert out.name == "test_bar.py"
