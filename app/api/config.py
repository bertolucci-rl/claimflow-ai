"""Local-only application configuration. Secrets are read at server startup."""

import os
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr

from app.documents.contracts import InputModel

ROOT = Path(__file__).resolve().parents[2]


class Settings(InputModel):
    state_root: Path = ROOT / ".local/application"
    dataset: Path = ROOT / "synthetic_data/integrations.json"
    corpus: Path = ROOT / "policies/corpus"
    mode: Literal["offline", "real"] = "offline"
    retrieval: Literal["fixture", "minilm"] = "fixture"
    minilm_path: Path = ROOT / ".local/models/minilm"
    model_provider: Literal["ollama"] = "ollama"
    model: str = ""
    model_endpoint: str = ""
    model_api_key: SecretStr | None = None
    model_extraction: bool = False
    model_timeout: float = Field(default=10.0, gt=0, le=60)
    model_gpu_layers: int | None = Field(default=None, ge=0)
    model_context_size: int | None = Field(default=None, ge=1024, le=65_536)
    mcp_timeout: float = Field(default=10.0, gt=0, le=30)
    log_level: Literal["debug", "info", "warning", "error"] = "info"
    port: int = Field(default=8000, ge=1, le=65535)
    bind: str = "127.0.0.1"

    @classmethod
    def from_env(cls) -> "Settings":
        env = os.environ
        secret = env.get("CLAIMFLOW_LLM_API_KEY")
        gpu_layers = env.get("CLAIMFLOW_MODEL_GPU_LAYERS")
        context_size = env.get("CLAIMFLOW_MODEL_CONTEXT_SIZE")
        return cls.model_validate(
            {
                "state_root": Path(
                    env.get("CLAIMFLOW_STATE_ROOT") or cls.model_fields["state_root"].default
                ),
                "dataset": Path(
                    env.get("CLAIMFLOW_DATASET") or cls.model_fields["dataset"].default
                ),
                "corpus": Path(env.get("CLAIMFLOW_CORPUS") or cls.model_fields["corpus"].default),
                "mode": env.get("CLAIMFLOW_MODE", "offline"),
                "retrieval": env.get("CLAIMFLOW_RETRIEVAL", "fixture"),
                "minilm_path": Path(
                    env.get("CLAIMFLOW_MINILM_PATH") or cls.model_fields["minilm_path"].default
                ),
                "model_provider": env.get("CLAIMFLOW_LLM_PROVIDER", "ollama"),
                "model": env.get("CLAIMFLOW_MODEL", ""),
                "model_endpoint": env.get("CLAIMFLOW_MODEL_ENDPOINT", ""),
                "model_api_key": SecretStr(secret) if secret else None,
                "model_extraction": env.get("CLAIMFLOW_MODEL_EXTRACTION", "false").lower()
                == "true",
                "model_timeout": float(env.get("CLAIMFLOW_MODEL_TIMEOUT", "10")),
                "model_gpu_layers": int(gpu_layers) if gpu_layers else None,
                "model_context_size": int(context_size) if context_size else None,
                "mcp_timeout": float(env.get("CLAIMFLOW_MCP_TIMEOUT", "10")),
                "log_level": env.get("CLAIMFLOW_LOG_LEVEL", "info").lower(),
                "port": int(env.get("CLAIMFLOW_PORT", "8000")),
                "bind": env.get("CLAIMFLOW_BIND", "127.0.0.1"),
            }
        )
