"""Credential handling and zero-inference readiness at the model boundary."""

import json
from io import BytesIO

import pytest

from app.agents.provider import OllamaProvider
from app.api.config import Settings


def test_real_readiness_only_fetches_the_model_catalog(monkeypatch):
    provider = OllamaProvider(
        "http://localhost:11434", "installed", timeout=9, api_key="fixture-only"
    )

    def open_catalog(request, *, timeout):
        assert request.get_method() == "GET" and request.full_url.endswith("/api/tags")
        assert request.get_header("Authorization") == "Bearer fixture-only"
        assert request.data is None and timeout == 2
        return BytesIO(b'{"models":[{"name":"installed:latest"}]}')

    monkeypatch.setattr(provider.opener, "open", open_catalog)
    assert provider.available()
    monkeypatch.setattr(
        provider.opener, "open", lambda *_args, **_kwargs: BytesIO(b'{"models":[]}')
    )
    assert not provider.available()


def test_settings_read_secret_without_displaying_it(monkeypatch):
    monkeypatch.setenv("CLAIMFLOW_MODE", "real")
    monkeypatch.setenv("CLAIMFLOW_LLM_API_KEY", "fixture-only")
    monkeypatch.setenv("CLAIMFLOW_MCP_TIMEOUT", "12")
    monkeypatch.setenv("CLAIMFLOW_MODEL_GPU_LAYERS", "0")
    monkeypatch.setenv("CLAIMFLOW_MODEL_CONTEXT_SIZE", "2048")
    config = Settings.from_env()
    assert config.mode == "real" and config.mcp_timeout == 12
    assert (config.model_gpu_layers, config.model_context_size) == (0, 2048)
    assert "fixture-only" not in repr(config)
    with pytest.raises(ValueError):
        OllamaProvider("http://model.example", "installed", api_key="fixture-only")
    provider = OllamaProvider(
        "http://localhost",
        "installed",
        gpu_layers=config.model_gpu_layers,
        context_size=config.model_context_size,
    )

    def reply(request, *, timeout):
        options = json.loads(request.data)["options"]
        assert options["num_gpu"] == 0 and options["num_ctx"] == 2048
        return BytesIO(b'{"done":true,"message":{"role":"assistant","content":"{}"}}')

    monkeypatch.setattr(provider.opener, "open", reply)
    assert provider.complete("intent", {}, {}).data == "{}"
