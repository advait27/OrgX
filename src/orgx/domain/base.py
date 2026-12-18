"""Shared base types for OrgX domain models.

All domain models are immutable (``frozen``) and reject unknown fields. Collections are
tuples so a model cannot be mutated after validation; updates produce new objects via
``model_copy`` and are re-validated by the functions that perform them.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

#: Stable identifier: starts alphanumeric, then letters, digits, ``.``, ``_``, ``:``, ``-``.
Identifier = Annotated[
    str,
    StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$"),
]

#: Non-empty, whitespace-trimmed text.
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10_000)]

#: Probability-like confidence in the closed interval [0, 1].
Probability = Annotated[float, Field(ge=0.0, le=1.0)]


def utc_now() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(timezone.utc)


def new_id(prefix: str) -> str:
    """Return a new random identifier such as ``dec-1a2b3c4d5e6f``."""
    return f"{prefix}-{uuid4().hex[:12]}"


class OrgXModel(BaseModel):
    """Base class: immutable, strict about unknown fields, JSON-serialisable."""

    model_config = ConfigDict(frozen=True, extra="forbid", str_strip_whitespace=True)
