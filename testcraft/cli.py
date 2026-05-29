"""Command-line interface for testcraft."""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

from rich.console import Console
from rich.live import Live

console = Console(stderr=True)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="testcraft",
        description="AI-powered pytest test generator — reads Python source, streams Claude test code.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
examples:
  testcraft src/utils.py               # generate tests for a single file
  testcraft src/                        # generate for all files in a directory
  testcraft src/ -o tests/              # write to a custom output directory
  testcraft src/utils.py --stdout       # stream generated code to stdout
  testcraft src/ --no-write             # preview without touching the filesystem
  testcraft src/ --concurrency 5        # allow 5 parallel AI requests
  testcraft src/ --model claude-haiku-4-5-20251001  # faster, cheaper model
""",
    )
    p.add_argument(
        "sources",
        nargs="+",
        metavar="SOURCE",
        help="Python file(s) or directory to generate tests for",
    )
    p.add_argument(
        "--output", "-o",
        metavar="DIR",
        help="Directory for generated test files (default: tests/ alongside source root)",
    )
    p.add_argument(
        "--stdout",
        action="store_true",
        help="Stream generated test code to stdout instead of writing files",
    )
    p.add_argument(
        "--no-write",
        action="store_true",
        help="Generate and display without writing any files (dry-run)",
    )
    p.add_argument(
        "--model",
        default="claude-sonnet-4-6",
        metavar="MODEL",
        help="Claude model to use (default: claude-sonnet-4-6)",
    )
    p.add_argument(
        "--concurrency",
        type=int,
        default=3,
        metavar="N",
        help="Max concurrent AI requests (default: 3)",
    )
    p.add_argument(
        "--version",
        action="version",
        version="testcraft 1.0.0",
    )
    return p


async def _generate_one(
    source: Path,
    source_root: Path,
    args: argparse.Namespace,
    semaphore: asyncio.Semaphore,
    statuses: dict[str, str],
    outputs: dict[str, Path | None],
) -> bool:
    """Generate tests for one source file. Returns True on success."""
    from .parser import parse_source_file
    from .generator import stream_tests

    key = str(source)

    async with semaphore:
        statuses[key] = "generating"
        try:
            info = await asyncio.to_thread(parse_source_file, source)

            pub_funcs = [f for f in info.functions if not f.name.startswith("_")]
            pub_classes = [c for c in info.classes if not c.name.startswith("_")]
            if not pub_funcs and not pub_classes:
                statuses[key] = "skipped"
                return False

            chunks: list[str] = []
            for chunk in await asyncio.to_thread(stream_tests, info, args.model):
                chunks.append(chunk)
                if args.stdout:
                    sys.stdout.write(chunk)
                    sys.stdout.flush()

            content = "".join(chunks)

            if not args.stdout and not args.no_write:
                from .writer import write_tests
                out_dir = Path(args.output) if args.output else None
                out_path = await asyncio.to_thread(
                    write_tests, source, content, out_dir, source_root
                )
                outputs[key] = out_path

            statuses[key] = "done"
            return True

        except EnvironmentError as e:
            console.print(f"\n[red]✗ {e}[/red]")
            statuses[key] = "error"
            return False
        except Exception as e:
            console.print(f"\n[red]✗ {source.name}: {e}[/red]")
            statuses[key] = "error"
            return False


async def _run(args: argparse.Namespace) -> int:
    from .parser import find_python_files
    from .display import console as display_console, make_status_table, make_summary_panel

    sources: list[Path] = []
    source_root = Path(".").resolve()

    for src_str in args.sources:
        src = Path(src_str).resolve()
        if src.is_dir():
            found = find_python_files(src)
            sources.extend(found)
            source_root = src
        elif src.is_file():
            sources.append(src)
            source_root = src.parent
        else:
            console.print(f"[red]✗ Not found:[/red] {src_str}")
            return 2

    if not sources:
        console.print("[yellow]No Python source files found.[/yellow]")
        return 1

    console.print(
        f"\n[bold cyan]testcraft[/bold cyan]  "
        f"[dim]{len(sources)} file(s) · model: {args.model}[/dim]\n"
    )

    statuses: dict[str, str] = {str(s): "pending" for s in sources}
    outputs: dict[str, Path | None] = {str(s): None for s in sources}
    semaphore = asyncio.Semaphore(args.concurrency)

    if args.stdout:
        for source in sources:
            console.print(f"[dim]─── {source} ───[/dim]", stderr=True)
            await _generate_one(source, source_root, args, semaphore, statuses, outputs)
        return 0

    # Live dashboard: concurrent generation with real-time table updates
    with Live(
        make_status_table(sources, statuses, outputs, source_root),
        console=display_console,
        refresh_per_second=4,
    ) as live:
        async def _tracked(source: Path) -> None:
            await _generate_one(source, source_root, args, semaphore, statuses, outputs)
            live.update(make_status_table(sources, statuses, outputs, source_root))

        async with asyncio.TaskGroup() as tg:
            for source in sources:
                tg.create_task(_tracked(source))

        live.update(make_status_table(sources, statuses, outputs, source_root))

    done = sum(1 for s in statuses.values() if s == "done")
    skipped = sum(1 for s in statuses.values() if s == "skipped")
    errors = sum(1 for s in statuses.values() if s == "error")

    display_console.print()
    display_console.print(make_summary_panel(done, skipped, errors))

    if done and not args.no_write and not args.stdout:
        display_console.print("\n[dim]Generated test files:[/dim]")
        for out in outputs.values():
            if out:
                display_console.print(f"  [green]→[/green] {out}")
    display_console.print()

    return 0 if errors == 0 else 1


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        return asyncio.run(_run(args))
    except KeyboardInterrupt:
        return 0


def entry_point() -> None:
    sys.exit(main())
