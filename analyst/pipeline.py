"""End-to-end ingest: simulate -> perceive -> track -> alert -> index."""

from __future__ import annotations

from pathlib import Path

from analyst.agent import build_summary
from analyst.alerts import evaluate_frame
from analyst.index_store import FrameIndex
from analyst.models import Alert, FrameEvent, MissionSummary, Track
from analyst.perception import enrich_frame
from analyst.scenario import PROPERTY, load_raw_frames
from analyst.tracker import ObjectTracker


class Mission:
    def __init__(self, db_path: str | Path) -> None:
        self.index = FrameIndex(db_path)
        self.tracker = ObjectTracker()
        self.frames: list[FrameEvent] = []
        self.alerts: list[Alert] = []
        self.summary: MissionSummary | None = None

    def run(self) -> "Mission":
        self.index.reset()
        self.tracker = ObjectTracker()
        self.frames = []
        self.alerts = []
        for raw in load_raw_frames():
            frame = enrich_frame(raw)
            frame.detections = self.tracker.update(frame)
            self.frames.append(frame)
            self.index.add_frame(frame)
            for track in self.tracker.tracks.values():
                self.index.upsert_track(track)
            new_alerts = evaluate_frame(frame, self.tracker, self.alerts)
            for alert in new_alerts:
                self.alerts.append(alert)
                self.index.add_alert(alert)
        self.index.commit()
        self.summary = build_summary(self.index, PROPERTY["name"])
        return self

    def payload(self) -> dict:
        assert self.summary is not None
        return {
            "property": PROPERTY,
            "summary": self.summary.model_dump(),
            "frames": [f.model_dump() for f in self.frames],
            "tracks": [t.model_dump() for t in self.tracker.tracks.values()],
            "alerts": [a.model_dump() for a in self.alerts],
            "logs": self.index.logs(),
        }
