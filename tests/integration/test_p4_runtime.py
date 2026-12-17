"""Exercise the real P4 boundaries, from synthetic attachments through SQLite and MCP."""

import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import date
from decimal import Decimal
from threading import Barrier

import pytest

from app.documents.lifecycle import FixtureExtractor, SessionRef
from app.documents.service import DocumentService
from app.domain.context import ClaimHistory, HistoryEntry
from app.domain.failures import BoundaryFailure
from app.domain.types import (
    EligibilityVerdict,
    IdentityStatus,
    NotReady,
    SafetyError,
    StaleArtifact,
    UntrustedArtifact,
)
from app.integrations.contracts import HistoryRequest, MemberRequest, ReviewRequest
from app.integrations.mcp import MCPClient
from app.integrations.provider import SyntheticProvider
from app.integrations.reviews import ReviewStore
from app.integrations.service import IntegrationService
from app.policy.registry import PolicyRegistry
from app.policy.retrieval_boundary import resolve_claim_policy
from app.runtime.core import ClaimCore
from app.runtime.synthetic import open_synthetic_runtime
from app.state.durable import DurableRepository
from ingest.parser import parse_directory
from mcp_server.claimflow_mcp.server import PROTOCOL, MCPServer
from tests.conftest import ROOT, prepare, ready

DATA = ROOT / "synthetic_data"
DATASET = DATA / "integrations.json"
DAY = date(2032, 4, 7)
PRIMARY = "CF-DOC-VEXA-RECEIPT"
SUPPORT = "CF-DOC-VEXA-ATTEND"


def fixture(seed=PRIMARY, **changes):
    source = json.loads((DATA / "documents" / (seed + ".json")).read_text(encoding="utf-8"))
    return json.dumps(source | changes).encode()


def own(scope):
    return SessionRef(principal_id=scope.principal_id, session_id=scope.session_id)


def revision(core, scope):
    return core.repository.read(scope).evidence_revision


class LocalTools:
    """Typed provider with the same JSON boundary for deterministic fault injection."""

    def __init__(self, tmp_path, fault="none"):
        self.provider = SyntheticProvider(DATASET, fault)
        self.reviews = ReviewStore(tmp_path / "reviews.sqlite")
        self.revision = self.provider.revision
        self.lose_response = False

    def call(self, scope, operation, request_json):
        if operation == "get_member":
            return self.provider.get_member(
                MemberRequest.model_validate_json(request_json)
            ).model_dump_json()
        if operation == "get_claim_history":
            return self.provider.get_claim_history(
                HistoryRequest.model_validate_json(request_json)
            ).model_dump_json()
        return self.reviews.open(
            ReviewRequest.model_validate_json(request_json), lose_response=self.lose_response
        ).model_dump_json()


