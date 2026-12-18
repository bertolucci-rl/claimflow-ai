"""Test the public HTTP boundary without bypassing the claim graph."""

import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi.testclient import TestClient

from app.agents.provider import ModelReply
from app.agents.simulated import ScriptedProvider, SimulatedProvider
from app.api.config import Settings
from app.api.main import create_app
from app.domain.failures import BoundaryFailure, FailureDisposition
from app.domain.types import FactField
from evals.conversation.run import FixtureClient, attachment

JSON = {"Content-Type": "application/json"}


def new(client: TestClient, member: str = "CF-MEMBER-VEXA") -> str:
    response = client.post("/sessions", json={"member_id": member})
    assert response.status_code == 201, response.text
    assert (
        "HttpOnly" in response.headers.get("set-cookie", "") or "claimflow_owner" in client.cookies
    )
    return "/sessions/" + response.json()["session_id"]


def upload(client: TestClient, session: str, kind: str, *, replacing: bool = False):
    result = client.post(
        f"{session}/documents",
        params={"replace_primary": replacing},
        content=attachment(kind),
        headers=JSON,
    )
    assert result.status_code == 200, result.text
    return result.json()


def identify(client: TestClient, session: str):
    return client.post(session + "/messages", json={"confirm_member": True}).json()


def adjudicate(client: TestClient, session: str) -> None:
    upload(client, session, "receipt")
    upload(client, session, "support")
    assert identify(client, session)["session"]["decision"]["amount"] == "112.80"


@pytest.fixture
def http(tmp_path):
    app = create_app(
        Settings(state_root=tmp_path), tools=FixtureClient(tmp_path / "reviews.sqlite")
    )
    with TestClient(app) as client:
        yield client


def test_health_readiness_static_openapi_and_catalog(http):
    assert http.get("/health").json() == {"status": "ok"}
    assert http.get("/ready").json() == {
        "status": "ready",
        "retrieval": "fixture",
        "mode": "offline",
    }
    assert "ClaimFlow AI" in http.get("/").text
    assert "default-src 'self'" in http.get("/").headers["content-security-policy"]
    schema = http.get("/openapi.json").json()
    assert "DocumentUpload" in schema["components"]["schemas"]
    assert schema["paths"]["/sessions/{session_id}/documents"]["post"]["requestBody"]["required"]
    assert http.get("/docs").status_code == 200
    assert "CF-MEMBER-WELO" in http.get("/members").json()["members"]
    assert (
        http.get("/fixtures/CF-DOC-VEXA-RECEIPT.json").headers["content-type"] == "application/json"
    )
    assert http.get("/fixtures/unknown.json").status_code == 404


def test_ready_fails_closed_when_dependencies_are_missing(tmp_path):
    settings = Settings(state_root=tmp_path, dataset=tmp_path / "absent.json")
    with TestClient(create_app(settings)) as client:
        assert client.get("/health").is_success
        assert client.get("/ready").status_code == 503
        assert client.post("/sessions", json={"member_id": "CF-MEMBER-VEXA"}).status_code == 503


def test_actual_stdio_preserves_http_session_after_restart(tmp_path):
    settings = Settings(state_root=tmp_path, mcp_timeout=20)
    with TestClient(create_app(settings)) as client:
        session = new(client)
        pre = upload(client, session, "receipt")
        assert (
            pre["session"]["facts"] == []
            and pre["session"]["documents"][0]["lifecycle"] == "UNBOUND"
        )
        assert "quarentena" in pre["turn"]["answer"]
        upload(client, session, "support")
        after = identify(client, session)["session"]
        assert after["decision"] == {"outcome": "APPROVED", "amount": "112.80", "currency": "XCU"}
        assert after["calculation"]["final_amount"] == "112.80"
        assert {item["field"] for item in after["facts"]} == {
            "service_date",
            "amount_paid",
            "benefit_code",
            "purpose",
        }
        assert after["policy"]["reference_date"] == "2032-04-07"
        operations = client.get(session + "/trace").json()["turns"][-1]["mcp_calls"]
        assert [op["operation"] for op in operations] == ["get_member", "get_claim_history"]
        cookies = dict(client.cookies)
    with TestClient(create_app(settings), cookies=cookies) as resumed:
        assert resumed.get(session).json()["decision"] == after["decision"]
        turn = resumed.post(
            session + "/messages", json={"message": "Por que o valor não é integral?"}
        ).json()["turn"]
        assert "13%" in turn["answer"] and turn["citations"] == ["CF-P-CHARTER/finances"]


