from dataclasses import replace
from datetime import date

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from app.domain.types import PolicyResolutionStatus
from app.policy.models import PolicyAction, PolicyComponent, PolicyContext, PolicyCorpus
from app.policy.resolver import resolve


@pytest.mark.parametrize("when,cap", [("2032-05-08", "137.25"), ("2032-05-09", "163.85")])
def test_base_and_amendment(corpus: PolicyCorpus, when: str, cap: str) -> None:
    result = resolve(corpus, PolicyContext(date.fromisoformat(when), "Sprout", "CF-LEARN"))
    assert result.status == PolicyResolutionStatus.COMPLETE
    assert result.text("item_cap") == cap
    assert result.text("copay") == "0.13"
    assert result.text("annual_cap") == "1743.85"
    assert all(c.provenance for c in result.components)


@pytest.mark.parametrize(
    "when,share,support,status",
    [
        ("2032-07-22", "0.07", "tool_use_statement", PolicyResolutionStatus.COMPLETE),
        ("2032-07-23", "0.047", "tool_use_statement", PolicyResolutionStatus.COMPLETE),
        ("2032-09-11", "0.047", "tool_completion_certificate", PolicyResolutionStatus.COMPLETE),
        ("2032-10-19", "0.047", None, PolicyResolutionStatus.INCOMPLETE),
        ("2032-11-26", "0.047", None, PolicyResolutionStatus.INCOMPLETE),
        ("2032-11-27", "0.047", "tool_use_statement", PolicyResolutionStatus.COMPLETE),
    ],
)
def test_partial_replace_revoke_restore(
    corpus: PolicyCorpus, when: str, share: str, support: str | None, status: PolicyResolutionStatus
) -> None:
    result = resolve(corpus, PolicyContext(date.fromisoformat(when), "Canopy", "CF-TOOL"))
    assert result.status == status
    assert result.text("copay") == share
    assert result.text("item_cap") == "286.35"
    assert result.text("annual_cap") == "2967.45"
    if support:
        assert result.text("required_support") == support
    else:
        assert "required_support" in result.missing
    assert any(d.reason == "INFORMATIONAL" for d in result.discarded)


def test_before_policy_start_and_context_isolation(corpus: PolicyCorpus) -> None:
    assert (
        resolve(corpus, PolicyContext(date(2032, 2, 16), "Sprout", "CF-LEARN")).status
        == PolicyResolutionStatus.INCOMPLETE
    )
    result = resolve(corpus, PolicyContext(date(2032, 8, 7), "Sprout", "CF-TOOL"))
    assert result.text("copay") == "0.13"


def test_unrelated_later_higher_id_cannot_win_conflict(corpus: PolicyCorpus) -> None:
    base = next(e for e in corpus.events if e.event_id == "CF-E-LEARN")
    conflict = replace(
        base,
        provenance=replace(base.provenance, event_id="ZZZ-NOT-A-TIMESTAMP"),
        effective_from=date(2032, 3, 1),
        components=(PolicyComponent("item_cap", "163.85"),),
    )
    result = resolve(
        replace(corpus, events=(*corpus.events, conflict)),
        PolicyContext(date(2032, 4, 7), "Sprout", "CF-LEARN"),
    )
    assert result.status == PolicyResolutionStatus.CONFLICT
    assert "item_cap" in result.conflicts


@pytest.mark.parametrize(
    "fault",
    [
        "missing_target",
        "cycle",
        "authority",
        "date",
        "incomplete_replace",
        "duplicate_id",
        "changed_restore",
    ],
)
def test_invalid_corpus_fails_closed(corpus: PolicyCorpus, fault: str) -> None:
    event = next(e for e in corpus.events if e.event_id == "CF-E-LEARN-UP")
    if fault == "missing_target":
        event = replace(event, target="MISSING")
    elif fault == "cycle":
        event = replace(event, target=event.event_id)
    elif fault == "authority":
        event = replace(event, authority=1)
    elif fault == "date":
        event = replace(event, published_at=date(2033, 1, 1))
    elif fault == "incomplete_replace":
        event = replace(event, action=PolicyAction.REPLACE)
    elif fault == "changed_restore":
        event = replace(event, action=PolicyAction.RESTORE)
    events = tuple(event if e.event_id == event.event_id else e for e in corpus.events)
    if fault == "duplicate_id":
        events += (event,)
    result = resolve(
        replace(corpus, events=events), PolicyContext(date(2032, 6, 1), "Sprout", "CF-LEARN")
    )
    assert result.status == PolicyResolutionStatus.INVALID


def test_full_amendment_and_half_open_end(corpus: PolicyCorpus) -> None:
    event = next(e for e in corpus.events if e.event_id == "CF-E-LEARN-UP")
    updated = replace(
        event,
        components=(
            PolicyComponent("item_cap", "163.85"),
            PolicyComponent("covered_plans", ("Sprout", "Canopy")),
        ),
        effective_to=date(2032, 6, 1),
    )
    modified = replace(corpus, events=tuple(updated if e == event else e for e in corpus.events))
    before = resolve(modified, PolicyContext(date(2032, 5, 31), "Sprout", "CF-LEARN"))
    after = resolve(modified, PolicyContext(date(2032, 6, 1), "Sprout", "CF-LEARN"))
    assert before.status == PolicyResolutionStatus.COMPLETE
    assert (
        after.status == PolicyResolutionStatus.INCOMPLETE
    )  # No implicit resurrection after expiry.
    assert any(d.reason == "EXPIRED" for d in after.discarded)


def test_independent_partial_components_do_not_overwrite_each_other(corpus: PolicyCorpus) -> None:
    event = next(e for e in corpus.events if e.event_id == "CF-E-LEARN-UP")
    independent = replace(
        event,
        provenance=replace(event.provenance, event_id="CF-TEST-PLANS"),
        action=PolicyAction.PARTIAL_AMEND,
        components=(PolicyComponent("covered_plans", ("Canopy",)),),
    )
    result = resolve(
        replace(corpus, events=(*corpus.events, independent)),
        PolicyContext(date(2032, 6, 1), "Canopy", "CF-LEARN"),
    )
    assert result.status == PolicyResolutionStatus.COMPLETE
    assert result.text("item_cap") == "163.85"
    assert result.items("covered_plans") == ("Canopy",)


# Functional properties, not timing benchmarks; coverage/host load changes execution time.
@settings(deadline=None, derandomize=True)
@given(st.permutations(tuple(range(5))))
def test_rule_order_is_not_precedence(order: tuple[int, ...]) -> None:
    from app.policy.fixtures import load_corpus
    from tests.conftest import ROOT

    corpus = load_corpus(ROOT / "policies/normalized.json")
    events = tuple(corpus.events[i] for i in order) + corpus.events[5:]
    context = PolicyContext(date(2032, 11, 27), "Canopy", "CF-TOOL")
    assert resolve(replace(corpus, events=events), context) == resolve(corpus, context)
