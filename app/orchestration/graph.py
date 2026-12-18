"""A turn graph over the P2–P4 services. SQLite owns all durable business state."""

import re
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from time import perf_counter
from typing import TypedDict
from uuid import uuid4

from langchain_core.runnables import RunnableLambda
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from app.agents.extraction import ModelExtractor
from app.agents.provider import ModelProvider, propose
from app.conversation.contracts import (
    AnswerDraft,
    Intent,
    IntentProposal,
    PolicyQuestion,
    Stage,
    TurnInput,
    TurnMemory,
    TurnResult,
    TurnTrace,
)
from app.conversation.grounding import (
    MEMBER_IDS,
    NOTICES,
    GroundedAnswer,
    claim_answer,
    knowledge_answer,
    minimized_message,
)
from app.conversation.projection import ConversationProjection, project, validate_projection
from app.documents.lifecycle import DocumentRole, DocumentValidationReceipt, SessionRef
from app.documents.service import DocumentService
from app.domain.context import ClaimScope
from app.domain.failures import BoundaryFailure
from app.domain.receipts import DecisionAuthorization
from app.domain.types import (
    EligibilityVerdict,
    FactField,
    IdentityStatus,
    ReasonCode,
    SafetyError,
    StaleArtifact,
)
from app.integrations.contracts import ReviewReason
from app.policy.models import PolicyResolution
from app.policy.registry import PolicyRegistry
from app.policy.retrieval_boundary import resolve_claim_policy
from app.rag.codec import digest
from app.rag.contracts import RetrievalQuery
from app.rag.hybrid import HybridRetriever
from app.rag.knowledge import KnowledgeEvidenceBundle, assemble
from app.runtime.synthetic import SyntheticRuntime
from app.state.models import ClaimState
from app.verification.service import fact_value, service_date

KNOWLEDGE = {Intent.KNOWLEDGE, Intent.CONTEXTUAL_POLICY}
PROCESS = {Intent.START, Intent.IDENTIFY, Intent.ATTACH, Intent.SUPPORT, Intent.CONTINUE}
REVIEW_REASONS: tuple[ReviewReason, ...] = ("HUMAN_REVIEW", "POLICY_GAP")
WORKFLOW_REQUEST = re.compile(
    r"^(?:(?:pode|por favor)[ ,]+)?(?:retom|continu|prossig|process|reavali|"
    r"(?:quero|gostaria de)[ ]+(?:abrir|iniciar|solicitar|pedir|retomar|continuar))",
    re.IGNORECASE,
)


class TurnState(TypedDict, total=False):
    request: TurnInput
    scope: ClaimScope
    turn_id: str
    trace: TurnTrace
    memory: TurnMemory
    revision: int
    intent: Intent
    next_node: str
    notice: str | None
    uploads: tuple[str, ...]
    policy_question: PolicyQuestion
    knowledge: PolicyResolution | None
    permit: DecisionAuthorization
    review_reason: ReviewReason
    projection: ConversationProjection
    workflow_version: int
    document_version: int
    review_ref: str | None
    answer: GroundedAnswer
    draft: AnswerDraft | None
    result: TurnResult
    reason_codes: tuple[str, ...]
    evidence_refs: tuple[str, ...]


Node = Callable[[TurnState], TurnState]


def _route(state: TurnState) -> str:
    return state["next_node"]


