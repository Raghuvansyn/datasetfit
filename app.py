"""DatasetFit API: local development or explicitly configured single-worker hosting."""
from __future__ import annotations

import asyncio
from copy import deepcopy
import ipaddress
import json
import os
import re
from datetime import date, datetime, timezone
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from engine import event, make_loader, new_run, report_markdown, run_demo
from hosted_runtime import EXPIRED_RUN_ERROR, HostedError, HostedRuntime, HostedUnavailableError
from mcp_gateway import ModelServiceError, configuration, live_run, model_ready, ready
from next_steps import enrich_run
from router_connection import RouterSetupError

ROOT = Path(__file__).resolve().parent
RUNS: dict[str, dict] = {}
TASKS: set[asyncio.Task] = set()
SESSION_COOKIE = "datasetfit_session"
MAX_REQUEST_BYTES = 16_384
PROGRESS_SECONDS = 2
CLEANUP_SECONDS = 60
PUBLIC_HOSTED_RUNS = frozenset({"a323adc79cc949be8bf87c51a3b569a8",
    "449a9b1b38024e25ab15b0aac87e6de6", "cd11d3da3d4444a2a9478a4ae0505288",
    "293199812b1c45b282d2a6c13091437e"})
HOSTED_STORAGE_ERROR = "The hosted audit stopped because its private result store became unavailable. No further audit calls were started."
_CURATED_VALUE_ERRORS = {
    "Live mode requires Produck credentials and a configured model backend.",
    "The Produck router did not advertise both required tools.",
    "Research did not finish within the bounded model-step budget.",
    "Research did not return a candidate list.",
    "A successful discovery-and-execution sequence was not established; no live findings are claimed.",
    "MODEL_BASE_URL must be a credential-free HTTPS API base URL.",
}
_GENERIC_SERVICE_ERROR = "A live service failed. Check credentials, connectivity, model compatibility, and the configured service status. Raw error details were withheld."


def hosted() -> bool:
    return getattr(app.state, "hosted", False)


def _configured_origin(value: str) -> str | None:
    try:
        parsed = urlsplit(value)
        if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
                or parsed.password is not None or parsed.path not in {"", "/"}
                or parsed.query or parsed.fragment):
            return None
        port = parsed.port
        host = f"[{parsed.hostname}]" if ":" in parsed.hostname else parsed.hostname
        return "https://" + host.lower() + (f":{port}" if port not in (None, 443) else "")
    except ValueError:
        return None


def _runtime() -> HostedRuntime:
    runtime = getattr(app.state, "hosted_runtime", None)
    if runtime is None:
        raise HostedUnavailableError("storage_unavailable", "The hosted audit store is unavailable. Captured audits remain available.")
    return runtime


async def _cleanup_loop(runtime: HostedRuntime):
    while True:
        await asyncio.sleep(CLEANUP_SECONDS)
        try:
            await asyncio.to_thread(runtime.cleanup)
        except HostedError:
            # Each reservation/read also checks storage and fails closed. Do not
            # log paths, request contents, cookies, or upstream diagnostics.
            pass


@asynccontextmanager
async def lifespan(app):
    app.state.hosted = os.environ.get("DATASETFIT_HOSTED") == "1"
    app.state.hosted_runtime = None
    app.state.public_origin = _configured_origin(os.environ.get("DATASETFIT_PUBLIC_ORIGIN") or os.environ.get("RENDER_EXTERNAL_URL", ""))
    app.state.live_enabled = os.environ.get("DATASETFIT_LIVE_ENABLED", "0") == "1"
    app.state.state_persistence = "persistent" if os.environ.get("DATASETFIT_STATE_PERSISTENCE") == "persistent" else "ephemeral"
    app.state.client_ip_source = os.environ.get("DATASETFIT_CLIENT_IP_SOURCE", "direct")
    app.state.render_proxy = os.environ.get("RENDER", "").lower() == "true"
    cleanup_task = None
    if hosted():
        path = os.environ.get("DATASETFIT_STATE_PATH", "").strip()
        if path:
            try:
                runtime = HostedRuntime(path, initialize=os.environ.get("DATASETFIT_INITIALIZE_STATE") == "1")
                await asyncio.to_thread(runtime.cleanup)
                app.state.hosted_runtime = runtime
                cleanup_task = asyncio.create_task(_cleanup_loop(runtime))
            except HostedError:
                pass  # Keep public replays reachable while fresh audits fail closed.
    try:
        yield
    finally:
        pending = list(TASKS)
        for task in pending:
            task.cancel()
        await asyncio.gather(*pending, return_exceptions=True)
        if cleanup_task:
            cleanup_task.cancel()
            await asyncio.gather(cleanup_task, return_exceptions=True)
        app.state.hosted_runtime = None
        app.state.hosted = False


