"""Opt-in test of the HTTP runtime with the existing MiniLM files."""

import pytest
from fastapi.testclient import TestClient

from app.api.config import Settings
from app.api.main import create_app

pytestmark = pytest.mark.minilm


def test_http_knowledge_uses_local_minilm(tmp_path):
    with TestClient(create_app(Settings(state_root=tmp_path, retrieval="minilm"))) as client:
        assert client.get("/ready").json() == {
            "status": "ready",
            "mode": "offline",
            "retrieval": "minilm",
        }
        session = client.post("/sessions", json={"member_id": "CF-MEMBER-VEXA"})
        session.raise_for_status()
        response = client.post(
            "/sessions/" + session.json()["session_id"] + "/messages",
            json={
                "message": "Qual política de coparticipação Canopy para ferramentas em 2032-09-11?"
            },
        )
        response.raise_for_status()
        assert response.json()["turn"]["citations"] == ["CF-P-TOOL-SHARE/canopy_tool_copay"]
        assert response.json()["session"]["decision"] is None
