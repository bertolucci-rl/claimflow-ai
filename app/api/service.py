"""Scope-bound HTTP session journal and read-only projections."""

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import replace
from datetime import UTC, datetime
from threading import Lock
from time import perf_counter
from uuid import uuid4

from app.api.contracts import (
    PublicAssessment,
    PublicCalculation,
    PublicComponent,
    PublicDecision,
    PublicDocument,
    PublicFact,
    PublicPolicy,
    PublicSource,
    PublicTrace,
    PublicTurn,
    SessionSummary,
    SessionView,
    TraceMCPCall,
    TraceModelCall,
    TraceResponse,
    TraceStage,
    TurnResponse,
)
from app.api.runtime import ApplicationRuntime
from app.conversation.contracts import TurnInput, TurnResult
from app.conversation.grounding import NOTICES, REASONS, minimized_message
from app.conversation.projection import project
from app.documents.contracts import InputModel
from app.documents.lifecycle import SessionRef
from app.domain.context import ClaimScope
from app.domain.receipts import FinalDecision
from app.domain.types import DecisionStatus, ReasonCode

HISTORY_LIMIT = 24
SESSION_LIMIT = 64
HISTORICAL = "Resposta de uma revisão anterior. Consulte o estado atual da solicitação."
SECRET_TEXT = re.compile(
    r"\b(?:bearer\s+\S+|(?:sk-|ghp_|AKIA)[\w-]{12,}|(?:token|password|api[-_ ]?key)\s*[:=]\s*\S+)",
    re.IGNORECASE,
)

TRACE_REASONS = {
    "ISSUED": "Autorização emitida",
    "APPROVED": "Aprovação registrada",
    "LIMITED": "Aprovação com limite registrada",
    "DENIED": "Negativa registrada",
    "get_member": "Consulta ao cadastro",
    "get_claim_history": "Consulta ao histórico",
    "open_review_case": "Solicitação de revisão",
    "REVIEW_CONFIRMED": "Revisão confirmada",
    "FOUND": "Cadastro encontrado",
    "HISTORY_CURRENT": "Histórico verificado disponível",
    "HISTORY_COMPLETE": "Histórico completo",
    "P3_RECONCILED": "Evidência normativa reconciliada",
    "NOT_APPLICABLE": "Cálculo dispensado pela avaliação",
    "COMPLETE": "Etapa concluída",
    "FOREIGN_SCOPE": "Identificador fora da sessão",
    "DRAFT_REJECTED": "Resposta reconstruída a partir das evidências",
    "MODEL_FALLBACK": "Resposta construída sem composição do provedor",
    ReasonCode.ELIGIBLE.value: "Elegibilidade verificada",
    "SUPPORT_REQUIRED": "Falta documento complementar válido",
}


def reason_text(code: str) -> str:
    meanings = {**{key.value: text for key, text in REASONS.items()}, **NOTICES, **TRACE_REASONS}
    return meanings.get(code, "Condição avaliada pelo fluxo")


def dependency_text(key: str) -> str:
    namespace = key.split(":", 1)[0]
    return {
        "member": "Cadastro",
        "primary": "Documento principal",
        "document": "Documento",
        "fact": "Fato verificado",
        "history": "Histórico",
        "ledger": "Franquia",
        "corpus": "Política",
        "challenge": "Correção",
    }.get(namespace, "Dependência da solicitação")


class APIProblem(Exception):
    def __init__(self, status: int, code: str, message: str) -> None:
        self.status, self.code, self.message = status, code, message


class SessionRecord(InputModel):
    member_id: str
    created_at: datetime
    messages: tuple[PublicTurn, ...] = ()
    turns: tuple[PublicTrace, ...] = ()


