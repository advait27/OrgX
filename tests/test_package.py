from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

import orgx
from orgx.__main__ import main

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(sys.version_info < (3, 11), reason="tomllib needs Python 3.11+")
def test_version_matches_pyproject() -> None:
    import importlib

    tomllib = importlib.import_module("tomllib")
    data = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert data["project"]["version"] == orgx.__version__


def test_domain_has_no_heavy_imports() -> None:
    """The domain layer must not import LLM, orchestration or solver libraries (ADR-0001)."""
    forbidden = re.compile(r"^\s*(from|import)\s+(scipy|numpy|langgraph|openai|anthropic|litellm)")
    for path in (ROOT / "src" / "orgx" / "domain").glob("*.py"):
        assert not forbidden.search(path.read_text(), re.M), path


def test_cli(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["version"]) == 0
    assert capsys.readouterr().out.strip() == orgx.__version__
    assert main(["schema"]) == 0
    assert '"$schema"' in capsys.readouterr().out
    assert main([]) == 2
