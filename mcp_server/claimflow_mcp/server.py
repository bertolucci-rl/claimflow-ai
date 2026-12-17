"""Minimal MCP tools server, pinned 2025-11-25 protocol over UTF-8 stdio."""

import argparse
import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import Field, JsonValue, ValidationError

from app.documents.contracts import InputModel
from app.domain.context import ClaimScope
from app.domain.failures import BoundaryFailure, FailureDisposition
from app.integrations.contracts import (
    HistoryRequest,
    HistoryResponse,
    MemberRequest,
    MemberResponse,
    ReviewRequest,
    ReviewResponse,
)
from app.integrations.mcp import PROTOCOL
from app.integrations.provider import SyntheticProvider
from app.integrations.reviews import ReviewStore

TOOLS = (
    (
        "get_member",
        "Read a synthetic member record; does not establish identity.",
        MemberRequest,
        MemberResponse,
    ),
    (
        "get_claim_history",
        "Read one versioned history page; incomplete pages are not zero usage.",
        HistoryRequest,
        HistoryResponse,
    ),
    (
        "open_review_case",
        "Open or reuse a synthetic review case; never decide a claim.",
        ReviewRequest,
        ReviewResponse,
    ),
)


class RPCMessage(InputModel):
    jsonrpc: Literal["2.0"]
    id: str | int | None = None
    method: str
    params: dict[str, JsonValue] = Field(default_factory=dict)


class ClientInfo(InputModel):
    model_config = {"extra": "allow"}
    name: str = Field(min_length=1)
    version: str = Field(min_length=1)


class InitializeParams(InputModel):
    model_config = {"extra": "allow"}
    protocolVersion: str
    capabilities: dict[str, JsonValue]
    clientInfo: ClientInfo


class MCPServer:
    def __init__(
        self, provider: SyntheticProvider, reviews: ReviewStore, scope: ClaimScope
    ) -> None:
        self.provider, self.reviews = provider, reviews
        self.scope = scope
        self.initializing = False
        self.ready = False

    def handle(self, line: str) -> dict[str, object] | None:
        try:
            json.loads(line)
        except (ValueError, RecursionError):
            return {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Invalid JSON"},
            }
        try:
            request = RPCMessage.model_validate_json(line)
        except ValidationError:
            return {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Invalid request"},
            }

        def error(code: int, message: str) -> dict[str, object]:
            return {"jsonrpc": "2.0", "id": request.id, "error": {"code": code, "message": message}}

        if request.id is None:
            if "id" in request.model_fields_set:
                return error(-32600, "Null request ID")
            if request.method == "notifications/initialized" and self.initializing:
                self.ready = True
            return None
        response: object
        if request.method == "initialize":
            if self.initializing:
                return error(-32600, "Already initialized")
            try:
                InitializeParams.model_validate(request.params)
            except ValidationError:
                return error(-32602, "Invalid initialization parameters")
            self.initializing = True
            response = {
                "protocolVersion": PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "claimflow_mcp", "version": "0.4.0"},
            }
        elif request.method == "ping":
            response = {}
        elif not self.ready:
            return error(-32002, "Initialization required")
        elif request.method == "tools/list":
            response = {
                "tools": [
                    {
                        "name": name,
                        "description": description,
                        "inputSchema": input_type.model_json_schema(),
                        "outputSchema": output_type.model_json_schema(),
                        "annotations": {
                            "readOnlyHint": name != "open_review_case",
                            "idempotentHint": True,
                            "destructiveHint": False,
                            "openWorldHint": False,
                        },
                    }
                    for name, description, input_type, output_type in TOOLS
                ]
            }
        elif request.method == "tools/call":
            name = request.params.get("name")
            arguments = request.params.get("arguments", {})
            if name not in {t[0] for t in TOOLS}:
                return error(-32602, "Unknown tool")
            if not isinstance(arguments, dict):
                return error(-32602, "Invalid arguments")
            try:
                raw = json.dumps(arguments)
                if name == "get_member":
                    member = MemberRequest.model_validate_json(raw)
                    self._check_scope(member.member_id)
                    result = self.provider.get_member(member).model_dump(mode="json")
                elif name == "get_claim_history":
                    history = HistoryRequest.model_validate_json(raw)
                    self._check_scope(history.member_id)
                    result = self.provider.get_claim_history(history).model_dump(mode="json")
                else:
                    review = ReviewRequest.model_validate_json(raw)
                    self._check_scope(
                        review.member_id,
                        ClaimScope(
                            review.principal_id,
                            review.session_id,
                            review.claim_id,
                            review.member_id,
                        ),
                    )
                    result = self.reviews.open(review).model_dump(mode="json")
                response = {
                    "content": [{"type": "text", "text": json.dumps(result)}],
                    "structuredContent": result,
                    "isError": False,
                }
            except ValidationError:
                return error(-32602, "Malformed tool request")
            except BoundaryFailure as failure:
                response = {
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {"code": failure.code, "disposition": failure.disposition.value}
                            ),
                        }
                    ],
                    "isError": True,
                }
        else:
            return error(-32601, "Method not found")
        return {"jsonrpc": "2.0", "id": request.id, "result": response}

    def _check_scope(self, member_id: str, claim: ClaimScope | None = None) -> None:
        if member_id != self.scope.member_id or (claim is not None and claim != self.scope):
            raise BoundaryFailure("UNAUTHORIZED", FailureDisposition.NON_RETRYABLE)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=Path("synthetic_data/integrations.json"))
    parser.add_argument("--review-db", type=Path, default=Path(".local/reviews.sqlite"))
    parser.add_argument("--principal", required=True)
    parser.add_argument("--session", required=True)
    parser.add_argument("--claim", required=True)
    parser.add_argument("--member", required=True)
    args = parser.parse_args()
    args.review_db.parent.mkdir(parents=True, exist_ok=True)
    scope = ClaimScope(args.principal, args.session, args.claim, args.member)
    server = MCPServer(SyntheticProvider(args.dataset), ReviewStore(args.review_db), scope)
    output: dict[str, object] | None
    while raw := sys.stdin.buffer.readline(65537):
        if len(raw) > 65536:
            while raw and not raw.endswith(b"\n"):
                raw = sys.stdin.buffer.readline(65537)
            output = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32600, "message": "Request too large"},
            }
        else:
            try:
                output = server.handle(raw.decode("utf-8"))
            except UnicodeDecodeError:
                output = {
                    "jsonrpc": "2.0",
                    "id": None,
                    "error": {"code": -32700, "message": "Invalid UTF-8"},
                }
        if output is not None:
            sys.stdout.buffer.write((json.dumps(output, ensure_ascii=True) + "\n").encode("utf-8"))
            sys.stdout.buffer.flush()


if __name__ == "__main__":
    main()
