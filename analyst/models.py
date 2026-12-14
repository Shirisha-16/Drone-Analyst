from __future__ import annotations

from pydantic import BaseModel, Field


class Telemetry(BaseModel):
    lat: float
    lon: float
    alt_m: float
    heading_deg: float
    battery_pct: float
    airspeed_mps: float = 0.0
    docked: bool = False


class Detection(BaseModel):
    label: str
    object_type: str
    color: str | None = None
    make: str | None = None
    model: str | None = None
    action: str | None = None
    confidence: float = 0.9
    track_id: str | None = None
    signature: str | None = None


class FrameEvent(BaseModel):
    frame_id: int
    ts: str
    location: str
    caption: str
    telemetry: Telemetry
    detections: list[Detection] = Field(default_factory=list)


class Track(BaseModel):
    track_id: str
    object_type: str
    signature: str
    label: str
    first_seen: str
    last_seen: str
    visit_count: int
    locations: list[str]
    location_history: list[str] = Field(default_factory=list)
    frame_ids: list[int]


class Alert(BaseModel):
    alert_id: str
    ts: str
    frame_id: int
    severity: str
    rule: str
    title: str
    message: str
    recommendation: str
    track_id: str | None = None
    location: str | None = None


class MissionSummary(BaseModel):
    property_name: str
    sentence: str
    object_counts: dict[str, int]
    unique_objects: list[str]
    alert_count: int
    frame_count: int
