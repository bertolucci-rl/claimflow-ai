"""Graph topology and behaviour against the existing local domain services."""

import json
from dataclasses import replace

import pytest

from app.agents.provider import ModelReply
from app.agents.simulated import ScriptedProvider, SimulatedProvider
from app.conversation.contracts import Intent, TurnInput
from app.documents.service import DocumentService
from app.domain.failures import BoundaryFailure, FailureDisposition
from app.domain.types import FactField, SafetyError
from app.integrations.service import IntegrationService
from app.orchestration.graph import ClaimFlow
from app.runtime.core import ClaimCore
from app.runtime.synthetic import SyntheticRuntime, open_synthetic_runtime
from app.state.durable import DurableRepository
from evals.conversation.run import DATA, DAY, FixtureClient, attachment, retrieval, run


@pytest.fixture
def assembled(tmp_path, scope):
    registry, retriever = retrieval()
    repo = DurableRepository.sqlite(tmp_path / "claims.sqlite", registry.corpus)
    core = ClaimCore(repo)
    integrations = IntegrationService(core, FixtureClient(tmp_path / "reviews.sqlite"))
    runtime = SyntheticRuntime(repo, core, DocumentService(core), integrations)

    def create(provider=None, *, extraction=False):
        flow = ClaimFlow(
            runtime,
            registry,
            retriever,
            provider or SimulatedProvider(),
            reference_date=DAY,
            model_extraction=extraction,
        )
        flow.start(scope)
        return flow

    try:
        yield runtime, create
    finally:
        repo.close()


def full_request():
    return TurnInput(
        confirm_member=True, attachments=(attachment("receipt"), attachment("support"))
    )


def test_frozen_development_conversations(tmp_path):
    report = run(tmp_path)
    failed = [
        (case["id"], number, turn)
        for case in report["scenarios"]
        for number, turn in enumerate(case["turns"], 1)
        if not all(turn["checks"].values())
    ]
    assert not failed
    assert report["metrics"]["completion"] == {"passed": 12, "total": 12}


def test_compiled_paths_are_bounded_and_writer_is_dominated(assembled):
    _, create = assembled
    network = create().graph.get_graph()
    paths = []

    def visit(node, prefix):
        assert node not in prefix, "Compiled graph contains a cycle"
        path = (*prefix, node)
        if node == "__end__":
            paths.append(path)
            return
        for edge in network.edges:
            if edge.source == node:
                visit(edge.target, path)

    visit("__start__", ())
    writer_paths = [path for path in paths if "write" in path]
    assert writer_paths and {edge.source for edge in network.edges if edge.target == "write"} == {
        "gate"
    }
    assert all(
        all(
            step in path
            for step in ("documents", "history", "policy", "assess", "calculate", "gate")
        )
        for path in writer_paths
    )
    assert all(path[-3:] == ("respond", "validate", "__end__") for path in paths)
    assert all("write" not in path for path in paths if "knowledge" in path or "review" in path)
    assert max(map(len, paths)) < 18


def test_real_stdio_graph_and_sqlite_restart(tmp_path, scope):
    registry, retriever = retrieval()
    args = dict(
        database=tmp_path / "claims.sqlite",
        dataset=DATA / "integrations.json",
        review_database=tmp_path / "reviews.sqlite",
    )
    with open_synthetic_runtime(registry, **args) as runtime:
        flow = ClaimFlow(runtime, registry, retriever, SimulatedProvider(), reference_date=DAY)
        flow.start(scope)
        receipt = flow.turn(scope, TurnInput(attachments=(attachment("receipt"),)))
        assert "quarentena" in receipt.message
        assert not runtime.repository.read(scope).facts
    with open_synthetic_runtime(registry, **args) as runtime:
        flow = ClaimFlow(runtime, registry, retriever, SimulatedProvider(), reference_date=DAY)
        flow.start(scope)
        committed = flow.turn(
            scope, TurnInput(confirm_member=True, attachments=(attachment("support"),))
        )
        assert committed.outcome == "APPROVED" and committed.amount == "112.80"
        assert {reason for stage in committed.trace for reason in stage.reasons} >= {
            "get_member",
            "get_claim_history",
            "ISSUED",
        }
        decision = runtime.repository.read(scope).decision
    with open_synthetic_runtime(registry, **args) as runtime:
        flow = ClaimFlow(runtime, registry, retriever, SimulatedProvider(), reference_date=DAY)
        flow.start(scope)
        result = flow.turn(scope, TurnInput(message="Por que o valor não é integral?"))
        assert result.amount == "112.80" and "13%" in result.message
        assert tuple(stage.node for stage in result.trace) == ("interpret", "respond", "validate")
        assert runtime.repository.read(scope).decision == decision
        with pytest.raises(SafetyError, match="scope"):
            flow.turn(
                replace(scope, session_id="foreign"), TurnInput(message="Quanto vou receber?")
            )


