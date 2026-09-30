"""Temporal component resolution with explicit lineage and fail-closed gaps."""

from dataclasses import dataclass
from decimal import ROUND_HALF_EVEN

from app.domain.types import PolicyResolutionStatus, SafetyError
from app.domain.values import decimal_value
from app.policy.models import (
    EventDisposition,
    PolicyAction,
    PolicyComponent,
    PolicyContext,
    PolicyCorpus,
    PolicyEvent,
    PolicyResolution,
    Provenance,
    ResolvedComponent,
    SourceType,
)

REQUIRED_COMPONENTS = (
    "item_cap",
    "copay",
    "annual_cap",
    "rounding",
    "covered_plans",
    "required_support",
    "excluded_purposes",
    "review_threshold",
    "review_benefit",
    "primary_fields",
    "support_fields",
    "membership_required",
)


DELEGATED_COMPONENTS = {
    "item_cap",
    "covered_plans",
    "required_support",
    "primary_fields",
    "support_fields",
}
SEQUENCE_COMPONENTS = {"covered_plans", "primary_fields", "support_fields", "excluded_purposes"}


def validate_components(event: PolicyEvent) -> None:
    if event.authority not in {60, 100}:
        raise SafetyError("Unknown synthetic authority")
    for component in event.components:
        key, value = component.key, component.value
        if key not in {*REQUIRED_COMPONENTS, "delegated_authority"}:
            raise SafetyError("Unknown normative component")
        if event.authority == 60 and key not in DELEGATED_COMPONENTS:
            raise SafetyError("Component exceeds delegated authority")
        if key in SEQUENCE_COMPONENTS:
            if not isinstance(value, tuple) or not value or any(not v for v in value):
                raise SafetyError("Expected a nonempty normative requirement list")
        elif not isinstance(value, str) or not value:
            raise SafetyError("Expected a scalar normative value")
        elif key in {"item_cap", "annual_cap", "review_threshold"}:
            decimal_value(value, money=True)
        elif key == "copay" and decimal_value(value) > 1:
            raise SafetyError("Copay outside the unit interval")
        elif key == "rounding" and value != ROUND_HALF_EVEN:
            raise SafetyError("Unsupported rounding policy")
        elif key == "membership_required" and value != "true":
            raise SafetyError("Unsupported membership policy")
        elif key == "delegated_authority" and value != "60":
            raise SafetyError("Unsupported delegation")


@dataclass(frozen=True, slots=True)
class _Version:
    event: PolicyEvent
    values: tuple[PolicyComponent, ...]
    lineage: tuple[str, ...]
    provenance: tuple[Provenance, ...]


def _versions(corpus: PolicyCorpus) -> dict[str, _Version]:
    events = {e.event_id: e for e in corpus.events if e.source_type == SourceType.NORMATIVE}
    if len({e.event_id for e in corpus.events}) != len(corpus.events):
        raise SafetyError("Duplicate event ID")
    result: dict[str, _Version] = {}
    visiting: set[str] = set()

    def visit(key: str) -> _Version:
        if key in visiting or key not in events:
            raise SafetyError("Cycle or missing authoritative target")
        if key in result:
            return result[key]
        visiting.add(key)
        event = events[key]
        validate_components(event)
        if (
            event.authority <= 0
            or event.published_at > event.effective_from
            or (event.effective_to is not None and event.effective_to <= event.effective_from)
        ):
            raise SafetyError("Invalid policy dates or authority")
        values = {c.key: c for c in event.components}
        if len(values) != len(event.components):
            raise SafetyError("Duplicate component key")
        lineage: tuple[str, ...] = ()
        provenance: tuple[Provenance, ...] = (event.provenance,)
        if event.action == PolicyAction.BASE:
            if event.target or not values:
                raise SafetyError("BASE requires components and no target")
        else:
            if not event.target:
                raise SafetyError("Transformation requires a target")
            target = visit(event.target)
            old = target.event
            if (
                old.rule_key != event.rule_key
                or old.authority > event.authority
                or old.effective_from > event.effective_from
                or (old.plan is not None and old.plan != event.plan)
                or (old.benefit is not None and old.benefit != event.benefit)
            ):
                raise SafetyError("Unauthorized or incompatible transformation")
            previous = {c.key: c for c in target.values}
            lineage = (*target.lineage, event.target)
            provenance = (*target.provenance, event.provenance)
            if event.action in {PolicyAction.AMEND, PolicyAction.PARTIAL_AMEND}:
                if not values or not set(values) <= set(previous):
                    raise SafetyError("Amendment must change existing named components")
                values = {**previous, **values}
            elif event.action == PolicyAction.REPLACE:
                if set(values) != set(previous):
                    raise SafetyError("Replacement must provide the full rule scope")
            elif event.action == PolicyAction.RESTORE:
                if values and values != previous:
                    raise SafetyError("Restore must name the exact historical snapshot")
                values = previous
            elif event.action == PolicyAction.REVOKE:
                if values:
                    raise SafetyError("Revocation cannot inject values")
                values = previous
        version = _Version(event, tuple(values[k] for k in sorted(values)), lineage, provenance)
        result[key] = version
        visiting.remove(key)
        return version

    for event_id in sorted(events):
        visit(event_id)
    return result


