"""Append-only, hash-chained audit log with pluggable storage and external anchoring.

Each entry's hash covers its content and the previous entry's hash, so editing, deleting
or reordering entries is detectable by :meth:`AuditLog.verify`. A self-contained chain
cannot detect an actor who rewrites the *whole* log consistently; for that, the head hash
must be recorded somewhere the writer of the log cannot change. OrgX supports this with
two pluggable interfaces:

* :class:`AuditSink` - where entries are stored. :class:`InMemoryAuditSink` (the default)
  and :class:`JsonlAuditSink` (an append-only JSON Lines file) are provided. A sink is
  re-verified when a log is opened on it, and a log refuses to extend a broken chain.
* :class:`AnchorSink` - where :class:`AuditAnchor` checkpoints (sequence number and head
  hash) are published. :class:`JsonlAnchorSink` writes them to a separate file; real
  deployments should implement the protocol over storage the log writer cannot rewrite
  (a WORM bucket, a ticketing system, a transparency log, a signed git commit, ...).

:meth:`AuditLog.check` verifies the chain and every anchor. Anchoring proves that the log
has not been rewritten *up to each anchor*; entries after the latest anchor are protected
only by the chain itself.
"""

from __future__ import annotations

import os
from collections.abc import Iterable, Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from pydantic import Field
from pydantic_core import to_jsonable_python

from orgx.domain.actors import Actor
from orgx.domain.base import OrgXModel, utc_now
from orgx.evidence.registry import sha256_json

GENESIS = "0" * 64


class AuditIntegrityError(RuntimeError):
    """Raised when stored audit entries do not form a valid chain."""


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


class AuditAnchor(OrgXModel):
    """A checkpoint of the log head, meant to be stored outside the log's control.

    ``sequence`` is the sequence number of the last entry covered (``-1`` for an empty
    log, whose head is the genesis hash).
    """

    log_id: str = Field(min_length=1)
    sequence: int = Field(ge=-1)
    head_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    anchored_at: datetime


class AuditVerification(OrgXModel):
    """Outcome of :meth:`AuditLog.check`."""

    chain_valid: bool
    entries: int
    anchors_checked: int
    problems: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        """Return ``True`` when the chain and every anchor verified."""
        return self.chain_valid and not self.problems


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


# --------------------------------------------------------------------------- sinks
@runtime_checkable
class AuditSink(Protocol):
    """Durable storage for audit entries, in sequence order."""

    def load(self) -> list[AuditEntry]:
        """Return every stored entry in order."""
        ...

    def write(self, entry: AuditEntry) -> None:
        """Durably append ``entry``; raise if it cannot be stored."""
        ...


class InMemoryAuditSink:
    """Keeps entries in memory only (the default; nothing survives the process)."""

    def __init__(self) -> None:
        self._entries: list[AuditEntry] = []

    def load(self) -> list[AuditEntry]:
        """Return every stored entry in order."""
        return list(self._entries)

    def write(self, entry: AuditEntry) -> None:
        """Append ``entry``."""
        self._entries.append(entry)


class JsonlAuditSink:
    """Append-only JSON Lines file: one entry per line, flushed and fsynced on write.

    Assumes a single writer process. The file can be read and verified independently of
    OrgX: each line is the entry's JSON, and the hash rule is documented in ADR-0010.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def load(self) -> list[AuditEntry]:
        """Return every stored entry; a malformed or truncated line raises."""
        if not self.path.exists():
            return []
        entries: list[AuditEntry] = []
        with self.path.open(encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, start=1):
                if not line.strip():
                    continue
                if not line.endswith("\n"):
                    raise AuditIntegrityError(f"{self.path}:{lineno}: truncated audit entry.")
                try:
                    entries.append(AuditEntry.model_validate_json(line))
                except ValueError as exc:
                    raise AuditIntegrityError(f"{self.path}:{lineno}: {exc}") from exc
        return entries

    def write(self, entry: AuditEntry) -> None:
        """Append ``entry`` as one line and fsync the file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(entry.model_dump_json() + "\n")
            fh.flush()
            os.fsync(fh.fileno())


@runtime_checkable
class AnchorSink(Protocol):
    """Somewhere outside the log's control to publish head-hash checkpoints."""

    def publish(self, anchor: AuditAnchor) -> None:
        """Record ``anchor``."""
        ...

    def anchors(self, log_id: str) -> tuple[AuditAnchor, ...]:
        """Return the anchors recorded for ``log_id`` in publication order."""
        ...