app = FastAPI(title="DatasetFit", lifespan=lifespan)


@app.exception_handler(HostedError)
async def hosted_error_handler(request: Request, error: HostedError):
    return JSONResponse({"detail": str(error), "code": error.code}, status_code=error.status_code,
                        headers={"Retry-After": str(error.retry_after)})


@app.middleware("http")
async def hosted_request_policy(request: Request, call_next):
    if not hosted() or not request.url.path.startswith("/api/"):
        return await call_next(request)
    response = None
    if request.method == "POST":
        origin = request.headers.get("origin")
        lengths = request.headers.getlist("content-length")
        if (len(lengths) != 1 or not re.fullmatch(r"[0-9]{1,10}", lengths[0])
                or request.headers.get("transfer-encoding")):
            response = JSONResponse({"detail": "Audit requests require a valid Content-Length."}, status_code=411)
        elif int(lengths[0]) > MAX_REQUEST_BYTES:
            response = JSONResponse({"detail": "Audit requests must not exceed 16 KiB."}, status_code=413)
        elif request.headers.get("sec-fetch-site", "").lower() == "cross-site":
            response = JSONResponse({"detail": "Cross-site audit requests are not allowed."}, status_code=403)
        elif origin is not None and (_configured_origin(origin) is None
                                     or _configured_origin(origin) != app.state.public_origin):
            response = JSONResponse({"detail": "This audit request came from an unrecognized origin."}, status_code=403)
        elif request.headers.get("content-type", "").split(";", 1)[0].strip().lower() != "application/json":
            response = JSONResponse({"detail": "Audit requests must use application/json."}, status_code=415)
    if response is None:
        response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def _client_ip(request: Request) -> str:
    if app.state.client_ip_source == "render-cloudflare" and app.state.render_proxy:
        value = request.headers.get("cf-connecting-ip", "")
    else:
        value = request.client.host if request.client else ""
    try:
        if not value or "%" in value:
            raise ValueError
        return str(ipaddress.ip_address(value))
    except ValueError:
        raise HostedUnavailableError("client_identity_unavailable", "The hosted service could not establish a client address.") from None


class RunRequest(BaseModel):
    question: str = Field(min_length=8, max_length=2000)
    region: str = Field(default="", max_length=160)
    start_date: str = Field(default="", max_length=10)
    end_date: str = Field(default="", max_length=10)
    required_columns: list[str] = Field(default_factory=list, max_length=20)
    time_grain: Literal["unspecified", "day", "month", "year"] = "unspecified"
    mode: Literal["demo", "live"] = "demo"

    @field_validator("start_date", "end_date", mode="before")
    @classmethod
    def dates(cls, value):
        if value is None:
            return ""
        if not isinstance(value, str):
            raise ValueError("Dates must be ISO date strings or empty.")
        if value:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                raise ValueError("Dates must use YYYY-MM-DD format.")
            date.fromisoformat(value)
        return value

    @field_validator("question")
    @classmethod
    def question_text(cls, value):
        value = value.strip()
        if len(value) < 8:
            raise ValueError("Describe the research question in at least eight non-padding characters.")
        return value

    @model_validator(mode="after")
    def date_order(self):
        if self.start_date and self.end_date and self.start_date > self.end_date:
            raise ValueError("Start date must not be after end date.")
        return self

    @field_validator("required_columns")
    @classmethod
    def columns(cls, value):
        if any(not column.strip() or len(column) > 120 for column in value):
            raise ValueError("Each required column must contain 1–120 characters.")
        return list(dict.fromkeys(column.strip() for column in value))


@app.get("/api/health")
def health():
    config = configuration()
    available = ready(config)
    is_hosted = hosted()
    state_available = True
    if is_hosted:
        try:
            _runtime().cleanup()
        except HostedError:
            state_available = False
        available = (available and config.get("model_backend") == "api" and app.state.live_enabled
                     and state_available and app.state.public_origin is not None)
    result = {"ready": available, "produck_configured": bool(config["produck"]),
            "model_configured": model_ready(config), "model_backend": config["model_backend"],
            "codex_configured": config["model_backend"] == "codex" and model_ready(config),
            "model_auth_verified": False,
            "hosted": is_hosted, "live_enabled": app.state.live_enabled if is_hosted else available,
            "demo_available": not is_hosted or state_available,
            "status": "ready" if available else "demo_only"}
    if is_hosted:
        result.update({"retention_hours": 24,
            "limits": {"session_per_day": 3, "ip_per_day": 5, "global_per_day": 20, "max_active": 1},
            "state_persistence": app.state.state_persistence,
            "state_available": state_available})
    return result