def test_real_stdio_and_restart_keep_decision_and_reservation(tmp_path, scope):
    registry = PolicyRegistry(parse_directory(ROOT / "policies/corpus"))
    args = dict(
        database=tmp_path / "state.sqlite",
        dataset=DATASET,
        review_database=tmp_path / "reviews.sqlite",
    )
    owner = own(scope)
    review_scope = replace(scope, claim_id="review-claim")
    with open_synthetic_runtime(registry, **args) as runtime:
        repo = runtime.repository
        repo.create(scope)
        assert runtime.documents.intake(owner, fixture(SUPPORT)) == SUPPORT
        assert runtime.documents.intake(owner, fixture()) == PRIMARY
        assert runtime.documents.reconcile(owner, scope, 0) == ()
        assert not repo.read(scope).candidates
        assert {view.lifecycle for view in runtime.documents.views(owner)} == {"UNBOUND"}
    with open_synthetic_runtime(registry, **args) as runtime:
        repo, core, documents, integrations = (
            runtime.repository,
            runtime.core,
            runtime.documents,
            runtime.integrations,
        )
        assert integrations.refresh_member(scope, DAY, 0).status == "FOUND"
        assert integrations.refresh_history(scope, DAY.year).entries == ()
        receipts = documents.reconcile(owner, scope, revision(core, scope))
        assert {receipt.document_id for receipt in receipts} == {PRIMARY, SUPPORT}
        assert all(receipt.status == "VALID" for receipt in receipts)
        prior = repo.read(scope)
        assert len(prior.candidates) == 4 and not prior.facts
        assert documents.reconcile(owner, scope, prior.evidence_revision) == receipts
        assert repo.read(scope) == prior
        with pytest.raises(NotReady):
            core.assessment.resolve_policy(scope)
        assert len(documents.promote(owner, scope, PRIMARY, prior.evidence_revision)) == 4
        authority = registry.reconcile(())
        with pytest.raises(SafetyError):
            resolve_claim_policy(core, scope, registry, replace(authority))
        resolution = resolve_claim_policy(core, scope, registry, authority)
        assert resolution.resolution.context.service_date == DAY
        assessment = core.assessment.assess(scope)
        assert assessment.verdict is EligibilityVerdict.ELIGIBLE
        trace = core.assessment.calculate(scope).trace
        assert trace is not None
        permit = core.gate.authorize(scope)
        checkpoint = repo.checkpoint(scope)
        repo.create(review_scope)
        protocol = integrations.open_review(review_scope, "IDENTITY_UNRESOLVED", 0).protocol
        assert protocol.startswith("CF-REVIEW-")
    with open_synthetic_runtime(registry, **args) as runtime:
        repo, core = runtime.repository, runtime.core
        assert repo.resume_checkpoint(scope, checkpoint.checkpoint_id).authorization == permit
        with pytest.raises(UntrustedArtifact):
            core.writer.write(scope, permit)
        with pytest.raises(SafetyError):
            repo.authorization(replace(scope, claim_id="missing"), permit.header.receipt_id)
        stored = repo.authorization(scope, permit.header.receipt_id)
        decision = core.writer.write(scope, stored)
        assert decision.amount == trace.final_amount
        assert (
            runtime.integrations.confirmed_review(review_scope, "IDENTITY_UNRESOLVED") == protocol
        )
    with open_synthetic_runtime(registry, **args) as runtime:
        repo, core = runtime.repository, runtime.core
        stored = repo.authorization(scope, permit.header.receipt_id)
        assert core.writer.write(scope, stored) == decision
        assert repo._db.reservations == {
            scope.claim_id: (scope.member_id, DAY.year, decision.amount)
        }
        runtime.documents.unbind(owner, scope, PRIMARY, revision(core, scope))
        assert not repo.read(scope).documents and not repo.read(scope).facts
        with pytest.raises(StaleArtifact):
            core.writer.write(scope, stored)
        with pytest.raises(StaleArtifact):
            repo.resume_checkpoint(scope, checkpoint.checkpoint_id)
        assert repo._db.reservations[scope.claim_id][-1] == decision.amount


def test_session_isolation_mismatch_and_explicit_links(core, scope, tmp_path):
    repo = core.repository
    service = DocumentService(core)
    integrations = IntegrationService(core, LocalTools(tmp_path))
    owner = own(scope)
    outsider = owner.model_copy(update={"session_id": "foreign"})
    repo.create(scope)
    integrations.refresh_member(scope, DAY, 0)
    mismatch = "CF-DOC-THIRD-PARTY"
    incomplete = "CF-DOC-NAME-MISSING"
    wrong_event = "CF-DOC-INCORRECT-EVENT"
    service.intake(owner, fixture(member_id="CF-MEMBER-IVALO", document_id=mismatch))
    service.intake(owner, fixture(member_name=None, document_id=incomplete))
    service.intake(
        owner, fixture(SUPPORT, service_event_id="CF-SERVICE-OTHER", document_id=wrong_event)
    )
    service.intake(owner, fixture(SUPPORT))
    service.intake(owner, fixture())
    assert service.intake(owner, fixture(document_id="CF-DOC-DUPLICATE")) == PRIMARY
    assert service.views(outsider) == ()
    with pytest.raises(SafetyError, match="does not own"):
        service.bind(outsider, PRIMARY, scope, revision(core, scope), primary=True)
    for doc_id, identity in [
        (mismatch, IdentityStatus.MISMATCH),
        (incomplete, IdentityStatus.INCONCLUSIVE),
    ]:
        receipt = service.bind(owner, doc_id, scope, revision(core, scope), primary=True)
        assert receipt.identity is identity and receipt.status != "VALID"
    assert repo.read(scope).member.member_id == scope.member_id
    assert not repo.read(scope).documents
    with pytest.raises(SafetyError, match="Unknown or foreign"):
        service.bind(owner, "CF-DOC-UNKNOWN", scope, revision(core, scope), primary=True)
    with pytest.raises(SafetyError, match="mismatch"):
        service.link(owner, wrong_event, PRIMARY, service.session_version(owner))
    with pytest.raises(SafetyError, match="cycles"):
        service.link(owner, PRIMARY, SUPPORT, service.session_version(owner))
    with pytest.raises(SafetyError, match="Stale document"):
        service.link(owner, SUPPORT, PRIMARY, 0)
    with pytest.raises(SafetyError, match="current primary"):
        service.bind(owner, SUPPORT, scope, revision(core, scope))
    receipts = service.reconcile(owner, scope, revision(core, scope))
    assert {r.document_id for r in receipts} == {PRIMARY, SUPPORT}
    assert all(
        v.lifecycle == "UNBOUND"
        for v in service.views(owner)
        if v.document_id in {mismatch, incomplete, wrong_event}
    )
    assert all(not v.verified_fact_ids for v in service.views(owner))


