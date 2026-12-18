"""Weighted-sum MCDA and weight sensitivity from a JSON scores file.

Usage: python decision_score.py scores.json

Input: {"criteria": [{"criterion_id", "name", "direction", "weight"}...],
        "options": {"opt-a": {"crit": value, ...}, ...},
        "excluded": {"opt-x": "reason"}}            # optional
Output: JSON with mode "computed", ranking, totals, contributions and sensitivity.
"""

from __future__ import annotations

import sys

from _common import emit, load_json, require_orgx


def main(argv: list[str]) -> int:
    require_orgx()
    from orgx import __version__
    from orgx.domain import Criterion
    from orgx.evidence import sha256_json
    from orgx.methods import weight_sensitivity, weighted_sum

    data = load_json(argv[1] if len(argv) > 1 else "-")
    criteria = [Criterion.model_validate(c) for c in data["criteria"]]
    excluded = data.get("excluded", {})
    result = weighted_sum(criteria, data["options"], excluded=excluded)
    sens = weight_sensitivity(criteria, data["options"], excluded=excluded)
    emit(
        {
            "mode": "computed",
            "implementation": f"orgx {__version__}",
            "inputs_sha256": sha256_json(data),
            "mcda": result.model_dump(mode="json"),
            "sensitivity": sens.model_dump(mode="json"),
            "robust": sens.robust,
        }
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
