"""Decision stores: the persistence interface and two implementations.

Stores follow ADR-0004 (immutable, revisioned records): a revision, once saved, is never
changed. ``save`` appends a new revision, which must be higher than every stored revision
of that decision; saving an identical copy of a stored revision is a no-op, and saving
different content under a stored revision number raises :class:`RevisionConflictError`.

Records are stored as JSON (``model_dump(mode="json")``) and re-validated on load, after
the :mod:`~orgx.persistence.migrations` hook has brought them to the current schema.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Protocol, runtime_checkable
from urllib.parse import quote, unquote

from orgx.domain.decision import DecisionObject
from orgx.persistence.migrations import DEFAULT_MIGRATIONS, MigrationRegistry


class StoreError(RuntimeError):
    """Base class for store errors."""


class RevisionConflictError(StoreError):
    """Raised when a save would change or reorder stored revisions."""


class DecisionNotFoundError(StoreError, KeyError):
    """Raised when a decision or revision is not in the store."""


@runtime_checkable
class DecisionStore(Protocol):
    """Append-only storage for revisions of Decision Objects."""

    def save(self, decision: DecisionObject) -> None:
        """Store ``decision`` as a new revision (see the module rules)."""
        ...

    def load(self, decision_id: str, revision: int | None = None) -> DecisionObject:
        """Return the given revision, or the latest one when ``revision`` is ``None``."""
        ...

    def revisions(self, decision_id: str) -> tuple[int, ...]:
        """Return the stored revision numbers of ``decision_id`` in ascending order."""
        ...

    def decision_ids(self) -> tuple[str, ...]:
        """Return the identifiers of all stored decisions, sorted."""
        ...


class _AppendOnlyStore(ABC):
    """Shared save/load rules; subclasses provide raw payload storage."""

    def __init__(self, migrations: MigrationRegistry | None = None) -> None:
        self._migrations = migrations if migrations is not None else DEFAULT_MIGRATIONS

    @abstractmethod
    def _read(self, decision_id: str, revision: int) -> dict[str, Any]: ...

    @abstractmethod
    def _write(self, decision_id: str, revision: int, payload: dict[str, Any]) -> None: ...

    @abstractmethod
    def revisions(self, decision_id: str) -> tuple[int, ...]:
        """Return the stored revision numbers of ``decision_id`` in ascending order."""

    @abstractmethod
    def decision_ids(self) -> tuple[str, ...]:
        """Return the identifiers of all stored decisions, sorted."""

    def save(self, decision: DecisionObject) -> None:
        """Store ``decision`` as a new revision.

        Raises:
            RevisionConflictError: if the revision exists with different content, or is
                lower than the latest stored revision.
        """
        payload = decision.model_dump(mode="json")
        stored = self.revisions(decision.decision_id)
        if decision.revision in stored:
            existing = self.load(decision.decision_id, decision.revision)
            if existing.model_dump(mode="json") == payload:
                return
            raise RevisionConflictError(
                f"Revision {decision.revision} of {decision.decision_id} is already stored "
                "with different content; records are immutable."
            )
        if stored and decision.revision < stored[-1]:
            raise RevisionConflictError(
                f"Revision {decision.revision} of {decision.decision_id} is older than the "
                f"latest stored revision {stored[-1]}."
            )
        self._write(decision.decision_id, decision.revision, payload)

    def load(self, decision_id: str, revision: int | None = None) -> DecisionObject:
        """Return the given revision, or the latest one when ``revision`` is ``None``.

        Raises:
            DecisionNotFoundError: if the decision or revision is not stored.
            orgx.persistence.MigrationError: if the record cannot be migrated.
            StoreError: if the record's id or revision disagrees with where it was stored.
        """
        stored = self.revisions(decision_id)
        if not stored:
            raise DecisionNotFoundError(f"Decision {decision_id} is not stored.")
        wanted = stored[-1] if revision is None else revision
        if wanted not in stored:
            raise DecisionNotFoundError(f"Revision {wanted} of {decision_id} is not stored.")
        payload = self._migrations.migrate(self._read(decision_id, wanted))
        decision = DecisionObject.model_validate(payload)
        if decision.decision_id != decision_id or decision.revision != wanted:
            raise StoreError(
                f"Stored record for {decision_id} revision {wanted} contains "
                f"{decision.decision_id} revision {decision.revision}."
            )
        return decision


class InMemoryDecisionStore(_AppendOnlyStore):
    """A process-local store, useful for tests and short-lived agents.

    Records are kept as JSON-compatible payloads, so loading returns an independent,
    re-validated object exactly as a file store would.
    """

    def __init__(self, migrations: MigrationRegistry | None = None) -> None:
        super().__init__(migrations)
        self._data: dict[str, dict[int, dict[str, Any]]] = {}

    def _read(self, decision_id: str, revision: int) -> dict[str, Any]:
        return json.loads(json.dumps(self._data[decision_id][revision]))  # type: ignore[no-any-return]

    def _write(self, decision_id: str, revision: int, payload: dict[str, Any]) -> None:
        self._data.setdefault(decision_id, {})[revision] = json.loads(json.dumps(payload))

    def revisions(self, decision_id: str) -> tuple[int, ...]:
        """Return the stored revision numbers of ``decision_id`` in ascending order."""
        return tuple(sorted(self._data.get(decision_id, {})))

    def decision_ids(self) -> tuple[str, ...]:
        """Return the identifiers of all stored decisions, sorted."""
        return tuple(sorted(self._data))


_REVISION_FILE = re.compile(r"^(\d{8,})\.json$")


class JsonFileDecisionStore(_AppendOnlyStore):
    """One JSON file per revision: ``<root>/<decision id>/<revision:08d>.json``.

    Decision identifiers are percent-encoded in directory names (``:`` is not allowed in
    Windows paths). Each file is written to a temporary file and moved into place, so a
    crash never leaves a partial record. The store assumes a single writer per decision;
    it does not lock against concurrent writers.
    """

    def __init__(self, root: str | os.PathLike[str], migrations: MigrationRegistry | None = None):
        super().__init__(migrations)
        self.root = Path(root)

    def _dir(self, decision_id: str) -> Path:
        return self.root / quote(decision_id, safe="._-")

    def _path(self, decision_id: str, revision: int) -> Path:
        return self._dir(decision_id) / f"{revision:08d}.json"

    def _read(self, decision_id: str, revision: int) -> dict[str, Any]:
        with self._path(decision_id, revision).open(encoding="utf-8") as handle:
            payload = json.load(handle)
        if not isinstance(payload, dict):
            raise StoreError(
                f"Stored record for {decision_id} revision {revision} is not an object"
            )
        return payload

    def _write(self, decision_id: str, revision: int, payload: dict[str, Any]) -> None:
        directory = self._dir(decision_id)
        directory.mkdir(parents=True, exist_ok=True)
        text = json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False) + "\n"
        fd, tmp = tempfile.mkstemp(dir=directory, prefix=".tmp-", suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(text)
            os.replace(tmp, self._path(decision_id, revision))
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise

    def revisions(self, decision_id: str) -> tuple[int, ...]:
        """Return the stored revision numbers of ``decision_id`` in ascending order."""
        directory = self._dir(decision_id)
        if not directory.is_dir():
            return ()
        found = (_REVISION_FILE.match(p.name) for p in directory.iterdir() if p.is_file())
        return tuple(sorted(int(m.group(1)) for m in found if m))

    def decision_ids(self) -> tuple[str, ...]:
        """Return the identifiers of all stored decisions, sorted."""
        if not self.root.is_dir():
            return ()
        ids = (unquote(p.name) for p in self.root.iterdir() if p.is_dir())
        return tuple(sorted(i for i in ids if self.revisions(i)))
