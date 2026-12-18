"""Same-origin HTTP application for the local synthetic demo."""

import json
import logging
import re
from collections.abc import AsyncIterator
from contextlib import ExitStack, asynccontextmanager
from hashlib import sha256
from secrets import token_urlsafe
from typing import Annotated, cast

from fastapi import FastAPI, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import Headers
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.staticfiles import StaticFiles
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.agents.provider import ModelProvider
from app.api.config import ROOT, Settings
from app.api.contracts import (
    DOCUMENT_LIMIT,
    CreateSession,
    Health,
    MessageInput,
    Ready,
    SessionList,
    SessionView,
    TraceResponse,
    TurnResponse,
)
from app.api.runtime import open_application
from app.api.service import SECRET_TEXT, APIProblem, Sessions
from app.conversation.contracts import TurnInput
from app.documents.lifecycle import DocumentSource
from app.domain.failures import BoundaryFailure
from app.domain.types import SafetyError
from app.integrations.service import ToolClient

LOG = logging.getLogger(__name__)
COOKIE = "claimflow_owner"
OWNER_TOKEN = re.compile(r"[A-Za-z0-9_-]{43}\Z")
SessionID = Annotated[str, Path(pattern=r"^[a-f0-9]{32}$")]
FIXTURES = {"CF-DOC-VEXA-RECEIPT.json", "CF-DOC-VEXA-ATTEND.json"}


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"detail": {"code": code, "message": message}}, status_code=status)


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicated JSON key")
    return result


class HTTPBoundary:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"]

        async def scoped_send(message: Message) -> None:
            if message["type"] == "http.response.start":
                message.setdefault("headers", []).extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"no-referrer"),
                    ]
                )
                if path not in {"/docs", "/docs/oauth2-redirect"}:
                    message["headers"].append(
                        (
                            b"content-security-policy",
                            b"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
                        )
                    )
                if path.startswith("/sessions"):
                    message["headers"].append((b"cache-control", b"no-store"))
            await send(message)

        if scope["method"] != "POST" or not (path == "/sessions" or path.startswith("/sessions/")):
            await self.app(scope, receive, scoped_send)
            return
        headers = Headers(scope=scope)
        origin = headers.get("origin")
        local_origin = f"{scope['scheme']}://{headers.get('host', '')}"
        problem = None
        if (origin is not None and origin != local_origin) or headers.get(
            "sec-fetch-site"
        ) == "cross-site":
            problem = error_response(
                403, "ORIGIN_REJECTED", "A origem da solicitação não é permitida."
            )
        elif headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            problem = error_response(415, "JSON_REQUIRED", "Use o formato application/json.")
        if problem is not None:
            await problem(scope, receive, scoped_send)
            return
        limit = DOCUMENT_LIMIT if path.rstrip("/").endswith("/documents") else 16_384
        size = headers.get("content-length")
        if size is not None and (not size.isascii() or not size.isdecimal() or len(size) > 9):
            await error_response(400, "INVALID_LENGTH", "Tamanho da solicitação inválido.")(
                scope, receive, scoped_send
            )
            return
        if size is not None and int(size) > limit:
            await error_response(
                413, "BODY_TOO_LARGE", "O conteúdo excede o limite desta operação."
            )(scope, receive, scoped_send)
            return
        contents = bytearray()
        while True:
            event = await receive()
            if event["type"] == "http.disconnect":
                return
            chunk = event.get("body", b"")
            if len(contents) + len(chunk) > limit:
                await error_response(
                    413, "BODY_TOO_LARGE", "O conteúdo excede o limite desta operação."
                )(scope, receive, scoped_send)
                return
            contents.extend(chunk)
            if not event.get("more_body"):
                break
        try:
            decoded = json.loads(contents.decode("utf-8"), object_pairs_hook=_unique)
            if not isinstance(decoded, dict):
                raise ValueError("Object required")
        except (ValueError, RecursionError):
            await error_response(422, "INVALID_JSON", "Envie um objeto JSON válido em UTF-8.")(
                scope, receive, scoped_send
            )
            return
        sent = False

        async def body() -> Message:
            nonlocal sent
            if sent:
                return await receive()
            sent = True
            return {"type": "http.request", "body": bytes(contents), "more_body": False}

        await self.app(scope, body, scoped_send)


def _owner(request: Request, response: Response | None = None) -> str:
    token = request.cookies.get(COOKIE, "")
    if not OWNER_TOKEN.fullmatch(token):
        if response is None:
            return ""
        token = token_urlsafe(32)
        response.set_cookie(
            COOKIE,
            token,
            httponly=True,
            samesite="strict",
            secure=request.url.scheme == "https",
            max_age=60 * 60 * 24 * 30,
        )
    return sha256(token.encode("ascii")).hexdigest()


def _sessions(request: Request) -> Sessions:
    service = cast(Sessions | None, request.app.state.sessions)
    if service is None:
        raise APIProblem(503, "DEPENDENCY_UNAVAILABLE", "A aplicação ainda não está pronta.")
    return service


class ClaimFlowAPI(FastAPI):
    def openapi(self) -> dict[str, object]:
        schema = super().openapi()
        if "DocumentUpload" not in schema["components"]["schemas"]:
            document = DocumentSource.model_json_schema(
                ref_template="#/components/schemas/Upload{model}"
            )
            definitions = document.pop("$defs", {})
            schema["components"]["schemas"].update(
                {f"Upload{key}": value for key, value in definitions.items()}
            )
            schema["components"]["schemas"]["DocumentUpload"] = document
        return schema