class ClaimFlow:
    def __init__(
        self,
        runtime: SyntheticRuntime,
        registry: PolicyRegistry,
        retriever: HybridRetriever,
        provider: ModelProvider,
        *,
        reference_date: date,
        model_extraction: bool = False,
    ) -> None:
        if retriever.corpus_fingerprint != registry.fingerprint:
            raise ValueError("Retriever belongs to another policy registry")
        self.runtime, self.registry, self.retriever, self.provider = (
            runtime,
            registry,
            retriever,
            provider,
        )
        self.reference_date, self.model_extraction = reference_date, model_extraction
        self.repo = runtime.repository
        builder = StateGraph(TurnState)
        workflow: tuple[tuple[str, Node, tuple[str, ...]], ...] = (
            ("interpret", self._interpret, ("intake", "knowledge", "respond")),
            ("intake", self._intake, ("identify", "respond")),
            ("identify", self._identify, ("documents", "respond")),
            ("documents", self._documents, ("history", "respond")),
            ("history", self._history, ("policy", "respond")),
            ("knowledge", self._knowledge, ("respond",)),
            ("policy", self._policy, ("assess", "respond")),
            ("assess", self._assess, ("calculate", "review", "respond")),
            ("calculate", self._calculate, ("gate", "respond")),
            ("gate", self._gate, ("write", "respond")),
            ("write", self._write, ("respond",)),
            ("review", self._review, ("respond",)),
            ("respond", self._respond, ("validate",)),
            ("validate", self._validate, (END,)),
        )
        for name, node, destinations in workflow:
            builder.add_node(name, RunnableLambda(self._stage(name, node, destinations[0])))
        builder.add_edge(START, "interpret")
        for name, _, destinations in workflow:
            if len(destinations) == 1:
                builder.add_edge(name, destinations[0])
            else:
                builder.add_conditional_edges(name, _route, {node: node for node in destinations})
        self.graph = builder.compile()

    def start(self, scope: ClaimScope) -> None:
        """Trusted launcher assigns scope. Existing scope resumes from the SQLite root."""
        self.repo.create(scope)

    def turn(self, scope: ClaimScope, request: TurnInput) -> TurnResult:
        request = TurnInput.model_validate(request.model_dump())
        with self.repo.lock:
            current = self.repo.read(scope)
            memory = self._memory(scope)
        state = TurnState(
            scope=scope,
            request=request,
            turn_id=uuid4().hex,
            trace=TurnTrace(),
            memory=memory,
            revision=current.evidence_revision,
        )
        try:
            with tracing_context(enabled=False):
                out = self.graph.invoke(state, config={"recursion_limit": 18})
        except GraphRecursionError:
            result = TurnResult(state["turn_id"], Intent.CLARIFY, NOTICES["BLOCKED"])
        else:
            result = out["result"]
        return replace(
            result,
            trace=tuple(state["trace"].stages),
            model_calls=tuple(state["trace"].model_calls),
        )

    def _stage(
        self, name: str, node: Node, default: str
    ) -> Callable[[TurnState], dict[str, object]]:
        def run(state: TurnState) -> dict[str, object]:
            started = perf_counter()
            try:
                result = node(state)
            except SafetyError as error:
                if name in {"respond", "validate"}:
                    raise
                notice = {
                    "interpret": "MODEL",
                    "intake": "INVALID_DOCUMENT",
                    "identify": "MCP_MEMBER_FAILED",
                    "documents": "INVALID_DOCUMENT",
                    "history": "MCP_HISTORY_FAILED",
                    "knowledge": "POLICY_FAILED",
                    "policy": "POLICY_FAILED",
                    "review": "REVIEW_UNCONFIRMED",
                }.get(name, "BLOCKED")
                if isinstance(error, BoundaryFailure) and error.code in NOTICES:
                    notice = error.code
                if isinstance(error, StaleArtifact):
                    notice = "STALE"
                result = {"notice": notice, "next_node": "respond", "reason_codes": (notice,)}
                if name == "interpret":
                    result["intent"] = Intent.CLARIFY
            current = self.repo.read(state["scope"])
            invalidation = current.last_invalidation
            if current.evidence_revision == state["revision"]:
                invalidation = None
            state["trace"].stages.append(
                Stage(
                    name,
                    result.get("next_node", default),
                    (perf_counter() - started) * 1000,
                    state["revision"],
                    current.evidence_revision,
                    current.workflow_version,
                    invalidation.changed_dependencies if invalidation is not None else (),
                    result.get("reason_codes", ()),
                    result.get("evidence_refs", ()),
                )
            )
            return dict(result)

        return run

    @staticmethod
    def _owner(scope: ClaimScope) -> SessionRef:
        return SessionRef(principal_id=scope.principal_id, session_id=scope.session_id)

    @staticmethod
    def _memory_key(scope: ClaimScope) -> str:
        return "conversation/v1/" + digest(scope)

    def _memory(self, scope: ClaimScope) -> TurnMemory:
        data = self.repo._db.resources.get(self._memory_key(scope))
        return TurnMemory.model_validate_json(data) if data else TurnMemory()

    def _current(self, state: TurnState) -> ClaimState:
        current = self.repo.read(state["scope"])
        self.repo.expect(current, state["revision"])
        return current

    def _interpret(self, state: TurnState) -> TurnState:
        request, scope, memory = state["request"], state["scope"], state["memory"]
        identifiers = {match[1].upper() for match in MEMBER_IDS.finditer(request.message)}
        if identifiers - {scope.member_id.rsplit("-", 1)[-1]}:
            return {
                "intent": Intent.FOREIGN,
                "next_node": "respond",
                "reason_codes": ("FOREIGN_SCOPE",),
            }
        current = self._current(state)
        if request.replace_primary:
            intent = Intent.CORRECTION
        elif not request.message.strip():
            if request.attachments:
                intent = Intent.ATTACH
            elif request.confirm_member:
                intent = Intent.IDENTIFY
            else:
                intent = Intent.CONTINUE
        else:
            intent = propose(
                self.provider,
                "intent",
                {
                    "message": minimized_message(request.message),
                    "attachment_count": len(request.attachments),
                    "member_confirmed": request.confirm_member or bool(identifiers),
                    "has_registered_member": current.member is not None,
                    "has_claim_evidence": bool(current.facts),
                    "previous_intent": memory.last_intent.value if memory.last_intent else None,
                    "previous_policy_question": memory.policy_question.model_dump(mode="json")
                    if memory.policy_question
                    else None,
                },
                IntentProposal,
                state["trace"],
            ).intent
        if intent in PROCESS and not (
            request.attachments
            or request.confirm_member
            or request.continue_claim
            or (intent == Intent.IDENTIFY and identifiers)
            or (
                intent in {Intent.START, Intent.CONTINUE}
                and WORKFLOW_REQUEST.match(request.message.strip())
            )
        ):
            intent = Intent.CLARIFY
        if intent in KNOWLEDGE:
            target = "knowledge"
        elif intent in PROCESS or (intent == Intent.CORRECTION and request.replace_primary):
            target = "intake"
        else:
            target = "respond"
        return {"intent": intent, "next_node": target, "reason_codes": (intent.value,)}

    def _intake(self, state: TurnState) -> TurnState:
        service = self.runtime.documents
        if self.model_extraction:
            service = DocumentService(
                self.runtime.core, ModelExtractor(self.provider, state["trace"])
            )
        owner = self._owner(state["scope"])
        uploads = tuple(
            dict.fromkeys(service.intake(owner, raw) for raw in state["request"].attachments)
        )
        return {"uploads": uploads, "next_node": "identify", "evidence_refs": uploads}

    def _identify(self, state: TurnState) -> TurnState:
        scope, request = state["scope"], state["request"]
        current = self._current(state)
        explicit = request.confirm_member or bool(MEMBER_IDS.search(request.message))
        if current.member is None and not explicit:
            return {
                "notice": "QUARANTINE" if state["uploads"] else "IDENTIFY",
                "next_node": "respond",
            }
        if current.member is None or explicit:
            response = self.runtime.integrations.refresh_member(
                scope, self.reference_date, state["revision"]
            )
            current = self.repo.read(scope)
            if current.member is None:
                return {
                    "notice": "MEMBER_INCOMPLETE",
                    "next_node": "respond",
                    "revision": current.evidence_revision,
                    "reason_codes": ("get_member", response.status),
                }
            return {
                "next_node": "documents",
                "revision": current.evidence_revision,
                "reason_codes": ("get_member", response.status),
            }
        return {"next_node": "documents"}

    def _documents(self, state: TurnState) -> TurnState:
        service, scope = self.runtime.documents, state["scope"]
        owner = self._owner(scope)
        with self.repo.transaction():
            current = self._current(state)
            receipts: tuple[DocumentValidationReceipt, ...]
            if state["request"].replace_primary:
                receipts = (
                    service.replace_primary(
                        owner, scope, state["uploads"][0], current.evidence_revision
                    ),
                )
            else:
                receipts = service.reconcile(owner, scope, current.evidence_revision)
                # A single quarantined primary can be checked for a specific user action
                # even when automatic reconciliation found no identity match.
                views = service.views(owner)
                primaries = [
                    d for d in views if d.role == DocumentRole.PRIMARY and d.lifecycle == "UNBOUND"
                ]
                if not receipts and current.primary_id is None and len(primaries) == 1:
                    receipts = (
                        service.bind(
                            owner,
                            primaries[0].document_id,
                            scope,
                            current.evidence_revision,
                            primary=True,
                        ),
                    )
            current = self.repo.read(scope)
            refs = tuple(r.receipt_id for r in receipts)
            invalid = next((r for r in receipts if r.status != "VALID"), None)
            if invalid is not None:
                notice = (
                    "IDENTITY_MISMATCH"
                    if invalid.identity == IdentityStatus.MISMATCH
                    else "INVALID_DOCUMENT"
                )
            elif current.primary_id is None:
                notice = "PRIMARY_REQUIRED"
            else:
                notice = None
                for view in service.views(owner):
                    if view.document_id not in state["uploads"] or view.lifecycle == "BOUND":
                        continue
                    notice = {
                        DocumentRole.PRIMARY: "NEW_PRIMARY",
                        DocumentRole.SUPPORTING: "UNLINKED_SUPPORT",
                    }.get(view.role, "NON_CLAIM_DOCUMENT")
                    break
            if (
                notice is None
                and current.primary_id is not None
                and set(f.field for f in current.facts) != set(FactField)
            ):
                service.promote(owner, scope, current.primary_id, current.evidence_revision)
                current = self.repo.read(scope)
            return {
                "revision": current.evidence_revision,
                "notice": notice,
                "next_node": "respond" if notice or current.decision else "history",
                "evidence_refs": refs,
                "reason_codes": (notice,) if notice else (),
            }

    def _history(self, state: TurnState) -> TurnState:
        with self.repo.lock:
            current = self._current(state)
            year = service_date(current).year
            used, _ = self.repo.usage(current, year)
        if used is not None:
            return {"next_node": "policy", "reason_codes": ("HISTORY_CURRENT",)}
        history = self.runtime.integrations.refresh_history(
            state["scope"],
            year,
            expected_revision=state["revision"],
        )
        current = self.repo.read(state["scope"])
        if service_date(current).year != year:
            raise StaleArtifact("Service year changed during lookup")
        return {
            "next_node": "policy",
            "revision": current.evidence_revision,
            "reason_codes": ("get_claim_history", "HISTORY_COMPLETE"),
            "evidence_refs": (history.version,),
        }

    def _lookup(
        self, text: str, when: date | None, plan: str | None, benefit: str | None
    ) -> KnowledgeEvidenceBundle:
        query = RetrievalQuery.model_validate(
            {
                "text": text.strip() or "LumenKit policy",
                "reference_date": when,
                "plan": plan,
                "benefit": benefit,
            }
        )
        return assemble(query, self.retriever.search(query), self.registry)

    def _knowledge(self, state: TurnState) -> TurnState:
        current = self._current(state)
        prior = state["memory"].policy_question
        message = minimized_message(state["request"].message)
        choice = propose(
            self.provider,
            "policy_question",
            {"message": message, "previous": prior.model_dump(mode="json") if prior else None},
            PolicyQuestion,
            state["trace"],
        )
        plan = choice.plan if choice.plan and choice.plan.lower() in message.lower() else None
        benefit = choice.benefit
        when = (
            choice.reference_date
            if choice.reference_date and choice.reference_date.isoformat() in message
            else None
        )
        topic = choice.topic
        if state["intent"] == Intent.CONTEXTUAL_POLICY:
            explicit_query_scope = (
                when is not None
                or plan is not None
                or (benefit is not None and benefit.lower() in message.lower())
            )
            if current.facts:
                facts = {fact.field: fact.value for fact in current.facts}
                when = when or next(
                    (
                        v
                        for k, v in facts.items()
                        if k == FactField.SERVICE_DATE and type(v) is date
                    ),
                    None,
                )
                saved_benefit = facts.get(FactField.BENEFIT_CODE)
                if saved_benefit in {"CF-LEARN", "CF-TOOL", "CF-ADAPT"} and (
                    benefit is None or not explicit_query_scope
                ):
                    benefit = PolicyQuestion.model_validate({"benefit": saved_benefit}).benefit
            if plan is None and current.member and current.member.plan in {"Sprout", "Canopy"}:
                plan = PolicyQuestion.model_validate({"plan": current.member.plan}).plan
        elif prior is not None and state["memory"].last_intent in KNOWLEDGE:
            when, plan, benefit = (
                when or prior.reference_date,
                plan or prior.plan,
                benefit or prior.benefit,
            )
            if topic == "overview":
                topic = prior.topic
        question = PolicyQuestion(topic=topic, reference_date=when, plan=plan, benefit=benefit)
        bundle = self._lookup(message, when, plan, benefit)
        self.registry.release(bundle.authoritative_evidence)
        return {
            "knowledge": bundle.resolution,
            "policy_question": question,
            "reason_codes": ("P3_RECONCILED",),
            "evidence_refs": bundle.mandatory_registry_sections,
        }

    def _policy(self, state: TurnState) -> TurnState:
        current = self._current(state)
        if current.policy is not None:
            return {"next_node": "assess", "evidence_refs": (current.policy.header.receipt_id,)}
        if current.member is None:
            raise SafetyError("Member evidence is missing")
        benefit = fact_value(current, FactField.BENEFIT_CODE)
        if not isinstance(benefit, str):
            raise SafetyError("Verified benefit is missing")
        bundle = self._lookup(
            benefit + " membership evidence reimbursement policy",
            service_date(current),
            current.member.plan,
            benefit,
        )
        try:
            with self.repo.lock:
                self._current(state)
                policy = resolve_claim_policy(
                    self.runtime.core, state["scope"], self.registry, bundle.authoritative_evidence
                )
        finally:
            self.registry.release(bundle.authoritative_evidence)
        return {
            "next_node": "assess",
            "reason_codes": (policy.resolution.status.value,),
            "evidence_refs": (policy.header.receipt_id, *bundle.mandatory_registry_sections),
        }

    def _assess(self, state: TurnState) -> TurnState:
        with self.repo.lock:
            self._current(state)
            result = self.runtime.core.assessment.assess(state["scope"])
        update: TurnState = {
            "reason_codes": tuple(r.value for r in result.reasons),
            "evidence_refs": (result.header.receipt_id,),
            "next_node": "respond",
        }
        if result.verdict == EligibilityVerdict.REVIEW_REQUIRED:
            update["review_reason"] = (
                "HUMAN_REVIEW" if ReasonCode.HUMAN_REVIEW in result.reasons else "POLICY_GAP"
            )
            update["next_node"] = "review"
        elif result.verdict in {EligibilityVerdict.ELIGIBLE, EligibilityVerdict.INELIGIBLE}:
            update["next_node"] = "calculate"
        return update

    def _calculate(self, state: TurnState) -> TurnState:
        with self.repo.lock:
            self._current(state)
            result = self.runtime.core.assessment.calculate(state["scope"])
        return {
            "next_node": "gate",
            "evidence_refs": (result.header.receipt_id,),
            "reason_codes": (result.status.value,),
        }

    def _gate(self, state: TurnState) -> TurnState:
        with self.repo.lock:
            self._current(state)
            permit = self.runtime.core.gate.authorize(state["scope"])
        return {
            "next_node": "write",
            "permit": permit,
            "reason_codes": ("ISSUED",),
            "evidence_refs": (permit.header.receipt_id,),
        }

    def _write(self, state: TurnState) -> TurnState:
        record = self.runtime.core.writer.write(state["scope"], state["permit"])
        return {
            "reason_codes": (record.outcome.value,),
            "evidence_refs": (record.header.receipt_id,),
        }

    def _review(self, state: TurnState) -> TurnState:
        scope, reason = state["scope"], state["review_reason"]
        self._current(state)
        ref = self.runtime.integrations.confirmed_review(scope, reason)
        if ref is None:
            ref = self.runtime.integrations.open_review(scope, reason, state["revision"]).protocol
        return {"reason_codes": ("open_review_case", "REVIEW_CONFIRMED"), "evidence_refs": (ref,)}

    def _confirmed_review(self, scope: ClaimScope) -> str | None:
        for reason in REVIEW_REASONS:
            reference = self.runtime.integrations.confirmed_review(scope, reason)
            if reference is not None:
                return reference
        return None

    def _respond(self, state: TurnState) -> TurnState:
        scope, intent = state["scope"], state["intent"]
        message = minimized_message(state["request"].message)
        with self.repo.lock:
            current = self.repo.read(scope)
            projection = project(self.repo, scope, message)
            version = self.runtime.documents.session_version(self._owner(scope))
            review_ref = self._confirmed_review(scope)
        notice = state.get("notice")
        if current.evidence_revision != state["revision"]:
            notice = "STALE"
        if intent in KNOWLEDGE and notice is None:
            answer = knowledge_answer(state.get("knowledge"), state["policy_question"].topic)
        else:
            memory = state["memory"]
            if (
                notice is None
                and intent in {Intent.AMOUNT, Intent.EXPLAIN_AMOUNT, Intent.PENDING}
                and current.decision is None
                and current.evidence_revision == memory.pending_revision
            ):
                notice = memory.pending_notice
            if (
                notice is None
                and intent == Intent.PENDING
                and not current.facts
                and current.member is not None
            ):
                notice = "PRIMARY_REQUIRED"
            answer = claim_answer(
                Intent.CONTINUE
                if intent == Intent.CORRECTION and state["request"].replace_primary
                else intent,
                projection,
                current.policy.resolution if current.policy else None,
                current.calculation.trace if current.calculation else None,
                current.verification.reasons if current.verification else (),
                review_ref,
                notice,
            )
        draft = None
        reason: tuple[str, ...] = ()
        if len(answer.blocks) > 1:
            try:
                draft = propose(
                    self.provider,
                    "answer",
                    {
                        "message": message,
                        "intent": intent.value,
                        "required": answer.required,
                        "recommended": tuple(b.key for b in answer.blocks),
                        "blocks": {b.key: minimized_message(b.text) for b in answer.blocks},
                        "previous_intent": state["memory"].last_intent,
                    },
                    AnswerDraft,
                    state["trace"],
                )
            except BoundaryFailure:
                reason = ("MODEL_FALLBACK",)
        return {
            "projection": projection,
            "document_version": version,
            "workflow_version": current.workflow_version,
            "review_ref": review_ref,
            "answer": answer,
            "draft": draft,
            "reason_codes": reason,
        }

    def _validate(self, state: TurnState) -> TurnState:
        scope, intent, answer = state["scope"], state["intent"], state["answer"]
        with self.repo.lock:
            current = self.repo.read(scope)
            try:
                validate_projection(self.repo, scope, state["projection"])
                if (
                    current.workflow_version != state["workflow_version"]
                    or self.runtime.documents.session_version(self._owner(scope))
                    != state["document_version"]
                    or self._confirmed_review(scope) != state["review_ref"]
                    or self._memory(scope).version != state["memory"].version
                ):
                    raise StaleArtifact("Turn context advanced before publication")
            except StaleArtifact:
                return {
                    "result": TurnResult(state["turn_id"], intent, NOTICES["STALE"]),
                    "reason_codes": ("STALE",),
                }
            message, citations, accepted = answer.render(state.get("draft"))
            if intent not in {Intent.FOREIGN, Intent.OUTSIDE, Intent.CLARIFY}:
                previous = state["memory"]
                pending = (
                    previous.pending_notice
                    if previous.pending_revision == current.evidence_revision
                    else None
                )
                if intent in PROCESS or (
                    intent == Intent.CORRECTION and state["request"].replace_primary
                ):
                    pending = state.get("notice")
                    if current.decision is not None or pending == "STALE":
                        pending = None
                memory = TurnMemory(
                    version=state["memory"].version + 1,
                    last_intent=intent,
                    policy_question=state.get("policy_question"),
                    pending_notice=pending,
                    pending_revision=current.evidence_revision if pending else None,
                )
                key = self._memory_key(scope)
                self.repo._publish(
                    replace(
                        self.repo._db,
                        resources={**self.repo._db.resources, key: memory.model_dump_json()},
                    )
                )
            decision = answer.decision
            reason_codes = (
                ("DRAFT_REJECTED",) if state.get("draft") is not None and not accepted else ()
            )
            return {
                "result": TurnResult(
                    state["turn_id"],
                    intent,
                    message,
                    citations,
                    decision.outcome if decision else None,
                    f"{decision.amount:.2f}" if decision and decision.amount is not None else None,
                    answer.review_ref,
                    publication_revision=current.evidence_revision,
                    publication_workflow=current.workflow_version,
                ),
                "reason_codes": reason_codes,
            }
