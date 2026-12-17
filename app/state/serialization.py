"""Explicit allowlisted, versioned tagged JSON. No dynamic imports or pickle.

Tags preserve Decimal/date/enum/tuple distinctions used by P2 fingerprints.
Only the trusted repository reconstructs receipt identity after integrity checks.
"""

import json
from dataclasses import fields, is_dataclass, replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from enum import Enum
from functools import lru_cache
from typing import TypeVar, cast

from pydantic import TypeAdapter

from app.calculation.engine import CalculationInput, CalculationTrace
from app.domain import context as c
from app.domain import receipts as r
from app.domain import types as t
from app.domain.failures import CorruptRecord
from app.domain.values import fingerprint
from app.policy import models as p
from app.state.models import Checkpoint, ClaimState, InvalidationSet
from app.state.repository import Database

RECORDS = (
    Database,
    ClaimState,
    Checkpoint,
    InvalidationSet,
    c.ClaimScope,
    c.DependencyVersion,
    c.MemberContext,
    c.EvidenceField,
    c.DocumentEvidence,
    c.HistoryEntry,
    c.ClaimHistory,
    c.CandidateFact,
    c.VerifiedFact,
    r.ReceiptHeader,
    r.FactValidationReceipt,
    r.DocumentVerificationReceipt,
    r.PolicyResolutionReceipt,
    r.VerificationReceipt,
    r.CalculationReceipt,
    r.DecisionAuthorization,
    r.FinalDecision,
    CalculationInput,
    CalculationTrace,
    p.Provenance,
    p.PolicyComponent,
    p.PolicyEvent,
    p.PolicyCorpus,
    p.PolicyContext,
    p.ResolvedComponent,
    p.EventDisposition,
    p.PolicyResolution,
)
ENUMS = (
    t.AuthorizationStatus,
    t.CalculationStatus,
    t.DecisionReadiness,
    t.DecisionStatus,
    t.FactField,
    t.FactStatus,
    t.IdentityStatus,
    t.VerificationStatus,
    t.PolicyResolutionStatus,
    t.DecisionOutcome,
    t.EligibilityVerdict,
    t.ReasonCode,
    p.PolicyAction,
    p.SourceType,
)
ISSUERS = {
    r.FactValidationReceipt: "fact-validator/v1",
    r.DocumentVerificationReceipt: "document-validator/v1",
    r.PolicyResolutionReceipt: "policy-resolver/v1",
    r.VerificationReceipt: "assessor/v1",
    r.CalculationReceipt: "calculator/v1",
    r.DecisionAuthorization: "decision-gate/v1",
    r.FinalDecision: "decision-writer/v1",
}
ReceiptType = TypeVar("ReceiptType", bound=r.Receipt)


def encode(value: object) -> object:
    if isinstance(value, Enum) and type(value) in ENUMS:
        return {"enum": type(value).__name__, "value": value.value}
    if value is None or type(value) in (str, int, bool):
        return value
    if isinstance(value, (date, datetime, Decimal)):
        return {"scalar": type(value).__name__, "value": str(value)}
    if isinstance(value, tuple):
        return {"tuple": [encode(x) for x in value]}
    if isinstance(value, dict):
        pairs = [[encode(k), encode(v)] for k, v in value.items()]
        return {"map": sorted(pairs, key=lambda row: json.dumps(row[0], sort_keys=True))}
    if is_dataclass(value) and not isinstance(value, type) and type(value) in RECORDS:
        return {
            "record": type(value).__name__,
            "fields": {f.name: encode(getattr(value, f.name)) for f in fields(value)},
        }
    raise CorruptRecord()


@lru_cache
def _adapter(record: type[object]) -> TypeAdapter[object]:
    return TypeAdapter(record)


def decode(value: object) -> object:
    if value is None or type(value) in (str, int, bool):
        return value
    if not isinstance(value, dict):
        raise CorruptRecord()
    if set(value) == {"scalar", "value"} and isinstance(value["value"], str):
        tag, data = value["scalar"], value["value"]
        if tag == "date":
            return date.fromisoformat(data)
        if tag == "datetime":
            return datetime.fromisoformat(data)
        if tag == "Decimal":
            number = Decimal(data)
            if not number.is_finite():
                raise CorruptRecord()
            return number
    if set(value) == {"enum", "value"}:
        for enum in ENUMS:
            if value["enum"] == enum.__name__:
                return enum(value["value"])
    if set(value) == {"tuple"} and isinstance(value["tuple"], list):
        return tuple(decode(x) for x in value["tuple"])
    if set(value) == {"map"} and isinstance(value["map"], list):
        mapping: dict[object, object] = {}
        for row in value["map"]:
            if not isinstance(row, list) or len(row) != 2:
                raise CorruptRecord()
            key = decode(row[0])
            if key in mapping:
                raise CorruptRecord()
            mapping[key] = decode(row[1])
        return mapping
    if set(value) == {"record", "fields"} and isinstance(value["fields"], dict):
        for record in RECORDS:
            if value["record"] == record.__name__:
                if set(value["fields"]) != {f.name for f in fields(record)}:
                    raise CorruptRecord()
                return _adapter(record).validate_python(
                    {k: decode(v) for k, v in value["fields"].items()}
                )
    raise CorruptRecord()


