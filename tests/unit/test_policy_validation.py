from dataclasses import replace
from datetime import date

import pytest

from app.domain.types import PolicyResolutionStatus
from app.policy.models import PolicyComponent, PolicyContext, PolicyCorpus
from app.policy.resolver import resolve


@pytest.mark.parametrize(
    "component",
    [
        PolicyComponent("annual_cap", "1743.85"),
        PolicyComponent("rounding", "ROUND_HALF_EVEN"),
        PolicyComponent("copay", "0.13"),
    ],
)
def test_delegated_authority_cannot_establish_financial_rules(
    corpus: PolicyCorpus, component: PolicyComponent
) -> None:
    event = next(e for e in corpus.events if e.event_id == "CF-E-LEARN")
    events = tuple(replace(e, components=(component,)) if e == event else e for e in corpus.events)
    assert (
        resolve(
            replace(corpus, events=events), PolicyContext(date(2032, 4, 7), "Sprout", "CF-LEARN")
        ).status
        == PolicyResolutionStatus.INVALID
    )


@pytest.mark.parametrize(
    "component",
    [
        PolicyComponent("copay", "NaN"),
        PolicyComponent("copay", "1.01"),
        PolicyComponent("annual_cap", "-1.00"),
        PolicyComponent("rounding", "ROUND_UP"),
        PolicyComponent("covered_plans", "Canopy"),
        PolicyComponent("unknown_rule", "true"),
        PolicyComponent("membership_required", "false"),
    ],
)
def test_malformed_normative_component_is_not_authoritative(
    corpus: PolicyCorpus, component: PolicyComponent
) -> None:
    event = next(e for e in corpus.events if e.event_id == "CF-E-CHARTER-SPROUT")
    events = tuple(replace(e, components=(component,)) if e == event else e for e in corpus.events)
    assert (
        resolve(
            replace(corpus, events=events), PolicyContext(date(2032, 4, 7), "Sprout", "CF-LEARN")
        ).status
        == PolicyResolutionStatus.INVALID
    )
