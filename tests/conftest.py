"""Independent synthetic fixtures for deterministic tests; no model or network."""

from datetime import UTC, date, datetime
from itertools import count
from pathlib import Path

import pytest

from app.documents.contracts import CandidateInput, DocumentInput, FieldInput, MemberInput
from app.domain.context import ClaimHistory, ClaimScope
from app.domain.types import FactField
from app.policy.fixtures import load_corpus
from app.policy.models import PolicyCorpus
from app.runtime.core import ClaimCore
from app.state.repository import Repository

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def corpus() -> PolicyCorpus:
    return load_corpus(ROOT / "policies/normalized.json")


@pytest.fixture
def core(corpus: PolicyCorpus) -> ClaimCore:
    sequence = count()
    return ClaimCore(
        Repository(
            corpus,
            clock=lambda: datetime(2032, 4, 8, tzinfo=UTC),
            ids=lambda: f"CF-RECEIPT-{next(sequence)}",
        )
    )


@pytest.fixture
def scope() -> ClaimScope:
    return ClaimScope("synthetic-owner", "synthetic-session", "CF-CLAIM-VEXA", "CF-MEMBER-VEXA")


def document(
    scope: ClaimScope,
    *,
    amount: str = "129.65",
    when: str = "2032-04-07",
    benefit: str = "CF-LEARN",
    purpose: str = "personal_workshop",
    version: str = "v1",
) -> DocumentInput:
    return DocumentInput(
        document_id="CF-DOC-" + scope.claim_id,
        version=version,
        member_id=scope.member_id,
        member_name="Synthetic Member Vexa",
        receipt_id="receipt-" + scope.claim_id,
        service_event_id="event-" + scope.claim_id,
        provider_id="CF-VENDOR-ORBIT",
        issue_date=date.fromisoformat(when),
        kind="PRIMARY_RECEIPT",
        fields=(
            FieldInput(field=FactField.AMOUNT_PAID, text=amount),
            FieldInput(field=FactField.SERVICE_DATE, text=when),
            FieldInput(field=FactField.BENEFIT_CODE, text=benefit),
            FieldInput(field=FactField.PURPOSE, text=purpose),
        ),
    )


def prepare(
    core: ClaimCore,
    scope: ClaimScope,
    *,
    plan: str = "Sprout",
    amount: str = "129.65",
    when: str = "2032-04-07",
    benefit: str = "CF-LEARN",
    purpose: str = "personal_workshop",
    support: bool = True,
    history: bool = True,
    active_to: date | None = None,
) -> None:
    repo = core.repository
    repo.create(scope)
    core.set_member(
        scope,
        MemberInput(
            member_id=scope.member_id,
            name="Synthetic Member Vexa",
            plan=plan,
            active_from=date(2032, 2, 17),
            active_to=active_to,
            version="member-v1",
        ),
        repo.read(scope).evidence_revision,
    )
    primary = document(scope, amount=amount, when=when, benefit=benefit, purpose=purpose)
    core.attach(scope, primary, repo.read(scope).evidence_revision, primary=True)
    if support:
        kind = {
            "CF-LEARN": "attendance_record",
            "CF-TOOL": "tool_use_statement",
            "CF-ADAPT": "adaptation_note",
        }[benefit]
        data = DocumentInput(
            document_id="support-" + scope.claim_id,
            version="v1",
            member_id=scope.member_id,
            member_name="Synthetic Member Vexa",
            receipt_id=primary.receipt_id,
            service_event_id=primary.service_event_id,
            provider_id="CF-VENDOR-ORBIT",
            issue_date=primary.issue_date,
            kind=kind,
        )
        core.attach(scope, data, repo.read(scope).evidence_revision)
    for item in primary.fields:
        candidate = core.propose(
            scope,
            CandidateInput(
                candidate_id=f"candidate-{scope.claim_id}-{item.field}",
                field=item.field,
                raw_value=item.text,
                document_id=primary.document_id,
                document_version=primary.version,
                page=item.page,
            ),
        )
        core.promote(scope, candidate.candidate_id, repo.read(scope).evidence_revision)
    if history:
        repo.update_history(
            ClaimHistory(scope.member_id, date.fromisoformat(when).year, "history-v1", (), True)
        )


def ready(core: ClaimCore, scope: ClaimScope) -> None:
    core.assessment.resolve_policy(scope)
    core.assessment.assess(scope)
    core.assessment.calculate(scope)