def dumps(database: Database) -> str:
    return json.dumps(
        {"schema": "domain-snapshot/v1", "data": encode(database)},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True,
        allow_nan=False,
    )


def _unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise CorruptRecord()
    return result


def loads(payload: str, *, previous: Database | None = None) -> Database:
    try:
        envelope = json.loads(payload, object_pairs_hook=_unique_fields)
        if (
            not isinstance(envelope, dict)
            or set(envelope) != {"schema", "data"}
            or envelope["schema"] != "domain-snapshot/v1"
        ):
            raise CorruptRecord()
        obj = decode(envelope["data"])
        # Pydantic constructs dataclasses from mappings. Require an exact tagged
        # round trip to reject coercion, field dropping and union type changes.
        if not isinstance(obj, Database) or json.dumps(encode(obj), sort_keys=True) != json.dumps(
            envelope["data"], sort_keys=True
        ):
            raise CorruptRecord()
        return _intern(obj, previous)
    except (ValueError, TypeError, KeyError, InvalidOperation, RecursionError) as error:
        raise CorruptRecord() from error


def _stored(
    receipt: ReceiptType | None, receipts: dict[str, r.Receipt], scope: c.ClaimScope
) -> ReceiptType | None:
    if receipt is None:
        return None
    stored = receipts.get(receipt.header.receipt_id)
    if stored is None or stored != receipt or stored.header.scope != scope:
        raise CorruptRecord()
    return cast(ReceiptType, stored)


def _intern(database: Database, previous: Database | None) -> Database:
    receipts = dict(database.receipts)
    for key, receipt in database.receipts.items():
        h = receipt.header
        if (
            key != h.receipt_id
            or h.issuer != ISSUERS[type(receipt)]
            or h.fingerprint != fingerprint((h.scope, h.based_on_revision, h.dependencies))
            or h.scope.claim_id not in database.claims
            or database.claims[h.scope.claim_id].scope != h.scope
        ):
            raise CorruptRecord()
        if previous is not None and key in previous.receipts:
            if previous.receipts[key] != receipt:
                raise CorruptRecord()
            receipts[key] = previous.receipts[key]
    for key, status in database.authorization_status.items():
        if not isinstance(receipts.get(key), r.DecisionAuthorization):
            raise CorruptRecord()
        if status == t.AuthorizationStatus.ISSUED and not any(
            s.authorization == receipts[key] for s in database.claims.values()
        ):
            raise CorruptRecord()
    for key, point in database.checkpoints.items():
        state = database.claims.get(point.scope.claim_id)
        if key != point.checkpoint_id or state is None or state.scope != point.scope:
            raise CorruptRecord()
    for history_key, history in database.histories.items():
        if history_key != (history.member_id, history.year):
            raise CorruptRecord()
    claims = {}
    for key, state in database.claims.items():
        if key != state.scope.claim_id or state.evidence_revision < 0 or state.workflow_version < 0:
            raise CorruptRecord()
        current = replace(
            state,
            policy=_stored(state.policy, receipts, state.scope),
            document_verification=_stored(state.document_verification, receipts, state.scope),
            verification=_stored(state.verification, receipts, state.scope),
            calculation=_stored(state.calculation, receipts, state.scope),
            authorization=_stored(state.authorization, receipts, state.scope),
            decision=_stored(state.decision, receipts, state.scope),
        )
        for fact in current.facts:
            proof = receipts.get(fact.validation_receipt_id)
            if (
                not isinstance(proof, r.FactValidationReceipt)
                or proof.header.scope != state.scope
                or proof.header.dependencies != fact.dependencies
                or proof.header.based_on_revision != fact.based_on_revision
                or proof.field != fact.field
                or proof.resulting_value != fact.value
                or proof.evidence_document != fact.document_id
            ):
                raise CorruptRecord()
        if current.authorization is not None:
            permit_status = database.authorization_status.get(
                current.authorization.header.receipt_id
            )
            if permit_status not in {t.AuthorizationStatus.ISSUED, t.AuthorizationStatus.CONSUMED}:
                raise CorruptRecord()
        if current.decision is not None:
            decision = current.decision
            if (
                database.authorization_status.get(decision.authorization_id)
                != t.AuthorizationStatus.CONSUMED
                or database.decision_statuses.get(decision.header.receipt_id)
                != t.DecisionStatus.CURRENT
                or current.authorization is None
                or current.authorization.header.receipt_id != decision.authorization_id
                or (decision.outcome, decision.amount, decision.currency)
                != (
                    current.authorization.outcome,
                    current.authorization.amount,
                    current.authorization.currency,
                )
            ):
                raise CorruptRecord()
        claims[key] = current
    return replace(database, receipts=receipts, claims=claims)