def _run_failure(run: dict, message: str, code: str | None = None):
    run["status"] = "partial" if run["candidates"] else "failed"
    run["error"] = message
    if code:
        run["error_code"] = code
    event(run, "run", message, status="error")


def _model_failure(run: dict, error: ModelServiceError | RouterSetupError):
    _run_failure(run, error.public_message, error.code)
    status = error.provider_status
    run["provider_status"] = status if type(status) is int and 100 <= status <= 599 else None
    run["retryable"] = error.retryable if type(error.retryable) is bool else False


def _single_group_leaf(error: Exception) -> BaseException | None:
    """Inspect at most 32 exception nodes and eight nested group levels.

    Group descriptions, tracebacks and exception causes are never rendered.
    A group with multiple failures is deliberately kept generic.
    """
    if not isinstance(error, ExceptionGroup):
        return None
    pending = [(error, 0)]
    visited = 0
    leaf = None
    while pending:
        current, depth = pending.pop()
        visited += 1
        if visited > 32 or depth > 8:
            return None
        if isinstance(current, BaseExceptionGroup):
            if len(current.exceptions) + visited + len(pending) > 32:
                return None
            pending.extend((child, depth + 1) for child in current.exceptions)
        elif leaf is not None:
            return None
        else:
            leaf = current
    return leaf


async def _save_progress(runtime: HostedRuntime, run: dict):
    # Copy on the event loop before the blocking storage operation. The provider
    # task can then continue without sharing a mutable dictionary with SQLite.
    saved = await asyncio.to_thread(runtime.save_run, deepcopy(run))
    if not saved:
        raise HostedUnavailableError("run_closed", "This hosted audit is no longer active.")


async def execute_run(run: dict, request: dict, runtime: HostedRuntime | None = None):
    run["status"] = "running"
    provider_task = None
    try:
        async with asyncio.timeout(240):
            if runtime:
                await _save_progress(runtime, run)
            provider = run_demo if request["mode"] == "demo" else live_run
            if runtime:
                provider_task = asyncio.create_task(provider(run, request))
                while not provider_task.done():
                    done, _ = await asyncio.wait({provider_task}, timeout=PROGRESS_SECONDS)
                    if not done:
                        await _save_progress(runtime, run)
                await provider_task
            else:
                await provider(run, request)
    except TimeoutError:
        _run_failure(run, "The four-minute run budget was reached. Partial observations are retained.")
    except (ModelServiceError, RouterSetupError) as error:
        _model_failure(run, error)
    except HostedError:
        _run_failure(run, HOSTED_STORAGE_ERROR, "hosted_storage_unavailable")
    except asyncio.CancelledError:
        if runtime:
            _run_failure(run, EXPIRED_RUN_ERROR, "hosted_interrupted")
        raise
    except ValueError as error:
        # Only curated local ValueErrors are shown; SDK/provider errors are caught below.
        _run_failure(run, str(error) if str(error) in _CURATED_VALUE_ERRORS else "The response could not be validated; no unsupported findings are claimed.")
    except Exception as error:
        leaf = _single_group_leaf(error)
        if isinstance(leaf, (ModelServiceError, RouterSetupError)):
            _model_failure(run, leaf)
        elif isinstance(leaf, ValueError) and str(leaf) in _CURATED_VALUE_ERRORS:
            _run_failure(run, str(leaf))
        else:
            _run_failure(run, _GENERIC_SERVICE_ERROR)
    finally:
        if provider_task:
            if not provider_task.done():
                provider_task.cancel()
            await asyncio.gather(provider_task, return_exceptions=True)
        if runtime:
            try:
                await _save_progress(runtime, run)
            except HostedError:
                # Keep a curated provider error intact if the final write fails.
                # Hosted GETs still require the store; no memory fallback leaks it.
                if not run.get("error"):
                    _run_failure(run, HOSTED_STORAGE_ERROR, "hosted_storage_unavailable")