def test_ambiguous_primary_and_receipt_deduplication(core, scope, tmp_path):
    service = DocumentService(core)
    integrations = IntegrationService(core, LocalTools(tmp_path))
    other = replace(scope, session_id="other-session", claim_id="other-claim")
    for claim in (scope, other):
        core.repository.create(claim)
        integrations.refresh_member(claim, DAY, 0)
        service.intake(own(claim), fixture())
    service.intake(own(scope), fixture(document_id="CF-DOC-SECOND", receipt_id="CF-RECEIPT-B"))
    with pytest.raises(BoundaryFailure, match="AMBIGUOUS_PRIMARY"):
        service.reconcile(own(scope), scope, revision(core, scope))
    assert not core.repository.read(scope).documents
    service.bind(own(scope), PRIMARY, scope, revision(core, scope), primary=True)
    with pytest.raises(SafetyError, match="Unbind"):
        service.bind(own(scope), "CF-DOC-SECOND", scope, revision(core, scope), primary=True)
    with pytest.raises(BoundaryFailure, match="DUPLICATE_RECEIPT"):
        service.reconcile(own(other), other, revision(core, other))
    assert not core.repository.read(other).documents


def test_document_replacement_revokes_unconsumed_permit(core, scope, tmp_path):
    service = DocumentService(core)
    integrations = IntegrationService(core, LocalTools(tmp_path))
    owner = own(scope)
    core.repository.create(scope)
    integrations.refresh_member(scope, DAY, 0)
    integrations.refresh_history(scope, DAY.year)
    service.intake(owner, fixture())
    service.intake(owner, fixture(SUPPORT))
    service.reconcile(owner, scope, revision(core, scope))
    service.promote(owner, scope, PRIMARY, revision(core, scope))
    ready(core, scope)
    permit = core.gate.authorize(scope)
    with pytest.raises(BoundaryFailure, match="INVALID_DOCUMENT"):
        service.intake(owner, fixture(decision="APPROVED"))
    with pytest.raises(SafetyError, match="reused"):
        service.intake(owner, fixture(issue_date="2032-04-09"))
    assert core.repository.read(scope).authorization is permit
    service.unbind(owner, scope, PRIMARY, revision(core, scope))
    fields = json.loads(fixture())["fields"]
    for field in fields:
        if field["field"] == "amount_paid":
            field["text"] = "154.25"
    corrected = service.intake(owner, fixture(document_id="CF-DOC-CORRECTION", fields=fields))
    service.bind(owner, corrected, scope, revision(core, scope), primary=True)
    with pytest.raises(StaleArtifact):
        core.writer.write(scope, permit)
    assert not core.repository.read(scope).facts
    assert not core.repository._db.reservations
    with pytest.raises(NotReady):
        core.gate.authorize(scope)


