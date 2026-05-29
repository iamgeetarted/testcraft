"""Write generated test code to the filesystem."""

from __future__ import annotations

from pathlib import Path


def _test_file_path(source_path: Path, output_dir: Path | None, source_root: Path) -> Path:
    """Compute the canonical output path for a source file's generated tests."""
    try:
        rel = source_path.relative_to(source_root)
    except ValueError:
        rel = Path(source_path.name)

    parts = list(rel.parts)
    parts[-1] = f"test_{parts[-1]}"

    if output_dir:
        return output_dir / Path(*parts)
    return source_root / "tests" / Path(*parts)


def test_file_path(source_path: Path, output_dir: Path | None, source_root: Path) -> Path:
    """Return the output path for generated tests (non-mutating)."""
    return _test_file_path(source_path, output_dir, source_root)


def write_tests(
    source_path: Path,
    content: str,
    output_dir: Path | None,
    source_root: Path,
) -> Path:
    """Write *content* to the appropriate test file, creating parent dirs as needed."""
    out = _test_file_path(source_path, output_dir, source_root)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(content, encoding="utf-8")
    return out
