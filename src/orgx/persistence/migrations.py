"""Schema migration hook for stored Decision Objects.

Stored decisions are plain JSON objects with a ``schema_version`` key. When the Decision
Object schema changes, register a migration that rewrites a payload from one version to
the next; stores apply the chain on load so old records stay readable.

There are no migrations yet: ``0.2.0`` is the first schema version OrgX persists. The
0.1.0 prototype ``DecisionRecord`` is a different model and is not migrated (ADR-0003).
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from itertools import pairwise
from typing import Any

from orgx.domain.decision import SCHEMA_VERSION

#: A migration takes a payload at one schema version and returns it at the next.
Migration = Callable[[dict[str, Any]], dict[str, Any]]


class MigrationError(ValueError):
    """Raised when a payload cannot be brought to the target schema version."""


class MigrationRegistry:
    """Ordered single-step migrations keyed by the version they migrate from.

    Each source version has at most one migration, so the chain from any version is
    unique. The registry, not the migration function, sets ``schema_version`` after each
    step, and works on a deep copy so the caller's payload is never mutated.
    """

    def __init__(self) -> None:
        self._steps: dict[str, tuple[str, Migration]] = {}

    def register(self, from_version: str, to_version: str) -> Callable[[Migration], Migration]:
        """Return a decorator that registers a migration ``from_version -> to_version``."""
        if from_version == to_version:
            raise ValueError("A migration must change the schema version.")
        if from_version in self._steps:
            raise ValueError(f"A migration from {from_version} is already registered.")

        def decorator(func: Migration) -> Migration:
            self._steps[from_version] = (to_version, func)
            return func

        return decorator

    def path(self, from_version: str, target: str = SCHEMA_VERSION) -> list[str]:
        """Return the versions visited from ``from_version`` to ``target``, inclusive."""
        versions = [from_version]
        while versions[-1] != target:
            step = self._steps.get(versions[-1])
            if step is None:
                raise MigrationError(
                    f"No migration path from schema {from_version} to {target} "
                    f"(stuck at {versions[-1]})."
                )
            if step[0] in versions:
                raise MigrationError(f"Migration cycle at schema {step[0]}.")
            versions.append(step[0])
        return versions

    def migrate(self, payload: dict[str, Any], target: str = SCHEMA_VERSION) -> dict[str, Any]:
        """Return a copy of ``payload`` migrated to ``target``.

        Raises:
            MigrationError: if the payload has no string ``schema_version``, or no chain of
                registered migrations reaches ``target``.
        """
        version = payload.get("schema_version")
        if not isinstance(version, str):
            raise MigrationError("Payload has no string 'schema_version'.")
        result = copy.deepcopy(payload)
        versions = self.path(version, target)
        for current, nxt in pairwise(versions):
            result = self._steps[current][1](result)
            if not isinstance(result, dict):
                raise MigrationError(f"Migration from {current} did not return an object.")
            result["schema_version"] = nxt
        return result


#: Migrations applied by stores that are not given their own registry.
DEFAULT_MIGRATIONS = MigrationRegistry()
