from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from analyst.agent import answer
from analyst.docs_html import markdown_to_page
from analyst.pipeline import Mission

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
DB = ROOT / "data" / "runtime" / "mission.db"

mission = Mission(DB)
mission.run()

app = FastAPI(title="Northline Drone Security Analyst", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskBody(BaseModel):
    question: str


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "frames": len(mission.frames), "alerts": len(mission.alerts)}


@app.get("/api/mission")
def get_mission() -> dict:
    return mission.payload()


@app.get("/api/search")
def search(
    q: str | None = None,
    object_type: str | None = None,
    label: str | None = None,
    location: str | None = None,
    ts_from: str | None = None,
    ts_to: str | None = None,
) -> dict:
    rows = mission.index.search(
        query=q,
        object_type=object_type,
        label=label,
        location=location,
        ts_from=ts_from,
        ts_to=ts_to,
    )
    return {"count": len(rows), "frames": rows}


@app.get("/api/alerts")
def alerts(rule: str | None = Query(default=None)) -> dict:
    rows = mission.index.all_alerts()
    if rule:
        rows = [r for r in rows if r["rule"] == rule]
    return {"count": len(rows), "alerts": rows}


@app.get("/api/tracks")
def tracks() -> dict:
    return {"tracks": mission.index.all_tracks()}


@app.get("/api/summary")
def summary() -> dict:
    assert mission.summary is not None
    return mission.summary.model_dump()


@app.post("/api/ask")
def ask(body: AskBody) -> dict:
    assert mission.summary is not None
    return answer(body.question, mission.index, mission.summary)


@app.post("/api/rerun")
def rerun() -> dict:
    mission.run()
    return {"ok": True, "frames": len(mission.frames)}


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")


@app.get("/")
def home() -> FileResponse:
    return FileResponse(STATIC / "index.html")


@app.get("/report")
def report() -> HTMLResponse:
    return HTMLResponse(markdown_to_page(ROOT / "REPORT.md", "Northline — design report"))


@app.get("/spec")
def spec() -> HTMLResponse:
    return HTMLResponse(markdown_to_page(ROOT / "FEATURE_SPEC.md", "Northline — feature spec"))