@app.post("/api/runs", status_code=202)
async def create_run(request: RunRequest, http_request: Request, response: Response):
    is_hosted = hosted()
    if not is_hosted and len(TASKS) >= 2:
        raise HTTPException(429, "Two runs are already active. Wait for one to finish.")
    if request.mode == "live":
        config = configuration()
        if is_hosted and not app.state.live_enabled:
            raise HTTPException(409, "Fresh public audits are paused. Captured audits and the fixture demo remain available.")
        if is_hosted and app.state.public_origin is None:
            raise HostedUnavailableError("origin_unconfigured", "Fresh public audits require a configured HTTPS public origin.")
        if not ready(config) or (is_hosted and config.get("model_backend") != "api"):
            raise HTTPException(409, "Live mode is not configured. Use the explicitly labeled fixture demo or configure the required keys and model.")
    if not is_hosted and len(RUNS) >= 25:
        removable = next((key for key, value in RUNS.items() if value["status"] not in {"pending", "running"}), None)
        if removable:
            del RUNS[removable]
    payload = request.model_dump()
    run = new_run(payload)
    runtime = _runtime() if is_hosted else None
    if runtime:
        reservation = runtime.reserve_run(http_request.cookies.get(SESSION_COOKIE), _client_ip(http_request), run)
        response.set_cookie(SESSION_COOKIE, reservation.session_token,
            max_age=runtime.limits.retention_seconds,
            expires=datetime.fromtimestamp(reservation.session_expires_at, timezone.utc),
            secure=True, httponly=True, samesite="lax", path="/")
    else:
        RUNS[run["id"]] = run
    task = asyncio.create_task(execute_run(run, payload, runtime))
    TASKS.add(task)
    task.add_done_callback(TASKS.discard)
    return enrich_run(run)


def _saved_run(run_id: str, *, hosted_only: bool = False) -> dict | None:
    if hosted_only and run_id not in PUBLIC_HOSTED_RUNS:
        return None
    if re.fullmatch(r"[a-f0-9]{32}", run_id):
        # A verified public evidence snapshot can be reviewed after a restart.
        # The request never controls a filesystem path and never starts a run.
        snapshots = [ROOT / "evidence" / f"run-{run_id}.json"]
        if not hosted_only:
            snapshots.append(ROOT / "evidence" / "autonomous-live-run.json")
        for snapshot in snapshots:
            try:
                if not snapshot.is_symlink() and snapshot.stat().st_size <= 1_048_576:
                    saved = json.loads(snapshot.read_text())
                    if (isinstance(saved, dict) and saved.get("id") == run_id
                            and saved.get("status") in {"completed", "partial", "failed"}
                            and saved.get("mode") in {"live", "demo"}
                            and isinstance(saved.get("candidates"), list)
                            and isinstance(saved.get("events"), list)
                            and isinstance(saved.get("usage"), dict)):
                        return saved
            except (OSError, UnicodeError, json.JSONDecodeError):
                pass
    return None


def get_run(run_id: str, http_request: Request | None = None) -> dict:
    if hosted():
        saved = _saved_run(run_id, hosted_only=True)
        if saved is not None:
            return saved
        cookie = http_request.cookies.get(SESSION_COOKIE) if http_request else None
        private = _runtime().get_run(cookie, run_id)
        if private is None:
            raise HTTPException(404, "Run not found in this browser session, or its retention period has ended.")
        return private
    if run_id not in RUNS:
        saved = _saved_run(run_id)
        if saved is not None:
            return saved
    if run_id not in RUNS:
        raise HTTPException(404, "Run not found. Unsaved runs reset when the server restarts.")
    return RUNS[run_id]


@app.get("/api/runs/{run_id}")
def run_status(run_id: str, request: Request):
    return enrich_run(get_run(run_id, request))


@app.get("/api/runs/{run_id}/report")
def download_report(run_id: str, request: Request):
    return PlainTextResponse(report_markdown(get_run(run_id, request)), media_type="text/markdown",
                             headers={"Content-Disposition": 'attachment; filename="datasetfit-report.md"'})


@app.get("/api/runs/{run_id}/loader")
def download_loader(run_id: str, request: Request):
    try:
        content = make_loader(get_run(run_id, request))
    except ValueError:
        raise HTTPException(409, "A loader needs an inspected sample. Finish a suitable run first.") from None
    return PlainTextResponse(content, media_type="text/x-python",
                             headers={"Content-Disposition": 'attachment; filename="datasetfit-loader.py"'})


@app.get("/")
def index():
    page = ROOT / "static" / "index.html"
    if page.exists():
        return FileResponse(page)
    return PlainTextResponse("DatasetFit backend ready. Frontend files have not been added yet.")


(ROOT / "static").mkdir(exist_ok=True)
app.mount("/static", StaticFiles(directory=ROOT / "static"), name="static")
