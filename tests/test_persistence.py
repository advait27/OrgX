from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from orgx.domain import DecisionObject
from orgx.examples.checkout_latency import build_example
from orgx.persistence import (
    DEFAULT_MIGRATIONS,
    DecisionNotFoundError,
    DecisionStore,
    InMemoryDecisionStore,
    JsonFileDecisionStore,
    MigrationError,
    MigrationRegistry,
    RevisionConflictError,
    StoreError,
)


def _bump(d: DecisionObject, **changes: Any) -> DecisionObject:
    return DecisionObject.model_validate({**d.model_dump(), "revision": d.revision + 1, **changes})


@pytest.fixture(params=["memory", "json"])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> DecisionStore:
    if request.param == "memory":
        return InMemoryDecisionStore()
    return JsonFileDecisionStore(tmp_path / "store")


def test_stores_satisfy_protocol(store: DecisionStore) -> None:
    assert isinstance(store, DecisionStore)


def test_round_trip_latest_and_specific_revision(
    store: DecisionStore, base_decision: DecisionObject
) -> None:
    r2 = _bump(base_decision)
    store.save(base_decision)
    store.save(r2)
    assert store.revisions("dec-1") == (1, 2)
    assert store.decision_ids() == ("dec-1",)
    assert store.load("dec-1") == r2
    assert store.load("dec-1", 1) == base_decision


def test_round_trip_full_example(store: DecisionStore) -> None:
    decision = build_example()
    store.save(decision)
    assert store.load(decision.decision_id) == decision


def test_identical_resave_is_noop(store: DecisionStore, base_decision: DecisionObject) -> None:
    store.save(base_decision)
    store.save(base_decision)
    assert store.revisions("dec-1") == (1,)


def test_changed_content_under_same_revision_conflicts(
    store: DecisionStore, base_decision: DecisionObject
) -> None:
    store.save(base_decision)
    changed = DecisionObject.model_validate(
        {**base_decision.model_dump(), "problem": {"statement": "X", "decision_question": "Y"}}
    )
    with pytest.raises(RevisionConflictError, match="immutable"):
        store.save(changed)


def test_older_revision_than_latest_conflicts(
    store: DecisionStore, base_decision: DecisionObject
) -> None:
    store.save(_bump(_bump(base_decision)))
    with pytest.raises(RevisionConflictError, match="older"):
        store.save(_bump(base_decision))


def test_missing_decision_and_revision(store: DecisionStore, base_decision: DecisionObject) -> None:
    assert store.revisions("nope") == ()
    with pytest.raises(DecisionNotFoundError):
        store.load("nope")
    store.save(base_decision)
    with pytest.raises(KeyError):  # DecisionNotFoundError is also a KeyError
        store.load("dec-1", 7)


def test_json_layout_and_identifier_encoding(tmp_path: Path, base_decision: DecisionObject) -> None:
    store = JsonFileDecisionStore(tmp_path)
    decision = DecisionObject.model_validate(
        {**base_decision.model_dump(), "decision_id": "org:dec-1"}
    )
    store.save(decision)
    path = tmp_path / "org%3Adec-1" / "00000001.json"
    assert path.is_file()
    assert json.loads(path.read_text())["decision_id"] == "org:dec-1"
    assert store.decision_ids() == ("org:dec-1",)
    assert not list(path.parent.glob(".tmp-*"))
    # Stray files and empty directories are ignored.
    (path.parent / "notes.txt").write_text("x")
    (tmp_path / "empty").mkdir()
    assert store.revisions("org:dec-1") == (1,)
    assert store.decision_ids() == ("org:dec-1",)


def test_json_store_on_missing_root(tmp_path: Path) -> None:
    assert JsonFileDecisionStore(tmp_path / "absent").decision_ids() == ()


def test_json_store_detects_misfiled_record(tmp_path: Path, base_decision: DecisionObject) -> None:
    store = JsonFileDecisionStore(tmp_path)
    store.save(base_decision)
    src = tmp_path / "dec-1" / "00000001.json"
    (tmp_path / "dec-1" / "00000005.json").write_text(src.read_text())
    with pytest.raises(StoreError, match="contains"):
        store.load("dec-1", 5)


def test_json_store_rejects_non_object(tmp_path: Path, base_decision: DecisionObject) -> None:
    store = JsonFileDecisionStore(tmp_path)
    store.save(base_decision)
    (tmp_path / "dec-1" / "00000001.json").write_text("[]")
    with pytest.raises(StoreError, match="not an object"):
        store.load("dec-1")


def test_json_store_cleans_up_temp_file_on_failure(
    tmp_path: Path, base_decision: DecisionObject, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = JsonFileDecisionStore(tmp_path)

    def boom(*_: object) -> None:
        raise OSError("disk full")

    monkeypatch.setattr("orgx.persistence.store.os.replace", boom)
    with pytest.raises(OSError, match="disk full"):
        store.save(base_decision)
    assert not list((tmp_path / "dec-1").iterdir())


# ----------------------------------------------------------------- migrations
def test_default_registry_is_identity_for_current_version(
    base_decision: DecisionObject,
) -> None:
    payload = base_decision.model_dump(mode="json")
    assert DEFAULT_MIGRATIONS.migrate(payload) == payload
    assert DEFAULT_MIGRATIONS.path("0.2.0") == ["0.2.0"]


def test_migration_chain_applies_on_load(tmp_path: Path, base_decision: DecisionObject) -> None:
    registry = MigrationRegistry()

    @registry.register("0.0.1", "0.1.9")
    def _rename(payload: dict[str, Any]) -> dict[str, Any]:
        payload["problem"] = payload.pop("old_problem")
        return payload

    @registry.register("0.1.9", "0.2.0")
    def _noop(payload: dict[str, Any]) -> dict[str, Any]:
        return payload

    old = base_decision.model_dump(mode="json")
    old["old_problem"] = old.pop("problem")
    old["schema_version"] = "0.0.1"
    original = json.loads(json.dumps(old))
    assert registry.path("0.0.1") == ["0.0.1", "0.1.9", "0.2.0"]
    migrated = registry.migrate(old)
    assert migrated["schema_version"] == "0.2.0"
    assert old == original, "input payload must not be mutated"

    folder = tmp_path / "dec-1"
    folder.mkdir()
    (folder / "00000001.json").write_text(json.dumps(old))
    assert JsonFileDecisionStore(tmp_path, registry).load("dec-1") == base_decision
    with pytest.raises(MigrationError, match="No migration path"):
        JsonFileDecisionStore(tmp_path).load("dec-1")


def test_migration_errors() -> None:
    registry = MigrationRegistry()
    with pytest.raises(MigrationError, match="schema_version"):
        registry.migrate({})
    with pytest.raises(ValueError, match="change"):
        registry.register("1", "1")

    registry.register("a", "b")(lambda p: p)
    registry.register("b", "a")(lambda p: p)
    with pytest.raises(ValueError, match="already registered"):
        registry.register("a", "c")
    with pytest.raises(MigrationError, match="cycle"):
        registry.path("a", "z")

    bad = MigrationRegistry()
    bad.register("x", "0.2.0")(lambda p: [])  # type: ignore[arg-type,return-value]
    with pytest.raises(MigrationError, match="did not return"):
        bad.migrate({"schema_version": "x"})
