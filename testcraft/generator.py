"""AI-powered test generation using the Anthropic Claude API with streaming."""

from __future__ import annotations

import os
from collections.abc import Iterator

from .parser import ClassInfo, FunctionInfo, ModuleInfo


def _build_module_prompt(info: ModuleInfo, max_items: int = 12) -> str:
    """Build a detailed test-generation prompt from parsed module metadata."""
    lines = [
        f"Generate comprehensive pytest tests for the Python module `{info.module_name}`.",
        "",
        "Requirements:",
        "- Use pytest — not unittest",
        "- Cover happy path, edge cases, boundary values, and error conditions",
        "- Name tests descriptively: test_<function>_<scenario>",
        "- Use type-annotated fixtures where they reduce repetition",
        "- Mock external I/O (network, filesystem, time) with unittest.mock or pytest-mock",
        "- Aim for at least 3 tests per public function or method",
        "",
    ]

    if info.docstring:
        lines += [f"Module description: {info.docstring[:300]}", ""]

    items_shown = 0

    for func in info.functions:
        if func.name.startswith("_"):
            continue
        if items_shown >= max_items:
            lines.append(f"... and {len(info.functions) - items_shown} more functions (omitted for brevity)")
            break
        sig = (
            f"{'async ' if func.is_async else ''}def {func.name}"
            f"({', '.join(func.args)}) -> {func.return_annotation or 'None'}"
        )
        lines.append(f"### Function: `{sig}`")
        if func.docstring:
            lines.append(f"Docstring: {func.docstring[:300]}")
        if func.source_snippet:
            lines += ["```python", func.source_snippet[:500], "```"]
        lines.append("")
        items_shown += 1

    for cls in info.classes:
        if cls.name.startswith("_"):
            continue
        if items_shown >= max_items:
            break
        lines.append(f"### Class: `{cls.name}({', '.join(cls.bases)})`")
        if cls.docstring:
            lines.append(f"Docstring: {cls.docstring[:300]}")
        pub_methods = [
            m for m in cls.methods
            if not m.name.startswith("_") or m.name in ("__init__", "__str__", "__repr__", "__len__", "__eq__")
        ]
        for method in pub_methods[:8]:
            sig = (
                f"  {'async ' if method.is_async else ''}def {method.name}"
                f"({', '.join(method.args)}) -> {method.return_annotation or 'None'}"
            )
            lines.append(sig)
            if method.docstring:
                lines.append(f"    # {method.docstring[:150]}")
        lines.append("")
        items_shown += 1

    lines += [
        "Output ONLY valid Python code — no prose, no markdown fences, no explanations.",
        "Start with `import pytest` and any other needed imports.",
        "Assume the module is importable as `from {module} import ...`.".replace("{module}", info.module_name),
    ]
    return "\n".join(lines)


def stream_tests(
    info: ModuleInfo,
    model: str = "claude-sonnet-4-6",
) -> Iterator[str]:
    """Stream generated pytest tests for a module. Yields text chunks as they arrive."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "ANTHROPIC_API_KEY is not set. Export it to enable AI test generation."
        )

    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    prompt = _build_module_prompt(info)

    with client.messages.stream(
        model=model,
        max_tokens=2048,
        system=(
            "You are an expert Python test engineer. Write clean, idiomatic pytest code. "
            "Output ONLY valid Python — no markdown fences, no commentary before or after the code."
        ),
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        for text in stream.text_stream:
            yield text
