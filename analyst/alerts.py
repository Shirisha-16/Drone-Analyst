"""Deterministic security rules over tracks + telemetry.

Rules are code, not a prompt. Tests can prove 'midnight loitering fires' without
an LLM. The model is used later for wording and follow-up questions, not for
whether an alert exists.
"""

from __future__ import annotations

from datetime import datetime

from analyst.models import Alert, FrameEvent, Track
from analyst.tracker import ObjectTracker

AFTER_HOURS_START = 22
AFTER_HOURS_END = 6
LOITER_MINUTES = 15
PERSON_FRAMES_AT_GATE = 3


def _hour(ts: str) -> int:
    return datetime.fromisoformat(ts).hour


def _after_hours(ts: str) -> bool:
    h = _hour(ts)
    return h >= AFTER_HOURS_START or h < AFTER_HOURS_END


def evaluate_frame(
    frame: FrameEvent,
    tracker: ObjectTracker,
    prior_alerts: list[Alert],
) -> list[Alert]:
    alerts: list[Alert] = []
    existing = {(a.rule, a.track_id, a.location) for a in prior_alerts}

    def emit(**kwargs) -> None:
        key = (kwargs["rule"], kwargs.get("track_id"), kwargs.get("location"))
        if key in existing:
            return
        alerts.append(
            Alert(
                alert_id=f"ALT-{len(prior_alerts) + len(alerts) + 1:03d}",
                ts=frame.ts,
                frame_id=frame.frame_id,
                **kwargs,
            )
        )

    people_here = [d for d in frame.detections if d.object_type == "person"]
    vehicles = [d for d in frame.detections if d.object_type == "vehicle"]
    bags = [d for d in frame.detections if d.object_type == "bag"]

    if _after_hours(frame.ts) and people_here and frame.location != "drone_dock":
        for det in people_here:
            emit(
                severity="high",
                rule="after_hours_person",
                title="Person on site after hours",
                message=(
                    f"{det.label.capitalize()} at {frame.location.replace('_', ' ')} "
                    f"at {frame.ts[11:16]}."
                ),
                recommendation="Notify night security and keep the drone on the gate until the person leaves.",
                track_id=det.track_id,
                location=frame.location,
            )

    if _after_hours(frame.ts) and vehicles and frame.location == "main_gate":
        for det in vehicles:
            emit(
                severity="medium",
                rule="after_hours_vehicle",
                title="Vehicle at gate after hours",
                message=(
                    f"{det.label} stopped at the main gate after hours "
                    f"({frame.ts[11:16]}). No badge activity in the caption."
                ),
                recommendation="Challenge over the gate intercom and log the plate if the camera resolves one.",
                track_id=det.track_id,
                location=frame.location,
            )

    gate_person_frames = [
        d
        for d in people_here
        if d.track_id and frame.location == "main_gate"
    ]
    for det in gate_person_frames:
        track: Track | None = tracker.tracks.get(det.track_id or "")
        if not track:
            continue
        at_gate = sum(1 for loc in track.location_history if loc == "main_gate")
        dwell = tracker.dwell_minutes(track.track_id)
        if at_gate >= PERSON_FRAMES_AT_GATE or dwell >= LOITER_MINUTES:
            midnight = _hour(frame.ts) == 0
            emit(
                severity="critical",
                rule="loitering_gate",
                title="Person loitering at main gate",
                message=(
                    f"Person loitering at main gate"
                    f"{' at midnight' if midnight else ''}, {frame.ts[11:16]}. "
                    f"Seen on {at_gate} frames, ~{int(dwell)} min dwell."
                ),
                recommendation="Dispatch a guard to the pedestrian latch and hold the drone on the gate.",
                track_id=det.track_id,
                location=frame.location,
            )

    for det in frame.detections:
        if det.object_type != "vehicle" or not det.track_id:
            continue
        track = tracker.tracks.get(det.track_id)
        if track and track.visit_count >= 2 and frame.location == "main_gate":
            emit(
                severity="info",
                rule="repeat_vehicle",
                title="Repeat vehicle of interest",
                message=(
                    f"{track.label} entered {track.visit_count} times today "
                    f"(first {track.first_seen[11:16]}, again {frame.ts[11:16]})."
                ),
                recommendation="Keep the track in the watch list; not an alarm by itself.",
                track_id=track.track_id,
                location=frame.location,
            )

    for det in bags:
        if det.action == "unattended":
            emit(
                severity="high",
                rule="unattended_object",
                title="Unattended bag at gate",
                message=f"Unattended {det.label} at {frame.location.replace('_', ' ')}, {frame.ts[11:16]}.",
                recommendation="Treat as a suspicious object until a guard inspects it.",
                track_id=det.track_id,
                location=frame.location,
            )

    return alerts
