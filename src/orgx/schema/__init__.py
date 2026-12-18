"""JSON Schema export for the OrgX Decision Object."""

from __future__ import annotations

import json
from typing import Any

from orgx.domain.decision import SCHEMA_VERSION, DecisionObject

SCHEMA_ID = f"https://orgx.dev/schemas/decision-object/{SCHEMA_VERSION}.json"


def decision_object_schema() -> dict[str, Any]:
    """Return the JSON Schema (draft 2020-12) for :class:`DecisionObject`."""
    schema = DecisionObject.model_json_schema(mode="validation")
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": SCHEMA_ID,
        **schema,
    }


def schema_json() -> str:
    """Return the schema as stable, pretty-printed JSON with a trailing newline."""
    return json.dumps(decision_object_schema(), indent=2, sort_keys=True) + "\n"
