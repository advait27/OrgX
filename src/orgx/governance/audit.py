"""Append-only, hash-chained audit log (in memory).

Each entry's hash covers its content and the previous entry's hash, so editing, deleting
or reordering entries is detectable by :meth:`AuditLog.verify`. As with any self-contained
hash chain, an actor able to rewrite the whole log can forge a consistent chain; anchoring
the head hash externally is required to detect that.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from orgx.domain.actors import Actor
from orgx.domain.base import OrgXModel, utc_now
from orgx.evidence.registry import sha256_json

GENESIS = "0" * 64


class AuditEntry(OrgXModel):
    """One audit event."""

    sequence: int
    at: datetime
    actor: Actor
    event: str
    subject_id: str
    payload: dict[str, Any]
    previous_hash: str
    entry_hash: str


def _entry_hash(
    sequence: int,
    at: datetime,
    actor: Actor,
    event: str,
    subject_id: str,
    payload: dict[str, Any],
    previous_hash: str,
) -> str:
    return sha256_json(
        {
            "sequence": sequence,
            "at": at.isoformat(),
            "actor": actor.model_dump(mode="json"),
            "event": event,
            "subject_id": subject_id,
            "payload": payload,
            "previous_hash": previous_hash,
        }
    )


class AuditLog:
    """Append-only audit log with tamper-evident chaining."""

    def __init__(self) -> None:
        self._entries: list[AuditEntry] = []

    @property
    def entries(self) -> tuple[AuditEntry, ...]:
        """Return entries in order."""
        return tuple(self._entries)

    @property
    def head(self) -> str:
        """Return the latest entry hash (or the genesis hash when empty)."""
        return self._entries[-1].entry_hash if self._entries else GENESIS

    def append(
        self, actor: Actor, event: str, subject_id: str, payload: dict[str, Any] | None = None
    ) -> AuditEntry:
        """Append an event and return the created entry."""
        payload = dict(payload or {})
        seq = len(self._entries)
        at = utc_now()
        prev = self.head
        entry = AuditEntry(
            sequence=seq,
            at=at,
            actor=actor,
            event=event,
            subject_id=subject_id,
            payload=payload,
            previous_hash=prev,
            entry_hash=_entry_hash(seq, at, actor, event, subject_id, payload, prev),
        )
        self._entries.append(entry)
        return entry

    @staticmethod
    def verify_entries(entries: tuple[AuditEntry, ...] | list[AuditEntry]) -> bool:
        """Return ``True`` if ``entries`` form an unbroken chain from genesis."""
        prev = GENESIS
        for i, e in enumerate(entries):
            expected = _entry_hash(
                e.sequence, e.at, e.actor, e.event, e.subject_id, e.payload, e.previous_hash
            )
            if e.sequence != i or e.previous_hash != prev or e.entry_hash != expected:
                return False
            prev = e.entry_hash
        return True

    def verify(self) -> bool:
        """Verify this log's chain."""
        return self.verify_entries(self._entries)
