# testcraft

**AI-powered pytest test generator** — point it at Python source code, and it streams comprehensive, idiomatic tests back using Claude.

```
testcraft src/utils.py          # one file
testcraft src/                  # whole directory, concurrently
testcraft src/ -o tests/        # custom output location
testcraft src/utils.py --stdout # pipe the code anywhere
```

## Install

```bash
pip install testcraft
export ANTHROPIC_API_KEY=sk-ant-...
```

## What it does

1. **Parses** your Python source with the `ast` module — extracts every public function and class: signatures, type hints, docstrings, async flags
2. **Prompts** Claude with rich context: signatures, source snippets, docstrings, and explicit quality requirements
3. **Streams** test code token-by-token; the live Rich dashboard updates as each file finishes
4. **Writes** to `tests/test_<name>.py`, mirroring your directory structure

## Usage

```bash
# Single file
testcraft mymodule.py

# Directory — generates tests for every .py file (excluding existing tests)
testcraft src/

# Custom test output directory
testcraft src/ --output my_tests/

# Stream all generated code to stdout (for piping / reviewing)
testcraft src/utils.py --stdout

# Dry-run: preview what would be generated without writing
testcraft src/ --no-write

# Higher concurrency — more parallel Claude requests
testcraft src/ --concurrency 5

# Faster / cheaper model
testcraft src/ --model claude-haiku-4-5-20251001
```

## Sample output

Given `math_utils.py`:
```python
def clamp(value: float, low: float, high: float) -> float:
    """Clamp value to [low, high]."""
    return max(low, min(high, value))

def percentile(values: list[float], p: float) -> float:
    """Return the p-th percentile of values (0–100)."""
    ...
```

testcraft streams:
```python
import pytest
from math_utils import clamp, percentile

def test_clamp_value_within_range():
    assert clamp(5.0, 0.0, 10.0) == 5.0

def test_clamp_below_lower_bound():
    assert clamp(-1.0, 0.0, 10.0) == 0.0

def test_clamp_above_upper_bound():
    assert clamp(15.0, 0.0, 10.0) == 10.0

def test_clamp_equal_bounds():
    assert clamp(5.0, 3.0, 3.0) == 3.0

def test_percentile_median():
    result = percentile([1.0, 2.0, 3.0, 4.0, 5.0], 50)
    assert result == pytest.approx(3.0)

def test_percentile_minimum():
    assert percentile([10.0, 20.0, 30.0], 0) == pytest.approx(10.0)

def test_percentile_invalid_raises():
    with pytest.raises((ValueError, IndexError)):
        percentile([], 50)
```

## CLI reference

| Flag | Default | Description |
|------|---------|-------------|
| `SOURCE` | — | Python file(s) or directory |
| `--output` / `-o` | `tests/` | Output directory for test files |
| `--stdout` | off | Stream to stdout instead of writing files |
| `--no-write` | off | Generate without touching the filesystem |
| `--model` | `claude-sonnet-4-6` | Claude model ID |
| `--concurrency` | `3` | Max parallel AI requests |
| `--version` | — | Show version and exit |

## Breakthrough techniques

### LLM integration (streaming)
Claude generates tests token-by-token using `client.messages.stream()`. You see output as it arrives — no waiting for the full response before anything displays.

### Full async architecture
`asyncio.TaskGroup` processes multiple source files concurrently, each behind a semaphore that caps the number of live Claude API calls. File I/O and subprocess calls run via `asyncio.to_thread()` so the event loop stays non-blocking.

### Live Rich dashboard
`rich.Live` renders a table that updates in real-time as each file moves from `pending → generating → done`. Every completed file immediately reflects its status and output path.

## Requirements

- Python ≥ 3.11
- `ANTHROPIC_API_KEY` environment variable set

## License

MIT
