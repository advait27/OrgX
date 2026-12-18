"""Compare recorded outcomes with success criteria (descriptive, no causal attribution).

Usage: python impact_analysis.py decision.json
"""

from __future__ import annotations

import sys

from _common import emit, load_json, require_orgx


def main(argv: list[str]) -> int:
    require_orgx()
    from orgx.domain import DecisionObject
    from orgx.evaluation import assess_outcomes

    decision = DecisionObject.model_validate(load_json(argv[1] if len(argv) > 1 else "-"))
    emit([a.model_dump(mode="json") for a in assess_outcomes(decision)])
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
