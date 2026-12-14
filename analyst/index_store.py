"""Frame-by-frame index in SQLite.

Why SQLite + FTS5: it is a real queryable store (time, object, location, free text)
with zero ops, works in a single deploy, and is the same idea as a vector/time
index you would later put on object stores + embeddings.
"""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from analyst.models import Alert, FrameEvent, Track


SCHEMA = """
CREATE TABLE IF NOT EXISTS frames (
    frame_id INTEGER PRIMARY KEY,
    ts TEXT NOT NULL,
    location TEXT NOT NULL,
    caption TEXT NOT NULL,
    lat REAL, lon REAL, alt_m REAL,
    heading_deg REAL, battery_pct REAL,
    docked INTEGER,
    detections_json TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS objects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    frame_id INTEGER NOT NULL,
    ts TEXT NOT NULL,
    location TEXT NOT NULL,
    track_id TEXT,
    object_type TEXT NOT NULL,
    label TEXT NOT NULL,
    color TEXT,
    make TEXT,
    model TEXT
);
CREATE TABLE IF NOT EXISTS tracks (
    track_id TEXT PRIMARY KEY,
    object_type TEXT,
    signature TEXT,
    label TEXT,
    first_seen TEXT,
    last_seen TEXT,
    visit_count INTEGER,
    locations_json TEXT,
    frame_ids_json TEXT
);
CREATE TABLE IF NOT EXISTS alerts (
    alert_id TEXT PRIMARY KEY,
    ts TEXT,
    frame_id INTEGER,
    severity TEXT,
    rule TEXT,
    title TEXT,
    message TEXT,
    recommendation TEXT,
    track_id TEXT,
    location TEXT
);
CREATE VIRTUAL TABLE IF NOT EXISTS frames_fts USING fts5(
    caption, location, objects, ts, frame_id UNINDEXED
);
"""


class FrameIndex:
    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()

    def reset(self) -> None:
        for table in ("frames", "objects", "tracks", "alerts", "frames_fts"):
            self.conn.execute(f"DELETE FROM {table}")
        self.conn.commit()

    def add_frame(self, frame: FrameEvent) -> None:
        tel = frame.telemetry
        self.conn.execute(
            """INSERT OR REPLACE INTO frames
               (frame_id, ts, location, caption, lat, lon, alt_m, heading_deg,
                battery_pct, docked, detections_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                frame.frame_id,
                frame.ts,
                frame.location,
                frame.caption,
                tel.lat,
                tel.lon,
                tel.alt_m,
                tel.heading_deg,
                tel.battery_pct,
                int(tel.docked),
                json.dumps([d.model_dump() for d in frame.detections]),
            ),
        )
        self.conn.execute("DELETE FROM objects WHERE frame_id = ?", (frame.frame_id,))
        object_blob = []
        for det in frame.detections:
            object_blob.append(det.label)
            self.conn.execute(
                """INSERT INTO objects
                   (frame_id, ts, location, track_id, object_type, label, color, make, model)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    frame.frame_id,
                    frame.ts,
                    frame.location,
                    det.track_id,
                    det.object_type,
                    det.label,
                    det.color,
                    det.make,
                    det.model,
                ),
            )
        self.conn.execute("DELETE FROM frames_fts WHERE frame_id = ?", (str(frame.frame_id),))
        self.conn.execute(
            "INSERT INTO frames_fts (caption, location, objects, ts, frame_id) VALUES (?, ?, ?, ?, ?)",
            (
                frame.caption,
                frame.location.replace("_", " "),
                " ".join(object_blob),
                frame.ts,
                str(frame.frame_id),
            ),
        )

    def upsert_track(self, track: Track) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO tracks
               (track_id, object_type, signature, label, first_seen, last_seen,
                visit_count, locations_json, frame_ids_json)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                track.track_id,
                track.object_type,
                track.signature,
                track.label,
                track.first_seen,
                track.last_seen,
                track.visit_count,
                json.dumps(track.locations),
                json.dumps(track.frame_ids),
            ),
        )

    def add_alert(self, alert: Alert) -> None:
        self.conn.execute(
            """INSERT OR REPLACE INTO alerts
               (alert_id, ts, frame_id, severity, rule, title, message,
                recommendation, track_id, location)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                alert.alert_id,
                alert.ts,
                alert.frame_id,
                alert.severity,
                alert.rule,
                alert.title,
                alert.message,
                alert.recommendation,
                alert.track_id,
                alert.location,
            ),
        )

    def commit(self) -> None:
        self.conn.commit()

    def search(
        self,
        query: str | None = None,
        object_type: str | None = None,
        label: str | None = None,
        location: str | None = None,
        ts_from: str | None = None,
        ts_to: str | None = None,
    ) -> list[dict]:
        if query:
            rows = self.conn.execute(
                """SELECT frame_id FROM frames_fts
                   WHERE frames_fts MATCH ?
                   ORDER BY rank""",
                (query,),
            ).fetchall()
            ids = [int(r["frame_id"]) for r in rows]
            if not ids:
                return []
            placeholders = ",".join("?" * len(ids))
            frames = self.conn.execute(
                f"SELECT * FROM frames WHERE frame_id IN ({placeholders}) ORDER BY ts",
                ids,
            ).fetchall()
        else:
            frames = self.conn.execute("SELECT * FROM frames ORDER BY ts").fetchall()

        out = []
        for row in frames:
            item = dict(row)
            item["detections"] = json.loads(item.pop("detections_json"))
            item["docked"] = bool(item["docked"])
            if location and item["location"] != location:
                continue
            if ts_from and item["ts"] < ts_from:
                continue
            if ts_to and item["ts"] > ts_to:
                continue
            if object_type and not any(d["object_type"] == object_type for d in item["detections"]):
                continue
            if label:
                blob = (item["caption"] + " " + json.dumps(item["detections"])).lower()
                if label.lower() not in blob:
                    continue
            out.append(item)
        return out

    def events_for_object(self, needle: str) -> list[dict]:
        return self.search(label=needle)

    def all_frames(self) -> list[dict]:
        return self.search()

    def all_alerts(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM alerts ORDER BY ts").fetchall()
        return [dict(r) for r in rows]

    def all_tracks(self) -> list[dict]:
        rows = self.conn.execute("SELECT * FROM tracks ORDER BY first_seen").fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["locations"] = json.loads(item.pop("locations_json"))
            item["frame_ids"] = json.loads(item.pop("frame_ids_json"))
            out.append(item)
        return out

    def logs(self) -> list[str]:
        lines = []
        for frame in self.all_frames():
            loc = frame["location"].replace("_", " ")
            hhmm = frame["ts"][11:16]
            dets = frame["detections"]
            if not dets:
                lines.append(f"Clear view at {loc}, {hhmm}.")
                continue
            for d in dets:
                label = d["label"]
                if label:
                    label = label[0].upper() + label[1:]
                lines.append(f"{label} spotted at {loc}, {hhmm}.")
        return lines