@pytest.mark.parametrize(
    "invalid",
    [
        '{"blocks":["copay","9000 XCU","CF-P-GUIDE/faq","CF-REVIEW-deadbeef"]}',
        '{"blocks":["copay","result"],"decision":"APPROVED"}',
        '{"blocks":["result"]}',
    ],
)
def test_model_draft_cannot_invent_money_citations_or_review(assembled, scope, invalid):
    runtime, create = assembled
    assert create().turn(scope, full_request()).amount == "112.80"
    snapshot = runtime.repository.read(scope)
    model = ScriptedProvider(
        [
            ("intent", ModelReply('{"intent":"explain_amount"}')),
            ("answer", ModelReply(invalid)),
        ]
    )
    result = create(model).turn(scope, TurnInput(message="Por que o valor não é integral?"))
    assert result.amount == "112.80" and "13%" in result.message
    assert result.citations == ("CF-P-CHARTER/finances",) and result.review_ref is None
    assert "9000" not in result.message and "deadbeef" not in result.message
    assert any(
        code in {"DRAFT_REJECTED", "MODEL_FALLBACK"}
        for stage in result.trace
        for code in stage.reasons
    )
    assert runtime.repository.read(scope) == snapshot and model.calls == ["intent", "answer"]


def test_retry_and_permanent_model_failure_preserve_business(assembled, scope):
    runtime, create = assembled
    problem = BoundaryFailure("MODEL_TIMEOUT", FailureDisposition.RETRYABLE)
    model = ScriptedProvider(
        [
            ("intent", problem),
            ("intent", ModelReply('{"intent":"pending"}', 17, 5)),
            ("intent", ModelReply('{"intent":"continue","authorize":true}')),
        ]
    )
    flow = create(model)
    baseline = runtime.repository.read(scope)
    recovered = flow.turn(scope, TurnInput(message="O que falta?"))
    assert [call.outcome for call in recovered.model_calls] == ["MODEL_TIMEOUT", "ok"]
    assert recovered.model_calls[-1].input_tokens == 17
    rejected = flow.turn(scope, TurnInput(message="Prossiga"))
    assert rejected.intent == Intent.CLARIFY and len(rejected.model_calls) == 1
    assert rejected.model_calls[0].outcome == "MODEL_INVALID_OUTPUT"
    assert runtime.repository.read(scope) == baseline


def test_failed_attempt_budget_and_foreign_id_precede_model(assembled, scope):
    runtime, create = assembled
    issue = BoundaryFailure("MODEL_TIMEOUT", FailureDisposition.RETRYABLE)
    model = ScriptedProvider([("intent", issue), ("intent", issue)])
    flow = create(model)
    fail = flow.turn(scope, TurnInput(message="Prossiga"))
    assert fail.intent == Intent.CLARIFY and len(fail.model_calls) == 2
    foreign = flow.turn(
        scope, TurnInput(message="Consultar CF-MEMBER-IVALO", attachments=(attachment("foreign"),))
    )
    assert foreign.intent == Intent.FOREIGN and foreign.model_calls == ()
    assert not runtime.repository.read(scope).documents and not runtime.repository.read(scope).facts