@pytest.mark.parametrize("durable", [False, True])
def test_failed_promotion_rolls_back_any_earlier_fact(core, scope, corpus, tmp_path, durable):
    repo = (
        DurableRepository.sqlite(tmp_path / "state.sqlite", corpus) if durable else core.repository
    )
    core = ClaimCore(repo)

    class WrongExtractor(FixtureExtractor):
        def extract(self, source, version):
            candidates = super().extract(source, version)
            return (*candidates[:-1], candidates[-1].model_copy(update={"raw_value": "resale"}))

    try:
        service = DocumentService(core, WrongExtractor())
        repo.create(scope)
        IntegrationService(core, LocalTools(tmp_path)).refresh_member(scope, DAY, 0)
        service.intake(own(scope), fixture())
        service.reconcile(own(scope), scope, revision(core, scope))
        snapshot = repo.read(scope)
        with pytest.raises(SafetyError, match="exact source"):
            service.promote(own(scope), scope, PRIMARY, snapshot.evidence_revision)
        assert repo.read(scope) == snapshot
        assert not repo._db.receipts
    finally:
        if isinstance(repo, DurableRepository):
            repo.close()


def test_history_errors_and_all_ten_member_roles(core, scope, tmp_path):
    client = LocalTools(tmp_path)
    integrations = IntegrationService(core, client)
    members = {m.member_id: m for m in client.provider.data.members}
    assert len(members) == 10
    for member_id in members:
        role = member_id.rsplit("-", 1)[-1]
        claim = replace(scope, claim_id=role, member_id=member_id)
        before = core.repository.create(claim)
        response = integrations.refresh_member(claim, date(2032, 7, 1), before.evidence_revision)
        assert response.status == {"ORU": "INACTIVE", "REXO": "PARTIAL"}.get(role, "FOUND")
        if role == "REXO":
            assert core.repository.read(claim).member is None
        if role == "UMI":
            with pytest.raises(BoundaryFailure, match="MCP_UNAVAILABLE"):
                integrations.refresh_history(claim, DAY.year)
            assert (member_id, DAY.year) not in core.repository._db.histories
        else:
            entries = integrations.refresh_history(claim, DAY.year, page_size=1).entries
            assert sum((e.reimbursed for e in entries), Decimal(0)) == {
                "ZERU": Decimal("653.00"),
                "TALVI": Decimal("91.45"),
            }.get(role, 0)
            assert integrations.refresh_history(claim, DAY.year, page_size=2).entries == entries
    core.repository.create(scope)
    client.provider.fault = "timeout"
    with pytest.raises(BoundaryFailure, match="MCP_TIMEOUT"):
        integrations.refresh_member(scope, DAY, 0)
    client.provider.fault = "partial"
    with pytest.raises(BoundaryFailure, match="HISTORY_INCOMPLETE"):
        integrations.refresh_history(scope, 2032)
    client.provider.fault = "none"
    with pytest.raises(BoundaryFailure, match="HISTORY_NOT_FOUND"):
        integrations.refresh_history(scope, 2033)


def test_lost_review_response_replays_after_restart(scope, corpus, tmp_path):
    path = tmp_path / "state.sqlite"
    repo = DurableRepository.sqlite(path, corpus)
    tools = LocalTools(tmp_path)
    service = IntegrationService(ClaimCore(repo), tools)
    repo.create(scope)
    tools.lose_response = True
    try:
        with pytest.raises(BoundaryFailure, match="UNKNOWN_WRITE_OUTCOME"):
            service.open_review(scope, "IDENTITY_UNRESOLVED", 0)
        assert service.confirmed_review(scope, "IDENTITY_UNRESOLVED") is None
    finally:
        repo.close()
    reopened = DurableRepository.sqlite(path, corpus)
    try:
        tools = LocalTools(tmp_path)
        service = IntegrationService(ClaimCore(reopened), tools)
        result = service.open_review(scope, "IDENTITY_UNRESOLVED", 0)
        assert service.confirmed_review(scope, "IDENTITY_UNRESOLVED") == result.protocol
        retry = result.request.model_copy(update={"idempotency_key": "other"})
        assert tools.reviews.open(retry).protocol == result.protocol
        with pytest.raises(BoundaryFailure, match="IDEMPOTENCY_CONFLICT"):
            tools.reviews.open(retry.model_copy(update={"revision": 1}))
        with pytest.raises(BoundaryFailure, match="IDEMPOTENCY_CONFLICT"):
            tools.reviews.open(
                retry.model_copy(update={"idempotency_key": "new", "evidence_refs": ("modified",)})
            )
        assert reopened.read(scope).decision is None
        with ThreadPoolExecutor(max_workers=4) as pool:
            retries = list(pool.map(lambda _: tools.reviews.open(retry), range(8)))
        assert {r.protocol for r in retries} == {result.protocol}
    finally:
        reopened.close()


