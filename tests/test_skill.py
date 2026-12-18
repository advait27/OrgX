"""Checks that the skill package stays consistent with the library."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from orgx.examples.airline_turnaround import build_example
from orgx.methods import CATALOGUE

SKILL = Path(__file__).resolve().parents[1] / "skills" / "orgx-intelligence"


def test_frontmatter_and_layout() -> None:
    text = (SKILL / "SKILL.md").read_text()
    match = re.match(r"^---\nname: orgx-intelligence\ndescription: (.+?)\n---\n", text, re.S)
    assert match and len(match.group(1)) <= 1024
    for folder, n in (("references", 7), ("workflows", 6), ("agents", 6), ("templates", 4)):
        assert len(list((SKILL / folder).glob("*.md"))) == n, folder
    for script in ("decision_score", "evidence_check", "impact_analysis", "model_validation"):
        assert (SKILL / "scripts" / f"{script}.py").exists()


def test_skill_does_not_overclaim_methods() -> None:
    guide = (SKILL / "references" / "management-science.md").read_text()
    keywords = {
        "forecasting.time_series": "| Forecasting |",
        "causal.inference": "| Causal inference |",
        "six_sigma.dmaic": "| DMAIC / SPC |",
        "game_theory.normal_form": "| Game theory |",
        "system_dynamics.stock_flow": "| System dynamics |",
        "investigation.hypothesis_tree": "| Hypothesis tree + FDR (Veritas) |",
    }
    not_implemented = {m.method_id for m in CATALOGUE if not m.implemented}
    assert not_implemented == set(keywords), "update the skill guide for catalogue changes"
    for method_id, key in keywords.items():
        row = next(line for line in guide.splitlines() if key in line)
        assert "Catalogued only" in row or "External tool" in row, method_id


def _run(script: str, payload: object, tmp_path: Path) -> subprocess.CompletedProcess[str]:
    f = tmp_path / "in.json"
    f.write_text(json.dumps(payload, default=str))
    return subprocess.run(
        [sys.executable, str(SKILL / "scripts" / f"{script}.py"), str(f)],
        capture_output=True,
        text=True,
        check=False,
    )


def test_scripts_run_on_example(tmp_path: Path) -> None:
    decision = json.loads(build_example().model_dump_json())
    assert json.loads(_run("model_validation", decision, tmp_path).stdout)["valid"]
    ev = _run("evidence_check", decision, tmp_path)
    assert ev.returncode == 0 and json.loads(ev.stdout)["blocking"] is False
    assert json.loads(_run("impact_analysis", decision, tmp_path).stdout)[0]["target_met"] is None
    bad = {**decision, "status": "approved"}
    out = _run("model_validation", bad, tmp_path)
    assert out.returncode == 1 and "granted human approval" in out.stdout
    scores = {
        "criteria": [
            {"criterion_id": "c", "name": "Cost", "direction": "minimise", "weight": 1},
            {"criterion_id": "q", "name": "Quality", "direction": "maximise", "weight": 2},
        ],
        "options": {"a": {"c": 1, "q": 1}, "b": {"c": 2, "q": 5}},
    }
    res = json.loads(_run("decision_score", scores, tmp_path).stdout)
    assert res["mode"] == "computed" and res["mcda"]["ranking"] == ["b", "a"]
