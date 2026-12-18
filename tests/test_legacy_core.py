"""Tests for the deprecated 0.1.0 prototype API (kept for compatibility)."""

import pytest

from orgx import (
    Assumption,
    DecisionEngine,
    EvidenceItem,
    EvidenceRegistry,
    Organisation,
)


def test_builds_traceable_decision_record() -> None:
    org = Organisation(
        name="Operations",
        objective="Improve service reliability",
        constraints=["Do not compromise safety"],
    )
    evidence = EvidenceRegistry()
    evidence.add(
        EvidenceItem(
            evidence_id="ev-1",
            source="demo.csv",
            description="Illustrative data",
            evidence_type="dataset",
        )
    )

    result = DecisionEngine(org).analyse(
        problem="How can reliability improve?",
        evidence=evidence,
        options=["Option A", "Option B"],
        assumptions=[Assumption("Demand remains within the observed range", confidence=0.7)],
    )

    assert result.organisation == "Operations"
    assert result.evidence_ids == ["ev-1"]
    assert result.recommendations == []
    assert result.status == "draft"
    assert "Human review" in " ".join(result.limitations)


def test_rejects_duplicate_evidence_ids() -> None:
    registry = EvidenceRegistry()
    item = EvidenceItem("ev-1", "source", "description", "dataset")
    registry.add(item)
    with pytest.raises(ValueError):
        registry.add(item)


def test_rejects_invalid_confidence() -> None:
    with pytest.raises(ValueError):
        Assumption("Unverified assumption", confidence=1.5)


def test_requires_options() -> None:
    org = Organisation("Org", "Objective")
    with pytest.raises(ValueError):
        DecisionEngine(org).analyse("Problem", EvidenceRegistry(), [])