def resolve(
    corpus: PolicyCorpus, context: PolicyContext, required: tuple[str, ...] = REQUIRED_COMPONENTS
) -> PolicyResolution:
    """ID sorting stabilizes audit output; it never chooses between conflicting rules."""
    discarded: list[EventDisposition] = []
    try:
        versions = _versions(corpus)
    except SafetyError as error:
        return PolicyResolution(
            context,
            corpus.version,
            PolicyResolutionStatus.INVALID,
            (),
            (),
            (EventDisposition("corpus", "*", str(error)),),
            required,
            (),
        )
    relevant: list[_Version] = []
    for event in sorted(corpus.events, key=lambda e: e.event_id):
        reason = ""
        if event.source_type != SourceType.NORMATIVE:
            reason = "INFORMATIONAL"
        elif event.effective_from > context.service_date:
            reason = "FUTURE"
        elif (event.plan is not None and event.plan != context.plan) or (
            event.benefit is not None and event.benefit != context.benefit
        ):
            reason = "OUTSIDE_SCOPE"
        if reason:
            discarded.append(EventDisposition(event.event_id, "*", reason))
        else:
            relevant.append(versions[event.event_id])

    def touches(version: _Version, key: str) -> bool:
        changes = (
            version.event.components
            if version.event.action in {PolicyAction.AMEND, PolicyAction.PARTIAL_AMEND}
            else version.values
        )
        return any(c.key == key for c in changes)

    resolved: list[ResolvedComponent] = []
    missing: list[str] = []
    conflicts: list[str] = []
    transformations: list[EventDisposition] = []
    for key in sorted(set(required)):
        candidates: list[_Version] = []
        for candidate in relevant:
            if not touches(candidate, key):
                continue
            event = candidate.event
            suppressors = [
                other
                for other in relevant
                if touches(other, key)
                and (
                    event.event_id in other.lineage
                    or (
                        other.event.action == PolicyAction.RESTORE
                        and event.effective_from < other.event.effective_from
                        and other.event.target in (*candidate.lineage, event.event_id)
                    )
                )
            ]
            if suppressors:
                discarded.append(EventDisposition(event.event_id, key, "SHADOWED"))
            elif event.effective_to is not None and context.service_date >= event.effective_to:
                discarded.append(EventDisposition(event.event_id, key, "EXPIRED"))
            else:
                candidates.append(candidate)
        if not candidates:
            missing.append(key)
            continue

        def rank(v: _Version) -> tuple[int, int]:
            return (
                v.event.authority,
                int(v.event.plan is not None) + int(v.event.benefit is not None),
            )

        best = max(rank(v) for v in candidates)
        winners = [v for v in candidates if rank(v) == best]
        for candidate in candidates:
            if candidate not in winners:
                discarded.append(
                    EventDisposition(candidate.event.event_id, key, "LOWER_PRECEDENCE")
                )
        if len(winners) != 1:
            conflicts.append(key)
            discarded.extend(EventDisposition(v.event.event_id, key, "CONFLICT") for v in winners)
            continue
        winner = winners[0]
        if winner.event.action == PolicyAction.REVOKE:
            missing.append(key)
            discarded.append(EventDisposition(winner.event.event_id, key, "REVOKED_GAP"))
            continue
        value = next(c.value for c in winner.values if c.key == key)
        resolved.append(ResolvedComponent(key, value, winner.event.event_id, winner.provenance))
        transformations.extend(
            EventDisposition(v.event_id, key, versions[v.event_id].event.action.value)
            for v in winner.provenance
        )
    status = (
        PolicyResolutionStatus.CONFLICT
        if conflicts
        else PolicyResolutionStatus.INCOMPLETE
        if missing
        else PolicyResolutionStatus.COMPLETE
    )
    return PolicyResolution(
        context,
        corpus.version,
        status,
        tuple(resolved),
        tuple(transformations),
        tuple(discarded),
        tuple(missing),
        tuple(conflicts),
    )
