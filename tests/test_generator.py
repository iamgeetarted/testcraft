"""Tests for testcraft.generator — prompt construction logic."""

from __future__ import annotations

from pathlib import Path

import pytest

from testcraft.generator import _build_module_prompt
from testcraft.parser import ClassInfo, FunctionInfo, ModuleInfo


def _make_module(
    name: str = "utils",
    funcs: list[FunctionInfo] | None = None,
    classes: list[ClassInfo] | None = None,
    docstring: str = "",
) -> ModuleInfo:
    return ModuleInfo(
        path=Path(f"{name}.py"),
        module_name=name,
        docstring=docstring,
        functions=funcs or [],
        classes=classes or [],
        imports=[],
    )


def _make_func(
    name: str,
    args: list[str] | None = None,
    return_ann: str = "None",
    docstring: str = "",
    is_async: bool = False,
) -> FunctionInfo:
    return FunctionInfo(
        name=name,
        args=args or [],
        return_annotation=return_ann,
        docstring=docstring,
        decorators=[],
        is_async=is_async,
        line_no=1,
        source_snippet="",
    )


def test_prompt_contains_module_name() -> None:
    info = _make_module("mymodule")
    prompt = _build_module_prompt(info)
    assert "mymodule" in prompt


def test_prompt_contains_public_function_names() -> None:
    funcs = [_make_func("compute_total"), _make_func("validate_input")]
    info = _make_module(funcs=funcs)
    prompt = _build_module_prompt(info)
    assert "compute_total" in prompt
    assert "validate_input" in prompt


def test_prompt_omits_private_functions() -> None:
    funcs = [_make_func("_internal_helper"), _make_func("public_api")]
    info = _make_module(funcs=funcs)
    prompt = _build_module_prompt(info)
    assert "_internal_helper" not in prompt
    assert "public_api" in prompt


def test_prompt_includes_function_docstrings() -> None:
    funcs = [_make_func("foo", docstring="Compute the answer to life.")]
    info = _make_module(funcs=funcs)
    prompt = _build_module_prompt(info)
    assert "Compute the answer to life." in prompt


def test_prompt_includes_module_docstring() -> None:
    info = _make_module(docstring="Utility functions for data processing.")
    prompt = _build_module_prompt(info)
    assert "Utility functions for data processing." in prompt


def test_prompt_indicates_pytest_usage() -> None:
    info = _make_module()
    prompt = _build_module_prompt(info)
    assert "pytest" in prompt.lower()


def test_prompt_instructs_no_markdown_fences() -> None:
    info = _make_module()
    prompt = _build_module_prompt(info)
    lower = prompt.lower()
    assert "markdown" in lower or "fences" in lower


def test_prompt_includes_async_keyword_for_async_function() -> None:
    funcs = [_make_func("fetch_data", is_async=True)]
    info = _make_module(funcs=funcs)
    prompt = _build_module_prompt(info)
    assert "async" in prompt


def test_prompt_includes_return_annotation() -> None:
    funcs = [_make_func("get_count", return_ann="int")]
    info = _make_module(funcs=funcs)
    prompt = _build_module_prompt(info)
    assert "int" in prompt


def test_prompt_is_non_empty_for_empty_module() -> None:
    info = _make_module()
    prompt = _build_module_prompt(info)
    assert len(prompt) > 50


def test_prompt_respects_max_items_limit() -> None:
    funcs = [_make_func(f"func_{i}") for i in range(20)]
    info = _make_module(funcs=funcs)
    prompt = _build_module_prompt(info, max_items=5)
    # Only up to 5 functions should be fully described
    shown = sum(1 for f in funcs if f.name in prompt)
    assert shown <= 6  # small tolerance for the "omitted" note