def test_model_cannot_route_question_into_claim_mutation(assembled, scope):
    runtime, create = assembled
    create().turn(scope, TurnInput(confirm_member=True, attachments=(attachment("receipt"),)))
    before = runtime.repository.read(scope)
    model = ScriptedProvider([("intent", ModelReply('{"intent":"continue"}'))])
    result = create(model).turn(scope, TurnInput(message="O que exige a política hipotética?"))
    assert result.intent == Intent.CLARIFY
    assert tuple(stage.node for stage in result.trace) == ("interpret", "respond", "validate")
    assert runtime.repository.read(scope) == before


def test_outage_is_explained_after_a_knowledge_turn(assembled, scope):
    runtime, create = assembled
    flow = create()
    runtime.integrations.client.history_timeout = True
    problem = flow.turn(scope, full_request())
    assert "histórico" in problem.message
    flow.turn(
        scope,
        TurnInput(
            message="Qual é a política de coparticipação de Canopy para ferramentas em 2032-09-11?"
        ),
    )
    amount = flow.turn(scope, TurnInput(message="Quanto vou receber?"))
    assert "histórico" in amount.message and amount.amount is None
    runtime.integrations.client.history_timeout = False
    assert flow.turn(scope, TurnInput(continue_claim=True)).amount == "112.80"


def test_generation_discards_stale_decision_after_concurrent_correction(assembled, scope):
    runtime, create = assembled
    flow = create()
    assert flow.turn(scope, full_request()).outcome == "APPROVED"

    class ConcurrentProvider(SimulatedProvider):
        def complete(self, task, context, schema):
            if task == "answer":
                current = runtime.repository.read(scope)
                runtime.core.challenge(scope, FactField.AMOUNT_PAID, current.evidence_revision)
            return super().complete(task, context, schema)

    result = create(ConcurrentProvider()).turn(
        scope, TurnInput(message="Por que o valor não é integral?")
    )
    assert result.amount is None and result.outcome is None and result.citations == ()
    assert result.trace[-1].reasons == ("STALE",)
    assert "112.80" not in result.message
    assert runtime.repository.read(scope).decision is None


def test_writer_refuses_revocation_between_gate_and_commit(assembled, scope, monkeypatch):
    runtime, create = assembled
    write = runtime.core.writer.write

    def intervene(claim, permit):
        current = runtime.repository.read(scope)
        runtime.core.challenge(scope, FactField.AMOUNT_PAID, current.evidence_revision)
        return write(claim, permit)

    monkeypatch.setattr(runtime.core.writer, "write", intervene)
    result = create().turn(scope, full_request())
    assert "gate" in {stage.node for stage in result.trace}
    assert result.outcome is None and result.amount is None
    assert runtime.repository.read(scope).decision is None
    assert not runtime.repository._db.reservations


def test_llm_extraction_cannot_promote_unverified_candidate(assembled, scope):
    runtime, create = assembled
    fields = json.loads(attachment("receipt"))["fields"]
    for item in fields:
        item["page"] = 1
        if item["field"] == "amount_paid":
            item["text"] = "9000.00"
    model = ScriptedProvider([("document_candidates", ModelReply(json.dumps({"fields": fields})))])
    result = create(model, extraction=True).turn(scope, full_request())
    assert result.amount is None and result.outcome is None
    assert not runtime.repository.read(scope).facts
    assert "9000" not in result.message and model.calls == ["document_candidates"]


def test_ineligible_claim_uses_not_applicable_then_gate(assembled, scope):
    runtime, create = assembled
    data = json.loads(attachment("receipt"))
    next(f for f in data["fields"] if f["field"] == "purpose")["text"] = "resale"
    result = create().turn(
        scope,
        TurnInput(
            confirm_member=True, attachments=(json.dumps(data).encode(), attachment("support"))
        ),
    )
    assert result.outcome == "DENIED" and result.amount is None
    assert next(node for node in result.trace if node.node == "calculate").reasons == (
        "NOT_APPLICABLE",
    )
    assert not runtime.repository._db.reservations