class JsonlAnchorSink:
    """Writes anchors to a JSON Lines file.

    Useful when the file lives on storage the log writer cannot modify (another host, a
    write-once bucket mount, a repository the auditor controls). On the same disk as the
    log it only guards against accidental edits.
    """

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    def publish(self, anchor: AuditAnchor) -> None:
        """Append ``anchor`` as one line and fsync the file."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(anchor.model_dump_json() + "\n")
            fh.flush()
            os.fsync(fh.fileno())

    def anchors(self, log_id: str) -> tuple[AuditAnchor, ...]:
        """Return the anchors recorded for ``log_id``."""
        if not self.path.exists():
            return ()
        out = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                anchor = AuditAnchor.model_validate_json(line)
                if anchor.log_id == log_id:
                    out.append(anchor)
        return tuple(out)


def verify_against_anchors(
    entries: Sequence[AuditEntry], anchors: Iterable[AuditAnchor]
) -> tuple[str, ...]:
    """Return problems found comparing ``entries`` with ``anchors`` (empty when all match).

    An anchor matches when the entry at its sequence number has its head hash. A log that
    is shorter than an anchor has lost entries; a different hash means the log was
    rewritten up to that point.
    """
    problems: list[str] = []
    for anchor in anchors:
        if anchor.sequence == -1:
            if anchor.head_hash != GENESIS:
                problems.append("Anchor for an empty log does not carry the genesis hash.")
            continue
        if anchor.sequence >= len(entries):
            problems.append(
                f"Anchor at sequence {anchor.sequence} is beyond the log's "
                f"{len(entries)} entries: entries were removed."
            )
        elif entries[anchor.sequence].entry_hash != anchor.head_hash:
            problems.append(
                f"Entry {anchor.sequence} does not match its anchor: the log was rewritten."
            )
    return tuple(problems)


# --------------------------------------------------------------------------- log
class AuditLog:
    """Append-only audit log with tamper-evident chaining.

    ``sink`` stores entries (default: in memory). When a log is opened on a sink that
    already holds entries, they are verified and :class:`AuditIntegrityError` is raised if
    the chain is broken, so a damaged log is never silently extended. ``anchor_sink``,
    if given, receives checkpoints from :meth:`anchor` and is consulted by :meth:`check`.
    """

    def __init__(
        self,
        sink: AuditSink | None = None,
        *,
        anchor_sink: AnchorSink | None = None,
        log_id: str = "orgx-audit",
    ) -> None:
        self._sink: AuditSink = sink if sink is not None else InMemoryAuditSink()
        self._anchor_sink = anchor_sink
        self.log_id = log_id
        entries = self._sink.load()
        if not self.verify_entries(entries):
            raise AuditIntegrityError("Stored audit entries do not form a valid hash chain.")
        self._entries: list[AuditEntry] = entries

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
        """Append an event, store it in the sink and return the created entry.

        The payload is normalised to JSON-compatible values first, so that the entry hash
        is the same before and after a round trip through a file.
        """
        clean: dict[str, Any] = to_jsonable_python(dict(payload or {}))
        seq = len(self._entries)
        at = utc_now()
        prev = self.head
        entry = AuditEntry(
            sequence=seq,
            at=at,
            actor=actor,
            event=event,
            subject_id=subject_id,
            payload=clean,
            previous_hash=prev,
            entry_hash=_entry_hash(seq, at, actor, event, subject_id, clean, prev),
        )
        self._sink.write(entry)
        self._entries.append(entry)
        return entry

    def anchor(self) -> AuditAnchor:
        """Return a checkpoint of the current head and publish it to the anchor sink."""
        anchor = AuditAnchor(
            log_id=self.log_id,
            sequence=len(self._entries) - 1,
            head_hash=self.head,
            anchored_at=utc_now(),
        )
        if self._anchor_sink is not None:
            self._anchor_sink.publish(anchor)
        return anchor

    @staticmethod
    def verify_entries(entries: Sequence[AuditEntry]) -> bool:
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

    def check(self, anchors: Iterable[AuditAnchor] | None = None) -> AuditVerification:
        """Verify the stored chain and the given anchors (default: the anchor sink's).

        Entries are re-read from the sink, so edits made to the stored log after it was
        opened are detected.
        """
        try:
            stored = self._sink.load()
        except AuditIntegrityError as exc:
            return AuditVerification(
                chain_valid=False, entries=0, anchors_checked=0, problems=(str(exc),)
            )
        if anchors is None:
            anchors = self._anchor_sink.anchors(self.log_id) if self._anchor_sink else ()
        anchor_list = list(anchors)
        chain_valid = self.verify_entries(stored)
        problems = list(verify_against_anchors(stored, anchor_list))
        if not chain_valid:
            problems.insert(0, "Hash chain is broken.")
        return AuditVerification(
            chain_valid=chain_valid,
            entries=len(stored),
            anchors_checked=len(anchor_list),
            problems=tuple(problems),
        )
