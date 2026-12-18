"""Bounded local stdio transport for the three synthetic MCP tools."""

import json
import os
import subprocess
import sys
from pathlib import Path
from queue import Empty, Queue
from threading import Thread
from time import monotonic
from typing import Literal

from app.domain.context import ClaimScope
from app.domain.failures import BoundaryFailure, FailureDisposition
from app.rag.codec import text_hash

PROTOCOL = "2025-11-25"
Operation = Literal["get_member", "get_claim_history", "open_review_case"]


class MCPClient:
    def __init__(self, dataset: Path, review_db: Path, *, timeout: float = 5.0) -> None:
        self.dataset = dataset.resolve()
        self.review_db = review_db.resolve()
        self.timeout = timeout
        self.revision = text_hash(self.dataset.read_text(encoding="utf-8"))

    def call(self, scope: ClaimScope, operation: Operation, request_json: str) -> str:
        command = [
            sys.executable,
            "-m",
            "mcp_server.claimflow_mcp",
            "--dataset",
            str(self.dataset),
            "--review-db",
            str(self.review_db),
            "--principal",
            scope.principal_id,
            "--session",
            scope.session_id,
            "--claim",
            scope.claim_id,
            "--member",
            scope.member_id,
        ]
        deadline = monotonic() + self.timeout
        sent = False
        try:
            with subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env={
                    key: value
                    for key, value in os.environ.items()
                    if key != "CLAIMFLOW_LLM_API_KEY"
                },
            ) as process:
                assert process.stdin is not None and process.stdout is not None
                stdin, stdout = process.stdin, process.stdout
                replies: Queue[bytes] = Queue()

                def read() -> None:
                    for _ in range(2):
                        reply = stdout.readline(1_000_001)
                        replies.put(reply)
                        if not reply:
                            break

                def send(method: str, params: object, request_id: int | None = None) -> None:
                    message = {"jsonrpc": "2.0", "method": method, "params": params}
                    if request_id is not None:
                        message["id"] = request_id
                    stdin.write((json.dumps(message) + "\n").encode("utf-8"))
                    stdin.flush()

                def result(request_id: int) -> dict[str, object]:
                    reply = replies.get(timeout=max(0, deadline - monotonic()))
                    if not reply:
                        raise EOFError()
                    if len(reply) > 1_000_000:
                        raise ValueError("Oversized MCP reply")
                    message = json.loads(reply)
                    if (
                        not isinstance(message, dict)
                        or message.get("jsonrpc") != "2.0"
                        or type(message.get("id")) is not int
                        or message["id"] != request_id
                    ):
                        raise ValueError("Uncorrelated MCP reply")
                    if "error" in message and "result" not in message:
                        raise BoundaryFailure(
                            "MCP_PROTOCOL_ERROR", FailureDisposition.NON_RETRYABLE
                        )
                    payload = message.get("result")
                    if not isinstance(payload, dict) or "error" in message:
                        raise ValueError("Missing MCP result")
                    return payload

                reader = Thread(target=read, daemon=True)
                reader.start()
                try:
                    send(
                        "initialize",
                        {
                            "protocolVersion": PROTOCOL,
                            "capabilities": {},
                            "clientInfo": {"name": "claimflow-ai", "version": "0.4"},
                        },
                        1,
                    )
                    initialization = result(1)
                    capabilities = initialization.get("capabilities")
                    if (
                        initialization.get("protocolVersion") != PROTOCOL
                        or not isinstance(capabilities, dict)
                        or not isinstance(capabilities.get("tools"), dict)
                    ):
                        raise BoundaryFailure("MCP_INCOMPATIBLE", FailureDisposition.NON_RETRYABLE)
                    send("notifications/initialized", {})
                    sent = True
                    send(
                        "tools/call", {"name": operation, "arguments": json.loads(request_json)}, 2
                    )
                    payload = result(2)
                finally:
                    stdin.close()
                    try:
                        process.wait(timeout=max(0, deadline - monotonic()))
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()
                    reader.join()
            return self._tool_result(payload)
        except BoundaryFailure:
            raise
        except (Empty, EOFError, OSError, ValueError, TypeError, KeyError, RecursionError) as error:
            if sent and operation == "open_review_case":
                code = "UNKNOWN_WRITE_OUTCOME"
            elif isinstance(error, Empty):
                code = "MCP_TIMEOUT"
            elif isinstance(error, (ValueError, TypeError, KeyError, RecursionError)):
                raise BoundaryFailure(
                    "MALFORMED_RESPONSE", FailureDisposition.NON_RETRYABLE
                ) from error
            else:
                code = "MCP_UNAVAILABLE"
            raise BoundaryFailure(code, FailureDisposition.RETRYABLE) from error

    @staticmethod
    def _tool_result(payload: dict[str, object]) -> str:
        if payload.get("isError") is True:
            content = payload.get("content")
            if isinstance(content, list) and len(content) == 1 and isinstance(content[0], dict):
                detail = json.loads(content[0].get("text", ""))
                if isinstance(detail, dict) and isinstance(detail.get("code"), str):
                    raise BoundaryFailure(detail["code"], FailureDisposition(detail["disposition"]))
            raise ValueError("Malformed MCP tool error")
        data = payload.get("structuredContent")
        if payload.get("isError") is not False or not isinstance(data, dict):
            raise ValueError("Invalid structured MCP result")
        return json.dumps(data)
