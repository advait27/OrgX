"""Structural evidence-sufficiency report for a Decision Object JSON file.

Usage: python evidence_check.py decision.json
Exit code 1 if any blocking finding exists.
"""

from __future__ import annotations

import sys

from _common import emit, load_json, require_orgx


def main(argv: list[str]) -> int:
    require_orgx()
    from orgx.domain import DecisionObject
    from orgx.evidence import assess_sufficiency

    decision = DecisionObject.model_validate(load_json(argv[1] if len(argv) > 1 else "-"))
    report = assess_sufficiency(decision)
    emit({"blocking": report.blocking, **report.model_dump(mode="json")})
    return 1 if report.blocking else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
