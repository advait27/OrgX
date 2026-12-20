from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import pytest

from orgx.domain import Actor
from orgx.governance import (
    GENESIS,
    AnchorSink,
    AuditAnchor,
    AuditIntegrityError,
    AuditLog,
    AuditSink,
    InMemoryAuditSink,
    JsonlAnchorSink,
    JsonlAuditSink,
    verify_against_anchors,
)


def test_sinks_satisfy_protocols(tmp_path: Path) -> None:
    assert isinstance(InMemoryAuditSink(), AuditSink)
    assert isinstance(JsonlAuditSink(tmp_path / "a.jsonl"), AuditSink)
    assert isinstance(JsonlAnchorSink(tmp_path / "b.jsonl"), AnchorSink)


def test_jsonl_round_trip_preserves_hashes(tmp_path: Path, human: Actor) -> None:
    path = tmp_path / "logs" / "audit.jsonl"
    log = AuditLog(JsonlAuditSink(path))
    when = datetime(2026, 12, 20, 12, 30, tzinfo=timezone.utc)
    log.append(human, "approval.granted", "rec-1", {"at": when, "roles": ("a", "b"), "n": 1.5})
    log.append(human, "decision.transition", "dec-1")
    assert log.entries[0].payload == {"at": "2026-12-20T12:30:00Z", "roles": ["a", "b"], "n": 1.5}

    reopened = AuditLog(JsonlAuditSink(path))
    assert reopened.entries == log.entries and reopened.head == log.head
    reopened.append(human, "execution.started", "ex-1")
    assert len(AuditLog(JsonlAuditSink(path)).entries) == 3
    assert reopened.check().ok


def test_opening_a_tampered_log_refuses_to_extend_it(tmp_path: Path, human: Actor) -> None:
    path = tmp_path / "audit.jsonl"
    log = AuditLog(JsonlAuditSink(path))
    log.append(human, "approval.granted", "rec-1", {"note": "ok"})
    log.append(human, "decision.transition", "dec-1")
    lines = path.read_text().splitlines()
    path.write_text(lines[0].replace('"ok"', '"changed"') + "\n" + lines[1] + "\n")
    report = log.check()
    assert not report.ok and not report.chain_valid and report.problems[0].startswith("Hash")
    with pytest.raises(AuditIntegrityError, match="valid hash chain"):
        AuditLog(JsonlAuditSink(path))


def test_truncated_or_malformed_lines_are_detected(tmp_path: Path, human: Actor) -> None:
    path = tmp_path / "audit.jsonl"
    log = AuditLog(JsonlAuditSink(path))
    log.append(human, "approval.granted", "rec-1")
    path.write_text(path.read_text() + '{"sequence": 1')
    with pytest.raises(AuditIntegrityError, match="truncated"):
        AuditLog(JsonlAuditSink(path))
    assert "truncated" in log.check().problems[0]
    path.write_text("\n" + "not json\n")
    with pytest.raises(AuditIntegrityError, match=":2:"):
        JsonlAuditSink(path).load()


def test_anchor_detects_whole_log_rewrite(tmp_path: Path, human: Actor) -> None:
    anchors = JsonlAnchorSink(tmp_path / "anchors.jsonl")
    log_path = tmp_path / "audit.jsonl"
    log = AuditLog(JsonlAuditSink(log_path), anchor_sink=anchors, log_id="ops")
    empty = log.anchor()
    assert empty.sequence == -1 and empty.head_hash == GENESIS
    log.append(human, "approval.granted", "rec-1", {"note": "ok"})
    log.append(human, "decision.transition", "dec-1")
    anchor = log.anchor()
    assert anchor.sequence == 1 and anchor.head_hash == log.head
    assert log.check().ok and log.check().anchors_checked == 2
    assert anchors.anchors("other") == ()

    # An attacker rewrites the whole log into a fresh, internally consistent chain.
    log_path.unlink()
    forged = AuditLog(JsonlAuditSink(log_path))
    forged.append(human, "approval.granted", "rec-1", {"note": "forged"})
    forged.append(human, "decision.transition", "dec-1")
    assert forged.verify()
    report = AuditLog(JsonlAuditSink(log_path), anchor_sink=anchors, log_id="ops").check()
    assert report.chain_valid and not report.ok
    assert "rewritten" in report.problems[0]

    # Deleting entries after an anchor is also detected.
    log_path.unlink()
    shorter = AuditLog(JsonlAuditSink(log_path), anchor_sink=anchors, log_id="ops")
    assert any("removed" in p for p in shorter.check().problems)


def test_verify_against_explicit_anchors(human: Actor) -> None:
    log = AuditLog()
    log.append(human, "x", "s")
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    good = AuditAnchor(log_id="l", sequence=0, head_hash=log.head, anchored_at=now)
    bad_empty = AuditAnchor(log_id="l", sequence=-1, head_hash="1" * 64, anchored_at=now)
    assert verify_against_anchors(log.entries, [good]) == ()
    assert verify_against_anchors(log.entries, [bad_empty]) != ()
    assert log.check([good]).ok and not log.check([bad_empty]).ok
    assert log.check().anchors_checked == 0
