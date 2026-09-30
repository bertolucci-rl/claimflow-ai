from dataclasses import replace

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.domain.context import ClaimScope
from app.domain.types import FactField, StaleArtifact, UntrustedArtifact
from app.runtime.core import ClaimCore
from app.state.repository import Database, Repository
from tests.conftest import ROOT, prepare, ready


def test_i20_dependency_specific_facts_and_conservative_derived_invalidation(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    ready(core, scope)
    before = core.repository.read(scope)
    after = core.challenge(scope, FactField.AMOUNT_PAID, before.evidence_revision)
    assert {f.field for f in after.facts} == set(FactField) - {FactField.AMOUNT_PAID}
    assert all(f in before.facts for f in after.facts)
    assert after.verification is None and after.calculation is None
    assert after.last_invalidation is not None
    assert after.last_invalidation.next_revision == before.evidence_revision + 1
    assert len(after.last_invalidation.stale_fact_ids) == 1
    assert before.verification is not None
    with pytest.raises(StaleArtifact):
        core.repository.check(before.verification, after)


def test_explanation_does_not_self_invalidate(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    ready(core, scope)
    before = core.repository.read(scope)
    after = core.record_turn(scope)
    assert before.evidence_revision == after.evidence_revision
    assert before.calculation is after.calculation
    assert after.workflow_version == before.workflow_version + 1


def test_i20_failure_before_atomic_publication_changes_nothing(
    core: ClaimCore, scope: ClaimScope, monkeypatch: pytest.MonkeyPatch
) -> None:
    prepare(core, scope)
    ready(core, scope)
    core.gate.authorize(scope)
    before = core.repository._db

    def fail(_database: Database) -> None:
        raise RuntimeError("Injected transaction failure")

    monkeypatch.setattr(core.repository, "_publish", fail)
    with pytest.raises(RuntimeError, match="Injected"):
        core.challenge(scope, FactField.AMOUNT_PAID, core.repository.read(scope).evidence_revision)
    assert core.repository._db is before


def test_checkpoint_revalidation_and_no_rewind(core: ClaimCore, scope: ClaimScope) -> None:
    prepare(core, scope)
    point = core.repository.checkpoint(scope)
    core.record_turn(scope)
    assert core.repository.resume(scope, point).conversation_turns == 1
    with pytest.raises(UntrustedArtifact):
        core.repository.resume(scope, replace(point, fingerprint="fake"))
    core.challenge(scope, FactField.PURPOSE, core.repository.read(scope).evidence_revision)
    with pytest.raises(StaleArtifact):
        core.repository.resume(scope, point)


def test_dependency_head_drift_detected_without_notification(
    core: ClaimCore, scope: ClaimScope
) -> None:
    prepare(core, scope)
    ready(core, scope)
    auth = core.gate.authorize(scope)
    point = core.repository.checkpoint(scope)
    # Fault injection simulates an external head change without the normal invalidation transaction.
    repo = core.repository
    repo._publish(replace(repo._db, corpus=replace(repo._db.corpus, version="missed-notification")))
    with pytest.raises(StaleArtifact):
        core.writer.write(scope, auth)
    with pytest.raises(StaleArtifact):
        repo.resume(scope, point)


# Functional properties, not timing benchmarks; coverage/host load changes execution time.
@settings(deadline=None, derandomize=True)
@given(st.lists(st.sampled_from(["explain", "amount", "purpose"]), min_size=1, max_size=18))
def test_property_revision_and_authorization_sequences(actions: list[str]) -> None:
    from app.policy.fixtures import load_corpus

    scope = ClaimScope("owner", "session", "claim", "CF-MEMBER-VEXA")
    core = ClaimCore(Repository(load_corpus(ROOT / "policies/normalized.json")))
    prepare(core, scope)
    ready(core, scope)
    auth = core.gate.authorize(scope)
    starting = core.repository.read(scope).evidence_revision
    changed: set[FactField] = set()
    for action in actions:
        if action == "explain":
            core.record_turn(scope)
        else:
            field = FactField.AMOUNT_PAID if action == "amount" else FactField.PURPOSE
            core.challenge(scope, field, core.repository.read(scope).evidence_revision)
            changed.add(field)
        assert core.repository.read(scope).evidence_revision == starting + len(changed)
        if changed:
            with pytest.raises(StaleArtifact):
                core.writer.write(scope, auth)


def test_writer_atomic_failure_has_no_reservation_or_consumption(
    core: ClaimCore, scope: ClaimScope, monkeypatch: pytest.MonkeyPatch
) -> None:
    prepare(core, scope)
    ready(core, scope)
    auth = core.gate.authorize(scope)
    before = core.repository._db

    def fail(_database: Database) -> None:
        raise RuntimeError("writer commit failed")

    monkeypatch.setattr(core.repository, "_publish", fail)
    with pytest.raises(RuntimeError):
        core.writer.write(scope, auth)
    assert core.repository._db is before
