"""An evidence registry with provenance, content hashing and derivation checks.

The registry stores :class:`~orgx.domain.EvidenceRecord` objects. It does not store the
evidence content itself (data minimisation): callers may supply content bytes so that a
SHA-256 fingerprint is recorded, and may later re-supply the bytes to check integrity.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator
from typing import Any

from orgx.domain.actors import Actor
from orgx.domain.base import utc_now
from orgx.domain.evidence import EvidenceRecord, Verification, VerificationStatus


def sha256_bytes(content: bytes) -> str:
    """Return the hex SHA-256 digest of ``content``."""
    return hashlib.sha256(content).hexdigest()


def sha256_json(value: Any) -> str:
    """Return the SHA-256 of a canonical JSON encoding (sorted keys, no whitespace)."""
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str)
    return sha256_bytes(encoded.encode("utf-8"))


class EvidenceRegistry:
    """In-memory registry keyed by ``evidence_id``.

    Invariants: identifiers are unique, and every ``derived_from`` edge points at evidence
    already registered (so the derivation graph is acyclic by construction).
    """

    def __init__(self, records: Iterable[EvidenceRecord] = ()) -> None:
        self._records: dict[str, EvidenceRecord] = {}
        for record in records:
            self.register(record)

    def register(self, record: EvidenceRecord, content: bytes | None = None) -> EvidenceRecord:
        """Register ``record``; if ``content`` is given, record its SHA-256 fingerprint.

        Raises:
            ValueError: on a duplicate id, an unknown ``derived_from`` id, or a supplied
                content hash that disagrees with the record's declared hash.
        """
        if record.evidence_id in self._records:
            raise ValueError(f"Evidence ID already registered: {record.evidence_id}")
        missing = [d for d in record.derived_from if d not in self._records]
        if missing:
            raise ValueError(
                f"Evidence {record.evidence_id} is derived from unregistered evidence: {missing}"
            )
        if content is not None:
            digest = sha256_bytes(content)
            if record.content_sha256 is not None and record.content_sha256 != digest:
                raise ValueError(f"Declared content hash for {record.evidence_id} does not match")
            record = record.model_copy(update={"content_sha256": digest})
        self._records[record.evidence_id] = record
        return record

    def get(self, evidence_id: str) -> EvidenceRecord:
        """Return the record for ``evidence_id`` (``KeyError`` if absent)."""
        return self._records[evidence_id]

    def records(self) -> tuple[EvidenceRecord, ...]:
        """Return all records in registration order."""
        return tuple(self._records.values())

    def __len__(self) -> int:
        return len(self._records)

    def __iter__(self) -> Iterator[EvidenceRecord]:
        return iter(self._records.values())

    def __contains__(self, evidence_id: object) -> bool:
        return evidence_id in self._records

    def verify_content(self, evidence_id: str, content: bytes, checked_by: Actor) -> EvidenceRecord:
        """Check ``content`` against the recorded fingerprint and append the verification.

        Returns the updated record. The status is ``verified`` when hashes match,
        ``conflicting`` when they differ, and ``unverified`` when no fingerprint exists.
        """
        record = self._records[evidence_id]
        digest = sha256_bytes(content)
        if record.content_sha256 is None:
            status, detail = VerificationStatus.UNVERIFIED, "no recorded fingerprint"
        elif record.content_sha256 == digest:
            status, detail = VerificationStatus.VERIFIED, "content hash matches"
        else:
            status, detail = VerificationStatus.CONFLICTING, "content hash differs"
        verification = Verification(
            status=status,
            method="sha256-content-match",
            checked_at=utc_now(),
            checked_by=checked_by,
            detail=detail,
        )
        updated = record.model_copy(update={"verifications": (*record.verifications, verification)})
        self._records[evidence_id] = updated
        return updated

    def lineage(self, evidence_id: str) -> list[str]:
        """Return ``evidence_id`` and all of its ancestors, depth-first, without repeats."""
        seen: list[str] = []
        stack = [evidence_id]
        while stack:
            current = stack.pop()
            if current in seen:
                continue
            seen.append(current)
            stack.extend(reversed(self._records[current].derived_from))
        return seen