def test_two_sqlite_writers_cannot_consume_same_allowance(scope, corpus, tmp_path):
    path = tmp_path / "state.sqlite"
    first = DurableRepository.sqlite(path, corpus)
    second = DurableRepository.sqlite(path, corpus)
    a, b = ClaimCore(first), ClaimCore(second)
    other = replace(scope, session_id="another-session", claim_id="another-claim")
    try:
        prepare(a, scope, amount="920.00")
        prepare(b, other, amount="920.00")
        first.update_history(
            ClaimHistory(
                scope.member_id,
                DAY.year,
                "almost-used",
                (HistoryEntry("settled-elsewhere", DAY, Decimal("1643.85")),),
                True,
            )
        )
        ready(a, scope)
        ready(b, other)
        permit_a, permit_b = a.gate.authorize(scope), b.gate.authorize(other)
        start = Barrier(2)

        def commit(core, claim, permit):
            start.wait(timeout=10)
            try:
                return core.writer.write(claim, permit)
            except StaleArtifact:
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            left = pool.submit(commit, a, scope, permit_a)
            right = pool.submit(commit, b, other, permit_b)
            records = [r for r in [left.result(), right.result()] if r is not None]
        assert len(records) == 1
        winner = records[0].header.scope
        assert first.read(winner).decision == records[0]
        assert len(first._db.reservations) == 1
        pending = other if winner == scope else scope
        assert first.read(pending).authorization is None
        ready(a, pending)
        assert records[0].amount == Decimal("100.00")
        assert a.gate.authorize(pending).amount is None
    finally:
        first.close()
        second.close()


def test_server_negotiation_schema_and_owned_scope(scope, tmp_path):
    tools = LocalTools(tmp_path)
    server = MCPServer(tools.provider, tools.reviews, scope)

    def rpc(method, params=None, *, notification=False):
        request = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notification:
            request["id"] = 1
        return server.handle(json.dumps(request))

    assert server.handle("!")["error"]["code"] == -32700
    assert server.handle("[]")["error"]["code"] == -32600
    assert rpc("ping")["result"] == {}
    assert rpc("tools/list")["error"]["code"] == -32002
    assert rpc("initialize")["error"]["code"] == -32602
    params = {
        "protocolVersion": "unsupported",
        "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"},
    }
    assert rpc("initialize", params)["result"]["protocolVersion"] == PROTOCOL
    assert rpc("initialize", params)["error"]["code"] == -32600
    assert rpc("notifications/initialized", notification=True) is None
    tools = rpc("tools/list")["result"]["tools"]
    assert {t["name"] for t in tools} == {"get_member", "get_claim_history", "open_review_case"}
    assert all("inputSchema" in tool and "outputSchema" in tool for tool in tools)
    assert rpc("tools/call", {"name": "unknown"})["error"]["code"] == -32602
    assert rpc("tools/call", {"name": "get_member", "arguments": []})["error"]["code"] == -32602
    args = {"member_id": "CF-MEMBER-IVALO", "as_of_date": DAY.isoformat()}
    denied = rpc("tools/call", {"name": "get_member", "arguments": args})["result"]
    assert denied["isError"] and "UNAUTHORIZED" in denied["content"][0]["text"]
    assert rpc("tools/call", {"name": "get_member"})["error"]["code"] == -32602
    assert rpc("other")["error"]["code"] == -32601


@pytest.mark.parametrize(
    "alter",
    [
        {"member_id": "CF-MEMBER-IVALO"},
        {"currency": "USD"},
        {
            "entries": [
                {
                    "claim_id": "made-up",
                    "service_date": "2031-12-31",
                    "benefit_code": "CF-LEARN",
                    "reimbursed": "12.00",
                    "status": "SETTLED",
                }
            ]
        },
        {
            "entries": [
                {
                    "claim_id": "made-up",
                    "service_date": "2032-12-31",
                    "benefit_code": "CF-LEARN",
                    "reimbursed": "12.00",
                    "status": "IN_REVIEW",
                }
            ]
        },
        {"complete": True, "next_cursor": "more"},
        {"complete": 1},
        {"verified": True},
        {"provenance": {"source_revision": "old"}},
    ],
)
def test_malformed_history_cannot_install_zero_usage(core, scope, tmp_path, alter):
    class Malformed(LocalTools):
        def call(self, scope, operation, request_json):
            response = json.loads(super().call(scope, operation, request_json))
            return json.dumps(response | alter)

    core.repository.create(scope)
    service = IntegrationService(core, Malformed(tmp_path))
    with pytest.raises(BoundaryFailure, match="MALFORMED_OR_STALE_RESPONSE"):
        service.refresh_history(scope, DAY.year)
    assert not core.repository._db.histories


