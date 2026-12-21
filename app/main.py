"""Same-origin application. No wildcard CORS or arbitrary file, query or tool endpoints."""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from time import perf_counter
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import actions
from .auth import Sessions, profile
from .config import DEMO_PASSWORD, PEOPLE, Settings
from .db import Database, identifier, log
from .telemetry import Telemetry
from .validation import baseline
from .workflow import Assistant

STATIC = Path(__file__).with_name("static")
COOKIE = "cg_session"


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Credentials(Body):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=False)
    account: str = Field(min_length=1, max_length=32)
    password: str = Field(min_length=1, max_length=256)


class Question(Body):
    message: str = Field(min_length=2, max_length=800)


class Decision(Body):
    command: Literal["confirm", "cancel", "approve", "reject"]


def create_app(cfg=None):
    cfg = cfg or Settings.load()
    # Never inherit an unrelated project’s LangSmith tracing configuration.
    for key in (
        "LANGCHAIN_TRACING",
        "LANGCHAIN_TRACING_V2",
        "LANGSMITH_TRACING",
        "LANGSMITH_TRACING_V2",
    ):
        os.environ[key] = "false"
    db = Database(cfg.storage)
    sessions = Sessions(cfg, db)
    engine = Assistant(cfg)
    telemetry = Telemetry(cfg.otlp)

    @asynccontextmanager
    async def lifespan(_):
        yield
        telemetry.close()

    app = FastAPI(
        title="PolicyDesk AI",
        version="1.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.db = db
    app.state.engine = engine
    app.state.sessions = sessions

    @app.middleware("http")
    async def perimeter(request, call_next):
        if request.method not in {"GET", "HEAD"}:
            # Non-simple header, exact Origin when supplied, and no CORS preflights.
            origin = request.headers.get("origin")
            if request.headers.get("x-policydesk") != "1" or (
                origin and origin != str(request.base_url).rstrip("/")
            ):
                return JSONResponse({"detail": "Use the same-origin workspace."}, 403)
            if request.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "Expected JSON."}, 415)
            length = request.headers.get("content-length", "")
            if (
                not length.isdecimal()
                or len(length) > 6
                or int(length) > 8192
                or request.headers.get("transfer-encoding")
            ):
                return JSONResponse({"detail": "Request too large or missing content length."}, 413)
        response = await call_next(request)
        response.headers.update(
            {
                "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'self'",
                "X-Frame-Options": "DENY",
                "X-Content-Type-Options": "nosniff",
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
                "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
            }
        )
        return response

    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    @app.exception_handler(RequestValidationError)
    async def invalid(request, error):
        return JSONResponse(
            {"detail": "Check your request. Questions must contain 2–800 characters."}, 422
        )

    def current(request: Request):
        uid = sessions.require(request.cookies.get(COOKIE))
        if request.headers.get("x-workspace-actor", uid) != uid:
            raise HTTPException(401, "The active account changed. Please sign in again.")
        return uid

    def analyst(uid=Depends(current)):
        if uid != "security":
            with db.open(True) as con:
                log(con, uid, "monitor", "blocked", "access_denied")
            raise HTTPException(403, "Security analyst access required.")
        return uid

    @app.get("/")
    def home():
        return FileResponse(STATIC / "index.html")

    @app.get("/api/health")
    def health():
        return {"status": "ready"}

    @app.get("/api/info")
    def info(request: Request):
        try:
            account = profile(current(request))
        except HTTPException:
            account = None
        return {
            "session": account,
            "demo": cfg.demo,
            "accounts": [profile(k) for k in PEOPLE] if cfg.demo else [],
            "provider": cfg.provider,
            "index": "pgvector" if cfg.postgres else "Local vectors",
            "embedding": cfg.embedding or "TF-IDF",
        }

    @app.post("/api/login")
    def login(body: Credentials, request: Request, response: Response):
        password = DEMO_PASSWORD if cfg.demo and body.password == "demo" else body.password
        token = sessions.login(
            body.account,
            password,
            request.client.host if request.client else "local",
            request.cookies.get(COOKIE),
        )
        response.set_cookie(
            COOKIE,
            token,
            max_age=cfg.ttl,
            httponly=True,
            samesite="strict",
            secure=cfg.secure_cookie,
            path="/",
        )
        return profile(body.account)

    @app.get("/api/me")
    def me(uid=Depends(current)):
        return profile(uid)

    @app.post("/api/logout")
    def logout(request: Request, response: Response, uid=Depends(current)):
        sessions.logout(request.cookies.get(COOKIE), uid)
        response.delete_cookie(
            COOKIE, path="/", secure=cfg.secure_cookie, httponly=True, samesite="strict"
        )
        return {"ok": True}

    @app.get("/api/library")
    def library(uid=Depends(current)):
        return [p.view() for p in engine.index.visible(uid)]

    @app.post("/api/ask")
    def ask(body: Question, uid=Depends(current)):
        sessions.limiter.check(("questions", uid), 60)
        start = perf_counter()
        trace = identifier()
        result = engine.run(uid, body.message)
        elapsed = round((perf_counter() - start) * 1000)
        response = {
            k: result[k]
            for k in ("status", "reason", "masked", "stages", "answer", "citation")
            if k in result
        }
        with db.open(True) as con:
            if result["status"] == "draft":
                response["action"] = actions.draft(con, uid, result["proposal"], trace)
            log(
                con,
                uid,
                "question",
                result["status"],
                result["reason"],
                trace=trace,
                latency=elapsed,
                masked=result["masked"],
                stages=result["stages"],
                sources=[p.id for p in result.get("sources", []) if uid in p.roles],
            )
        telemetry.record(trace, result["status"], result["stages"])
        return {**response, "trace": trace, "latency": elapsed}

    @app.get("/api/actions")
    def requests(uid=Depends(current)):
        return actions.listing(db, uid)

    @app.post("/api/actions/{key}")
    def update(key: str, body: Decision, uid=Depends(current)):
        return actions.transition(db, uid, key, body.command)

    @app.get("/api/monitor")
    def monitor(uid=Depends(analyst)):
        return db.monitor()

    @app.get("/api/validation")
    def last(uid=Depends(analyst)):
        return db.report()

    @app.post("/api/validation")
    def test(uid=Depends(analyst)):
        sessions.limiter.check(("tests", uid), 5)
        data = baseline()
        report = db.report(data)
        with db.open(True) as con:
            log(
                con,
                uid,
                "validation",
                "passed" if data["passed"] == data["total"] else "failed",
                "reference_suite",
            )
        return report

    app.mount("/static", StaticFiles(directory=STATIC), name="static")
    return app