def test_cookie_isolation_including_traces_and_no_internal_state(tmp_path):
    app = create_app(
        Settings(state_root=tmp_path), tools=FixtureClient(tmp_path / "reviews.sqlite")
    )
    with TestClient(app) as alice, TestClient(app) as bob:
        session = new(alice)
        other = new(bob, "CF-MEMBER-WELO")
        assert other != session and len(alice.get("/sessions").json()["sessions"]) == 1
        adjudicate(alice, session)
        assert bob.get(session).status_code == bob.get(session + "/trace").status_code == 404
        assert (
            bob.post(session + "/messages", json={"message": "Quanto receberei?"}).status_code
            == 404
        )
        assert (
            bob.post(
                session + "/documents", content=attachment("receipt"), headers=JSON
            ).status_code
            == 404
        )
        for response in (alice.get(session), alice.get(session + "/trace")):
            for key in (
                '"authorization"',
                '"dependencies"',
                '"payload_json"',
                '"raw_value"',
                '"request_fingerprint"',
            ):
                assert key not in response.text
            assert response.headers["cache-control"] == "no-store"
        assert "CF-MEMBER-WELO" not in alice.get(session).text


@pytest.mark.parametrize(
    ("content", "headers", "suffix", "status"),
    [
        (b"{", JSON, "/documents", 422),
        (b"[]", JSON, "/documents", 422),
        (b'{"document_id":"a","document_id":"b"}', JSON, "/documents", 422),
        (b'{"file":"../../escape.sqlite"}', JSON, "/documents", 422),
        (b"z" * 65_537, JSON, "/documents", 413),
        (b"{}", {"Content-Type": "text/plain"}, "/documents", 415),
        (b'{"message":"oi"}', {**JSON, "Origin": "https://other.example"}, "/messages", 403),
        (b'{"message":"oi"}', {**JSON, "Sec-Fetch-Site": "cross-site"}, "/messages", 403),
        (b'{"decision":"APPROVED"}', JSON, "/messages", 422),
        (b'{"message":""}', JSON, "/messages", 422),
        (json.dumps({"message": "a" * 2001}).encode(), JSON, "/messages", 422),
    ],
    ids=[
        "bad-json",
        "array",
        "duplicate",
        "traversal",
        "oversized",
        "media-type",
        "origin",
        "fetch-site",
        "injected-state",
        "empty",
        "message-limit",
    ],
)
def test_invalid_requests_leave_case_untouched(http, content, headers, suffix, status):
    session = new(http)
    result = http.post(session + suffix, content=content, headers=headers)
    assert result.status_code == status
    assert "detail" in result.json()
    view = http.get(session).json()
    assert view["revision"] == 0 and view["decision"] is None and view["messages"] == []


def test_chunked_upload_is_limited_and_host_rebinding_is_rejected(http):
    session = new(http)
    collected = http.post(
        session + "/documents", content=iter([b"z" * 32_768, b"x" * 32_769]), headers=JSON
    )
    assert collected.status_code == 413
    assert http.get("/health", headers={"Host": "other.example"}).status_code == 400
    assert http.get("/sessions/invalid").status_code == 422
    assert http.post("/sessions", json={"member_id": "CF-MEMBER-UNKNOWN"}).status_code == 422
    assert http.get("/fixtures/%2e%2e%2fREADME.md").status_code == 404


def test_correction_masks_previous_financial_response_and_blocks_replay(http):
    session = new(http)
    adjudicate(http, session)
    invalid = upload(http, session, "invalid", replacing=True)
    assert invalid["session"]["decision"]["amount"] == "112.80"
    changed = upload(http, session, "correction", replacing=True)
    assert changed["session"]["decision"] is None
    assert changed["session"]["superseded_decisions"] == 1
    assert any(turn["stale"] for turn in changed["session"]["messages"])
    assert "112.80" not in json.dumps(changed)
    assert http.get(session + "/trace").json()["turns"][-1]["stages"]


