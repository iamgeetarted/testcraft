"""Rich terminal UI components for testcraft."""

from __future__ import annotations

from pathlib import Path

from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()

_STATUS_STYLES: dict[str, tuple[str, str]] = {
    "pending":    ("dim", "…"),
    "generating": ("bold yellow", "generating"),
    "done":       ("green", "✓ done"),
    "error":      ("bold red", "✗ error"),
    "skipped":    ("dim", "─ skipped"),
}


def make_status_table(
    files: list[Path],
    statuses: dict[str, str],
    outputs: dict[str, Path | None],
    source_root: Path,
) -> Table:
    """Live-updating table showing per-file generation status."""
    t = Table(
        title="[bold cyan]testcraft[/bold cyan]",
        box=box.ROUNDED,
        show_header=True,
        header_style="bold cyan",
        border_style="dim",
        expand=True,
    )
    t.add_column("Source File", ratio=3)
    t.add_column("Status", width=14)
    t.add_column("Output", ratio=3, style="dim")

    for f in files:
        key = str(f)
        status = statuses.get(key, "pending")
        style, label = _STATUS_STYLES.get(status, ("dim", status))
        try:
            rel = f.relative_to(source_root)
        except ValueError:
            rel = f
        out = outputs.get(key)
        out_str = str(out) if out else "—"
        t.add_row(str(rel), Text(label, style=style), out_str)

    return t


def make_summary_panel(generated: int, skipped: int, errors: int) -> Panel:
    """Compact summary line after all generation completes."""
    parts: list[str] = [f"[green]✓ Generated: {generated}[/green]"]
    if skipped:
        parts.append(f"[dim]Skipped: {skipped}[/dim]")
    if errors:
        parts.append(f"[bold red]✗ Errors: {errors}[/bold red]")
    return Panel("   ".join(parts), box=box.MINIMAL, border_style="dim")
