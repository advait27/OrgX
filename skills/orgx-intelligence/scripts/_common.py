"""Shared helpers for OrgX skill scripts."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def require_orgx() -> None:
    """Exit with a clear message if the OrgX library is missing."""
    try:
        import orgx  # noqa: F401
    except ImportError:
        sys.stderr.write(
            "OrgX library not installed: pip install orgx-intelligence\n"
            "Without it, mark every analysis as [PROPOSED].\n"
        )
        raise SystemExit(3) from None


def load_json(path: str) -> Any:
    """Load JSON from a file path, or stdin when path is '-'."""
    text = sys.stdin.read() if path == "-" else Path(path).read_text(encoding="utf-8")
    return json.loads(text)


def emit(payload: Any) -> None:
    """Print JSON to stdout."""
    sys.stdout.write(json.dumps(payload, indent=2, sort_keys=True, default=str) + "\n")
