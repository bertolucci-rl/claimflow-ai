"""Trusted composition root for P2; not an HTTP or model-facing application."""

from dataclasses import replace

from app.decision.gate import DecisionGate
from app.decision.writer import DecisionWriter
from app.documents.contracts import CandidateInput, DocumentInput, MemberInput
from app.documents.validation import validate_candidate
from app.domain.context import CandidateFact, ClaimScope, VerifiedFact
from app.domain.receipts import FactValidationReceipt
from app.domain.types import FactField, SafetyError
from app.state.models import ClaimState
from app.state.repository import Repository
from app.verification.service import AssessmentService


class ClaimCore:
    def __init__(self, repository: Repository) -> None:
        self.repository = repository  # Trusted composition, never passed to conversation/LLM.
        self.assessment = AssessmentService(repository)
        self.gate = DecisionGate(repository)
        self.writer = DecisionWriter(repository)

    def set_member(
        self, scope: ClaimScope, data: MemberInput, expected_revision: int
    ) -> ClaimState:
        member = MemberInput.model_validate(data.model_dump()).to_context()
        if member.member_id != scope.member_id:
            raise SafetyError("Cannot rebind a claim to another member")
        if member.active_to is not None and member.active_to <= member.active_from:
            raise SafetyError("Invalid membership interval")
        repo = self.repository
        with repo.lock:
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            if state.member == member:
                return state
            return repo._material(state, replace(state, member=member), ("member",))

    def attach(
        self,
        scope: ClaimScope,
        data: DocumentInput,
        expected_revision: int,
        *,
        primary: bool = False,
        support_target: str | None = None,
    ) -> ClaimState:
        document = DocumentInput.model_validate(data.model_dump()).to_evidence()
        if len({f.field for f in document.fields}) != len(document.fields):
            raise SafetyError("Duplicate document field")
        if primary and document.kind != "PRIMARY_RECEIPT":
            raise SafetyError("Supporting document cannot replace primary")
        repo = self.repository
        with repo.lock:
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            if support_target is not None:
                if document.kind == "PRIMARY_RECEIPT" or state.primary_id != support_target:
                    raise SafetyError("Invalid support target")
                document = replace(document, support_target=support_target)
            old = next((d for d in state.documents if d.document_id == document.document_id), None)
            if old == document and (not primary or state.primary_id == document.document_id):
                return state
            if old is not None and old.version == document.version and old != document:
                raise SafetyError("Document version reused with different content")
            documents = tuple(
                d for d in state.documents if d.document_id != document.document_id
            ) + (document,)
            changes: tuple[str, ...] = (f"document:{document.document_id}",)
            primary_id = state.primary_id
            if primary and primary_id != document.document_id:
                primary_id = document.document_id
                changes += ("primary",)
            return repo._material(
                state, replace(state, documents=documents, primary_id=primary_id), changes
            )

    def propose(self, scope: ClaimScope, data: CandidateInput) -> CandidateFact:
        data = CandidateInput.model_validate(data.model_dump())
        repo = self.repository
        with repo.lock:
            state = repo._claim(scope)
            candidate = CandidateFact(
                data.candidate_id,
                data.field,
                data.raw_value,
                data.document_id,
                data.document_version,
                data.page,
                data.extraction_method,
                state.evidence_revision,
            )
            previous = next(
                (c for c in state.candidates if c.candidate_id == data.candidate_id), None
            )
            if previous:
                if replace(candidate, submitted_revision=previous.submitted_revision) != previous:
                    raise SafetyError("Candidate ID reused for different proposal")
                return previous
            repo._save(
                replace(
                    state,
                    candidates=(*state.candidates, candidate),
                    workflow_version=state.workflow_version + 1,
                )
            )
            return candidate

    def promote(self, scope: ClaimScope, candidate_id: str, expected_revision: int) -> VerifiedFact:
        repo = self.repository
        with repo.lock:
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            candidate = next((c for c in state.candidates if c.candidate_id == candidate_id), None)
            if candidate is None:
                raise SafetyError("Candidate is not registered")
            document = next(
                (d for d in state.documents if d.document_id == candidate.document_id), None
            )
            if document is None or document.document_id != state.primary_id:
                raise SafetyError("Candidate must reference the active primary evidence")
            value = validate_candidate(candidate, document, state.member)
            previous = next((f for f in state.facts if f.field == candidate.field), None)
            if (
                previous
                and previous.value == value
                and previous.document_id == document.document_id
            ):
                receipt = repo._db.receipts[previous.validation_receipt_id]
                repo.check(receipt, state, exact_revision=False)
                return previous
            deps = tuple(
                d
                for d in repo.dependencies(state)
                if d.key in {"member", "primary", f"document:{document.document_id}"}
            )
            next_revision = state.evidence_revision + 1
            receipt = FactValidationReceipt(
                repo._header(
                    replace(state, evidence_revision=next_revision), "fact-validator/v1", deps
                ),
                candidate_id,
                candidate.field,
                value,
                document.document_id,
                candidate.page,
            )
            fact = VerifiedFact(
                "fact-" + receipt.header.receipt_id,
                candidate.field,
                value,
                receipt.header.receipt_id,
                document.document_id,
                next_revision,
                deps,
            )
            facts = tuple(f for f in state.facts if f.field != candidate.field) + (fact,)
            proposed = replace(
                state,
                facts=facts,
                challenged_fields=tuple(
                    f for f in state.challenged_fields if f != candidate.field.value
                ),
            )
            repo._material(state, proposed, (f"fact:{candidate.field}",), receipts=(receipt,))
            return fact

    def challenge(self, scope: ClaimScope, field: FactField, expected_revision: int) -> ClaimState:
        repo = self.repository
        with repo.lock:
            state = repo._claim(scope)
            repo.expect(state, expected_revision)
            if field.value in state.challenged_fields:
                return state
            proposed = replace(state, challenged_fields=(*state.challenged_fields, field.value))
            return repo._material(state, proposed, (f"fact:{field}", "challenge"))

    def record_turn(self, scope: ClaimScope) -> ClaimState:
        with self.repository.lock:
            state = self.repository._claim(scope)
            updated = replace(
                state,
                conversation_turns=state.conversation_turns + 1,
                workflow_version=state.workflow_version + 1,
            )
            self.repository._save(updated)
            return updated
