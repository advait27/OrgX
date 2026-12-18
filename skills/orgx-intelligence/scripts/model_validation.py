"""Validate a Decision Object JSON file against the OrgX model and its invariants.

Usage: python model_validation.py decision.json
Exit code 0 when valid, 1 with a list of errors otherwise.
"""

from __future__ import annotations

import sys

from _common import emit, load_json, require_orgx


def main(argv: list[str]) -> int:
    require_orgx()
    from pydantic import ValidationError

    from orgx.domain import DecisionObject

    try:
        decision = DecisionObject.model_validate(load_json(argv[1] if len(argv) > 1 else "-"))
    except ValidationError as exc:
        emit({"valid": False, "errors": [e["msg"] for e in exc.errors()]})
        return 1
    emit({"valid": True, "decision_id": decision.decision_id, "status": decision.status.value})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