class Sessions:
    def __init__(self, runtime: ApplicationRuntime) -> None:
        self.runtime = runtime
        self.repo = runtime.core.repository
        self.locks = tuple(Lock() for _ in range(64))

    @staticmethod
    def _scope(owner: str, session_id: str, record: SessionRecord) -> ClaimScope:
        return ClaimScope(owner, session_id, "CF-CLAIM-" + session_id, record.member_id)

    @staticmethod
    def _key(owner: str, session_id: str = "") -> str:
        return f"http-session/v1/{owner}/{session_id}"

    def _get(self, owner: str, session_id: str) -> SessionRecord:
        data = self.repo._db.resources.get(self._key(owner, session_id))
        if data is None:
            raise APIProblem(404, "SESSION_NOT_FOUND", "Sessão não encontrada.")
        return SessionRecord.model_validate_json(data)

    def _save(self, owner: str, session_id: str, record: SessionRecord) -> None:
        self.repo._publish(
            replace(
                self.repo._db,
                resources={
                    **self.repo._db.resources,
                    self._key(owner, session_id): record.model_dump_json(),
                },
            )
        )

    @contextmanager
    def _turn_lock(self, session_id: str) -> Iterator[None]:
        lock = self.locks[int(session_id, 16) % len(self.locks)]
        if not lock.acquire(blocking=False):
            raise APIProblem(409, "SESSION_BUSY", "Há um turno em andamento. Tente novamente.")
        try:
            yield
        finally:
            lock.release()

    def create(self, owner: str, member_id: str) -> SessionView:
        if member_id not in self.runtime.members:
            raise APIProblem(
                422, "MEMBER_NOT_AVAILABLE", "Selecione um membro sintético disponível."
            )
        session_id = uuid4().hex
        record = SessionRecord(member_id=member_id, created_at=datetime.now(UTC))
        with self.repo.transaction():
            if (
                sum(key.startswith(self._key(owner)) for key in self.repo._db.resources)
                >= SESSION_LIMIT
            ):
                raise APIProblem(
                    409, "SESSION_LIMIT", "O limite de sessões desta demonstração foi atingido."
                )
            self.runtime.flow.start(self._scope(owner, session_id, record))
            self._save(owner, session_id, record)
            return self._view(owner, session_id, record)

    def summaries(self, owner: str) -> tuple[SessionSummary, ...]:
        prefix = self._key(owner)
        with self.repo.lock:
            rows = []
            for key, raw in self.repo._db.resources.items():
                if key.startswith(prefix):
                    session_id = key.removeprefix(prefix)
                    record = SessionRecord.model_validate_json(raw)
                    state = self.repo.read(self._scope(owner, session_id, record))
                    rows.append(
                        SessionSummary(
                            session_id=session_id,
                            member_id=record.member_id,
                            created_at=record.created_at,
                            revision=state.evidence_revision,
                        )
                    )
            return tuple(sorted(rows, key=lambda item: item.created_at, reverse=True))

    def read(self, owner: str, session_id: str) -> SessionView:
        with self.repo.lock:
            return self._view(owner, session_id, self._get(owner, session_id))

    def trace(self, owner: str, session_id: str) -> TraceResponse:
        with self.repo.lock:
            return TraceResponse(turns=self._get(owner, session_id).turns)

    def turn(self, owner: str, session_id: str, request: TurnInput, label: str) -> TurnResponse:
        with self.repo.lock:
            self._get(owner, session_id)
        with self._turn_lock(session_id):
            with self.repo.lock:
                record = self._get(owner, session_id)
            scope = self._scope(owner, session_id, record)
            start = perf_counter()
            with self.runtime.tools.observe() as calls:
                result = self.runtime.flow.turn(scope, request)
            elapsed = (perf_counter() - start) * 1000
            with self.repo.transaction():
                current = self.repo.read(scope)
                revision = current.evidence_revision
                same = (result.publication_revision, result.publication_workflow) == (
                    revision,
                    current.workflow_version,
                )
                turn = PublicTurn(
                    turn_id=result.turn_id,
                    request=SECRET_TEXT.sub("[dado omitido]", minimized_message(label)),
                    answer=result.message if same else NOTICES["STALE"],
                    intent=result.intent,
                    citations=result.citations if same else (),
                    revision=revision,
                    stale=not same,
                )
                event = self._trace(result, revision, elapsed, calls)
                updated = record.model_copy(
                    update={
                        "messages": (*record.messages, turn)[-HISTORY_LIMIT:],
                        "turns": (*record.turns, event)[-HISTORY_LIMIT:],
                    }
                )
                self._save(owner, session_id, updated)
                return TurnResponse(session=self._view(owner, session_id, updated), turn=turn)

    @staticmethod
    def _trace(
        result: TurnResult, revision: int, elapsed: float, calls: list[TraceMCPCall]
    ) -> PublicTrace:
        return PublicTrace(
            turn_id=result.turn_id,
            revision=revision
            if result.publication_revision is None
            else result.publication_revision,
            elapsed_ms=elapsed,
            stages=tuple(
                TraceStage(
                    node=stage.node,
                    next_node=stage.next_node,
                    latency_ms=stage.latency_ms,
                    revision_before=stage.revision_before,
                    revision_after=stage.revision_after,
                    workflow_after=stage.workflow_after,
                    reasons=tuple(reason_text(code) for code in stage.reasons),
                    invalidated=tuple(
                        dict.fromkeys(dependency_text(key) for key in stage.invalidated)
                    ),
                )
                for stage in result.trace
            ),
            model_calls=tuple(
                TraceModelCall(
                    operation=call.operation,
                    provider=call.provider,
                    latency_ms=call.latency_ms,
                    outcome=call.outcome,
                    input_tokens=call.input_tokens,
                    output_tokens=call.output_tokens,
                )
                for call in result.model_calls
            ),
            mcp_calls=tuple(calls),
        )

    def _view(self, owner: str, session_id: str, record: SessionRecord) -> SessionView:
        scope = self._scope(owner, session_id, record)
        current = self.repo.read(scope)
        view = project(self.repo, scope, "")
        documents = self.runtime.core.documents.views(
            SessionRef(principal_id=owner, session_id=session_id)
        )
        revision = current.evidence_revision
        decision = view.decision
        calculation = view.calculation if decision else None
        verification = current.verification
        resolution = current.policy.resolution if current.policy else None
        integrations = self.runtime.core.integrations
        review = integrations.confirmed_review(
            scope, "HUMAN_REVIEW"
        ) or integrations.confirmed_review(scope, "POLICY_GAP")
        superseded = sum(
            isinstance(receipt, FinalDecision)
            and receipt.header.scope == scope
            and self.repo._db.decision_statuses.get(key) == DecisionStatus.SUPERSEDED
            for key, receipt in self.repo._db.receipts.items()
        )
        return SessionView(
            session_id=session_id,
            member_id=record.member_id,
            created_at=record.created_at,
            revision=revision,
            member_confirmed=current.member is not None,
            decision=PublicDecision(
                outcome=decision.outcome,
                amount=f"{decision.amount:.2f}" if decision.amount is not None else None,
                currency=decision.currency,
            )
            if decision
            else None,
            assessment=PublicAssessment(
                status=verification.status.value,
                verdict=verification.verdict,
                reasons=tuple(reason_text(r.value) for r in verification.reasons),
            )
            if verification
            else None,
            calculation=PublicCalculation(
                eligible_amount=f"{calculation.eligible_amount:.2f}",
                copay_reduction=f"{calculation.copay_reduction:.2f}",
                allowance_before=f"{calculation.allowance_before:.2f}",
                final_amount=f"{calculation.final_amount:.2f}",
                currency=calculation.currency,
            )
            if calculation
            else None,
            documents=tuple(
                PublicDocument(
                    document_id=doc.document_id,
                    role=doc.role,
                    kind=doc.kind,
                    lifecycle=doc.lifecycle,
                    identity=doc.identity,
                    candidate_fields=doc.candidate_fields,
                    verified_fields=tuple(
                        f.field for f in view.facts if f.fact_ref in doc.verified_fact_ids
                    ),
                    supports=doc.supports,
                )
                for doc in documents
            ),
            facts=tuple(PublicFact(field=f.field, value=str(f.value)) for f in view.facts),
            policy=PublicPolicy(
                status=resolution.status.value,
                reference_date=resolution.context.service_date,
                plan=resolution.context.plan,
                benefit=resolution.context.benefit,
                components=tuple(
                    PublicComponent(
                        key=part.key,
                        value=part.value,
                        sources=tuple(
                            PublicSource(
                                policy_id=p.policy_id,
                                section_id=p.section_id,
                                event_id=p.event_id,
                            )
                            for p in part.provenance
                            if p.event_id == part.effective_event
                        ),
                    )
                    for part in resolution.components
                ),
            )
            if resolution
            else None,
            review_ref=review,
            superseded_decisions=superseded,
            messages=tuple(
                t
                if t.revision == revision
                else t.model_copy(
                    update={"stale": True, "answer": HISTORICAL, "citations": ()},
                )
                for t in record.messages
            ),
        )