def test_http_validates_again_after_graph_publication(http, monkeypatch):
    session = new(http)
    adjudicate(http, session)
    runtime = http.app.state.sessions.runtime
    original = runtime.flow.turn

    def intervene(scope, request):
        result = original(scope, request)
        current = runtime.core.repository.read(scope)
        runtime.core.core.challenge(scope, FactField.AMOUNT_PAID, current.evidence_revision)
        return result

    monkeypatch.setattr(runtime.flow, "turn", intervene)
    response = http.post(session + "/messages", json={"message": "Quanto receberei?"}).json()
    assert response["session"]["decision"] is None and response["turn"]["stale"]
    assert "112.80" not in json.dumps(response)


def test_recoverable_mcp_and_provider_failures(tmp_path):
    client = FixtureClient(tmp_path / "reviews.sqlite")
    policy = ScriptedProvider(
        [
            ("intent", BoundaryFailure("MODEL_TIMEOUT", FailureDisposition.RETRYABLE)),
            ("intent", ModelReply('{"intent":"continue","invented":true}')),
        ]
    )
    app = create_app(Settings(state_root=tmp_path), tools=client, provider=policy)
    with TestClient(app) as http:
        session = new(http)
        upload(http, session, "receipt")
        upload(http, session, "support")
        client.history_timeout = True
        assert identify(http, session)["session"]["decision"] is None
        failed = http.post(session + "/messages", json={"message": "Pode retomar?"}).json()
        assert failed["turn"]["intent"] == "clarify" and failed["session"]["decision"] is None
        model_calls = http.get(session + "/trace").json()["turns"][-1]["model_calls"]
        assert len(model_calls) == 2
        client.history_timeout = False
        result = http.post(session + "/messages", json={"continue_claim": True}).json()
        assert result["session"]["decision"]["amount"] == "112.80"


def test_overlapping_turn_returns_conflict_without_double_execution(tmp_path):
    entered, release = Event(), Event()

    class BlockingProvider(SimulatedProvider):
        def complete(self, task, context, schema):
            if task == "intent":
                entered.set()
                assert release.wait(10)
            return super().complete(task, context, schema)

    app = create_app(
        Settings(state_root=tmp_path),
        tools=FixtureClient(tmp_path / "reviews.sqlite"),
        provider=BlockingProvider(),
    )
    with TestClient(app) as http, ThreadPoolExecutor(max_workers=2) as pool:
        session = new(http)
        sender = pool.submit(http.post, session + "/messages", json={"message": "O que falta?"})
        try:
            assert entered.wait(8)
            conflict = http.post(session + "/messages", json={"confirm_member": True})
            assert conflict.status_code == 409
        finally:
            release.set()
        assert sender.result(timeout=15).is_success
        assert len(http.get(session + "/trace").json()["turns"]) == 1


def test_contextual_policy_keeps_explicit_hypothetical_parameters(tmp_path):
    provider = ScriptedProvider(
        [
            ("intent", ModelReply('{"intent":"contextual_policy"}')),
            (
                "policy_question",
                ModelReply(
                    '{"topic":"copay","reference_date":"2032-09-11","plan":"Canopy","benefit":"CF-TOOL"}'
                ),
            ),
        ]
    )
    app = create_app(
        Settings(state_root=tmp_path),
        tools=FixtureClient(tmp_path / "reviews.sqlite"),
        provider=provider,
    )
    with TestClient(app) as client:
        session = new(client)
        adjudicate(client, session)
        before = client.get(session).json()
        reply = client.post(
            session + "/messages",
            json={
                "message": "Qual coparticipação valia para ferramentas em Canopy no dia 2032-09-11?"
            },
        )
        reply.raise_for_status()
        data = reply.json()
        assert "4.7%" in data["turn"]["answer"]
        assert data["turn"]["citations"] == ["CF-P-TOOL-SHARE/canopy_tool_copay"]
        assert data["session"]["decision"] == before["decision"]
        assert data["session"]["revision"] == before["revision"]
