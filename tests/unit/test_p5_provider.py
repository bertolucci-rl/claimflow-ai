"""Validate the configurable HTTP adapter without contacting an inference service."""

import json
from io import BytesIO
from urllib.error import HTTPError, URLError

import pytest

from app.agents.provider import OllamaProvider
from app.conversation.contracts import IntentProposal
from app.domain.failures import BoundaryFailure, FailureDisposition


def test_schema_and_token_usage_reach_typed_provider(monkeypatch):
    monkeypatch.setenv("CLAIMFLOW_MODEL_ENDPOINT", "http://localhost:11434")
    monkeypatch.setenv("CLAIMFLOW_MODEL", "synthetic-local")
    monkeypatch.setenv("CLAIMFLOW_MODEL_TIMEOUT", "2")
    provider = OllamaProvider.from_environment()

    def reply(request, *, timeout):
        assert request.full_url.endswith("/api/chat") and timeout == 2
        wire = json.loads(request.data)
        assert wire["format"] == IntentProposal.model_json_schema() and wire["stream"] is False
        assert wire["model"] == "synthetic-local"
        assert "Authorization" not in request.headers
        return BytesIO(
            b'{"done":true,"message":{"role":"assistant","content":"{}"},"prompt_eval_count":4,"eval_count":7}'
        )

    monkeypatch.setattr(provider.opener, "open", reply)
    result = provider.complete("intent", {"message": "teste"}, IntentProposal.model_json_schema())
    assert (result.data, result.input_tokens, result.output_tokens) == ("{}", 4, 7)


@pytest.mark.parametrize(
    ("error", "code", "disposition"),
    [
        (
            HTTPError("http://localhost", 503, "", {}, None),
            "MODEL_HTTP_ERROR",
            FailureDisposition.RETRYABLE,
        ),
        (
            HTTPError("http://localhost", 400, "", {}, None),
            "MODEL_HTTP_ERROR",
            FailureDisposition.NON_RETRYABLE,
        ),
        (URLError("unreachable"), "MODEL_UNAVAILABLE", FailureDisposition.RETRYABLE),
        (TimeoutError(), "MODEL_UNAVAILABLE", FailureDisposition.RETRYABLE),
    ],
)
def test_ollama_failures_are_typed(monkeypatch, error, code, disposition):
    provider = OllamaProvider("http://localhost", "synthetic-local")

    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(provider.opener, "open", fail)
    with pytest.raises(BoundaryFailure) as caught:
        provider.complete("intent", {}, {})
    assert (caught.value.code, caught.value.disposition) == (code, disposition)


@pytest.mark.parametrize(
    "payload",
    [b"not JSON", b'{"done":false,"message":{"role":"assistant","content":"{}"}}', b"x" * 65_537],
    ids=["malformed-json", "incomplete", "oversized"],
)
def test_unusable_provider_envelope_is_permanent(monkeypatch, payload):
    provider = OllamaProvider("http://localhost", "synthetic-local")
    monkeypatch.setattr(provider.opener, "open", lambda *args, **kwargs: BytesIO(payload))
    with pytest.raises(BoundaryFailure, match="MODEL_INVALID_RESPONSE"):
        provider.complete("intent", {}, {})


def test_endpoint_config_rejects_embedded_credential():
    with pytest.raises(ValueError):
        OllamaProvider("http://fixture@localhost", "synthetic-local")