def test_mcp_read_error_survives_real_stdio(scope, tmp_path):
    client = MCPClient(DATASET, tmp_path / "reviews.sqlite")
    umi = replace(scope, member_id="CF-MEMBER-UMI")
    request = HistoryRequest(member_id=umi.member_id, benefit_year=DAY.year)
    with pytest.raises(BoundaryFailure, match="MCP_UNAVAILABLE"):
        client.call(umi, "get_claim_history", request.model_dump_json())
    with pytest.raises(BoundaryFailure, match="UNAUTHORIZED"):
        client.call(scope, "get_claim_history", request.model_dump_json())


def test_stale_source_and_evidence_correction_revoke_permit(core, scope, tmp_path):
    prepare(core, scope)
    old = LocalTools(tmp_path)
    service = IntegrationService(core, old)
    ready(core, scope)
    permit = core.gate.authorize(scope)
    newer = LocalTools(tmp_path)
    newer.revision = "new-source"
    IntegrationService(core, newer)
    state = core.repository.read(scope)
    assert state.member is None and not state.facts
    assert not core.repository._db.histories
    with pytest.raises(StaleArtifact):
        core.writer.write(scope, permit)
    with pytest.raises(BoundaryFailure, match="STALE_SOURCE_HEAD"):
        service.refresh_history(scope, DAY.year)


@pytest.mark.parametrize(
    ("member", "when", "benefit", "kind", "reason"),
    [
        ("WELO", "2032-04-07", "CF-ADAPT", "ADAPTATION_NOTE", "HUMAN_REVIEW"),
        ("VEXA", "2032-10-19", "CF-TOOL", "TOOL_COMPLETION_CERTIFICATE", "POLICY_GAP"),
    ],
)
def test_policy_review_is_durable_but_never_authorizes(
    scope, tmp_path, member, when, benefit, kind, reason
):
    registry = PolicyRegistry(parse_directory(ROOT / "policies/corpus"))
    repo = DurableRepository.sqlite(tmp_path / "state.sqlite", registry.corpus)
    core = ClaimCore(repo)
    scope = replace(scope, member_id="CF-MEMBER-" + member)
    owner = own(scope)
    name = "Synthetic Member " + member.title()
    try:
        repo.create(scope)
        service = IntegrationService(core, LocalTools(tmp_path))
        documents = DocumentService(core)
        with pytest.raises(SafetyError, match="requires a current assessment"):
            service.open_review(scope, reason, 0)
        service.refresh_member(scope, date.fromisoformat(when), 0)
        service.refresh_history(scope, DAY.year)
        fields = [
            {"field": field, "text": value}
            for field, value in [
                ("amount_paid", "627.55"),
                ("service_date", when),
                ("benefit_code", benefit),
                ("purpose", "personal_workshop"),
            ]
        ]
        document = {"member_name": name, "member_id": scope.member_id, "issue_date": when}
        documents.intake(owner, fixture(**document, fields=fields))
        documents.intake(owner, fixture(SUPPORT, **document, kind=kind))
        documents.reconcile(owner, scope, revision(core, scope))
        documents.promote(owner, scope, PRIMARY, revision(core, scope))
        resolve_claim_policy(core, scope, registry, registry.reconcile(()))
        assert core.assessment.assess(scope).verdict is EligibilityVerdict.REVIEW_REQUIRED
        with pytest.raises(NotReady):
            core.gate.authorize(scope)
        current = revision(core, scope)
        result = service.open_review(scope, reason, current)
        assert service.confirmed_review(scope, reason) == result.protocol
        assert revision(core, scope) == current
        assert repo.read(scope).decision is None and not repo._db.reservations
        documents.unbind(owner, scope, PRIMARY, current)
        assert service.confirmed_review(scope, reason) is None
    finally:
        repo.close()
