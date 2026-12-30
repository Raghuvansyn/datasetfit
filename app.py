"""Local DatasetFit MVP. Run with one worker bound to 127.0.0.1."""
from __future__ import annotations

import asyncio
import json
import re
from datetime import date
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator

from engine import event, make_loader, new_run, report_markdown, run_demo
from mcp_gateway import configuration, live_run, model_ready, ready
from next_steps import enrich_run

ROOT = Path(__file__).resolve().parent
RUNS: dict[str, dict] = {}
TASKS: set[asyncio.Task] = set()


@asynccontextmanager
async def lifespan(app):
    yield
    for task in TASKS:
        task.cancel()
    await asyncio.gather(*TASKS, return_exceptions=True)


app = FastAPI(title="DatasetFit", lifespan=lifespan)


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
    return {"ready": available, "produck_configured": bool(config["produck"]),
            "model_configured": model_ready(config), "model_backend": config["model_backend"],
            "codex_configured": config["model_backend"] == "codex" and model_ready(config),
            "model_auth_verified": False,
            "demo_available": True, "status": "ready" if available else "demo_only"}


async def execute_run(run: dict, request: dict):
    run["status"] = "running"
    try:
        async with asyncio.timeout(240):
            if request["mode"] == "demo":
                await run_demo(run, request)
            else:
                await live_run(run, request)
    except TimeoutError:
        run["status"] = "partial" if run["candidates"] else "failed"
        run["error"] = "The four-minute run budget was reached. Partial observations are retained."
        event(run, "run", run["error"], status="error")
    except ValueError as error:
        run["status"] = "partial" if run["candidates"] else "failed"
        # Only curated local ValueErrors are shown; SDK/provider errors are caught below.
        allowed = {"Live mode requires Produck credentials and a configured model backend.",
                   "The Produck router did not advertise both required tools.",
                   "Research did not finish within the bounded model-step budget.",
                   "Research did not return a candidate list.",
                   "A successful discovery-and-execution sequence was not established; no live findings are claimed.",
                   "MODEL_BASE_URL must be a credential-free HTTPS API base URL."}
        run["error"] = str(error) if str(error) in allowed else "The response could not be validated; no unsupported findings are claimed."
        event(run, "run", run["error"], status="error")
    except Exception:
        run["status"] = "partial" if run["candidates"] else "failed"
        run["error"] = "A live service failed. Check credentials, connectivity, model compatibility, and the configured service status. Raw error details were withheld."
        event(run, "run", run["error"], status="error")


@app.post("/api/runs", status_code=202)
async def create_run(request: RunRequest):
    if len(TASKS) >= 2:
        raise HTTPException(429, "Two runs are already active. Wait for one to finish.")
    if request.mode == "live" and not ready(configuration()):
        raise HTTPException(409, "Live mode is not configured. Use the explicitly labeled fixture demo or configure the required keys and model.")
    if len(RUNS) >= 25:
        removable = next((key for key, value in RUNS.items() if value["status"] not in {"pending", "running"}), None)
        if removable:
            del RUNS[removable]
    payload = request.model_dump()
    run = new_run(payload)
    RUNS[run["id"]] = run
    task = asyncio.create_task(execute_run(run, payload))
    TASKS.add(task)
    task.add_done_callback(TASKS.discard)
    return enrich_run(run)


def get_run(run_id: str) -> dict:
    if run_id not in RUNS:
        # A verified public evidence snapshot can be reviewed after a restart.
        # The request never controls a filesystem path and never starts a run.
        snapshots = [ROOT / "evidence" / "autonomous-live-run.json"]
        if re.fullmatch(r"[a-f0-9]{32}", run_id):
            snapshots.insert(0, ROOT / "evidence" / f"run-{run_id}.json")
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
    if run_id not in RUNS:
        raise HTTPException(404, "Run not found. Unsaved runs reset when the server restarts.")
    return RUNS[run_id]


@app.get("/api/runs/{run_id}")
def run_status(run_id: str):
    return enrich_run(get_run(run_id))


@app.get("/api/runs/{run_id}/report")
def download_report(run_id: str):
    return PlainTextResponse(report_markdown(get_run(run_id)), media_type="text/markdown",
                             headers={"Content-Disposition": 'attachment; filename="datasetfit-report.md"'})


@app.get("/api/runs/{run_id}/loader")
def download_loader(run_id: str):
    try:
        content = make_loader(get_run(run_id))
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