def create_app(
    settings: Settings | None = None,
    *,
    tools: ToolClient | None = None,
    provider: ModelProvider | None = None,
) -> FastAPI:
    settings = settings if settings is not None else Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.sessions = None
        with ExitStack() as stack:
            try:
                runtime = stack.enter_context(
                    open_application(settings, tools=tools, provider=provider)
                )
                app.state.sessions = Sessions(runtime)
            except (OSError, ValueError, ImportError, RuntimeError) as exc:
                LOG.error("Application dependencies unavailable (%s)", type(exc).__name__)
            yield
            app.state.sessions = None

    app = ClaimFlowAPI(title="ClaimFlow AI", version="0.6.0", lifespan=lifespan, redoc_url=None)
    app.state.sessions = None
    app.add_middleware(HTTPBoundary)
    app.add_middleware(
        TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "[::1]", "testserver"]
    )

    @app.exception_handler(APIProblem)
    async def api_problem(request: Request, exc: APIProblem) -> JSONResponse:
        return error_response(exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def input_problem(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(422, "INVALID_INPUT", "Confira os campos e limites da operação.")

    @app.exception_handler(SafetyError)
    async def domain_problem(request: Request, exc: SafetyError) -> JSONResponse:
        if isinstance(exc, BoundaryFailure):
            return error_response(
                503, "DEPENDENCY_UNAVAILABLE", "A operação está indisponível. Tente novamente."
            )
        return error_response(
            409, "STATE_CONFLICT", "O estado mudou durante a operação. Atualize a sessão."
        )

    @app.get("/health")
    def health() -> Health:
        return Health()

    @app.get("/ready")
    def ready(request: Request, response: Response) -> Ready:
        service = cast(Sessions | None, request.app.state.sessions)
        available = service is not None and service.runtime.ready()
        if not available:
            response.status_code = 503
        return Ready(
            status="ready" if available else "unavailable",
            mode=settings.mode,
            retrieval=settings.retrieval,
        )

    @app.get("/members", response_model=dict[str, tuple[str, ...]])
    def members(request: Request) -> dict[str, tuple[str, ...]]:
        return {"members": _sessions(request).runtime.members}

    @app.get("/sessions")
    def list_sessions(request: Request) -> SessionList:
        owner = _owner(request)
        return SessionList(sessions=_sessions(request).summaries(owner) if owner else ())

    @app.post("/sessions", status_code=201)
    def create(payload: CreateSession, request: Request, response: Response) -> SessionView:
        return _sessions(request).create(_owner(request, response), payload.member_id)

    @app.get("/sessions/{session_id}")
    def session(session_id: SessionID, request: Request) -> SessionView:
        return _sessions(request).read(_owner(request), session_id)

    @app.get("/sessions/{session_id}/trace")
    def trace(session_id: SessionID, request: Request) -> TraceResponse:
        return _sessions(request).trace(_owner(request), session_id)

    @app.post("/sessions/{session_id}/messages")
    def message(session_id: SessionID, payload: MessageInput, request: Request) -> TurnResponse:
        label = payload.message.strip() or (
            "Identificação confirmada" if payload.confirm_member else "Retomar solicitação"
        )
        return _sessions(request).turn(
            _owner(request),
            session_id,
            TurnInput(
                message=SECRET_TEXT.sub("[dado omitido]", payload.message),
                confirm_member=payload.confirm_member,
                continue_claim=payload.continue_claim,
            ),
            label,
        )

    @app.post(
        "/sessions/{session_id}/documents",
        openapi_extra={
            "requestBody": {
                "required": True,
                "content": {
                    "application/json": {"schema": {"$ref": "#/components/schemas/DocumentUpload"}}
                },
            }
        },
    )
    async def upload(
        session_id: SessionID, request: Request, replace_primary: Annotated[bool, Query()] = False
    ) -> TurnResponse:
        service, owner = _sessions(request), _owner(request)
        raw = await request.body()
        try:
            DocumentSource.model_validate_json(raw)
        except ValidationError as exc:
            raise APIProblem(
                422, "INVALID_DOCUMENT", "O arquivo deve seguir o formato de documento sintético."
            ) from exc
        label = (
            "Substituir comprovante principal" if replace_primary else "Enviar documento sintético"
        )
        return await run_in_threadpool(
            service.turn,
            owner,
            session_id,
            TurnInput(attachments=(raw,), replace_primary=replace_primary),
            label,
        )

    @app.get("/fixtures/{fixture}", include_in_schema=False)
    def demo_fixture(fixture: str) -> FileResponse:
        if fixture not in FIXTURES:
            raise APIProblem(404, "FIXTURE_NOT_FOUND", "Documento de demonstração não encontrado.")
        return FileResponse(
            ROOT / "synthetic_data/documents" / fixture, media_type="application/json"
        )

    @app.get("/", include_in_schema=False)
    def home() -> FileResponse:
        return FileResponse(ROOT / "web/index.html")

    app.mount("/assets", StaticFiles(directory=ROOT / "web", check_dir=False), name="assets")
    return app
