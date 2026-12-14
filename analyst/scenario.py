"""Simulated docked-drone patrol of Northline Logistics Yard.

Frames are captions on purpose: the assignment allows text stand-ins for video,
and this is the same contract a VLM captioner would later fill.
"""

from __future__ import annotations

from analyst.models import FrameEvent, Telemetry

PROPERTY = {
    "name": "Northline Logistics Yard",
    "owner_value": "A 24/7 yard where a docked drone covers gate, garage, and dock so staff are not watching every feed.",
    "zones": {
        "drone_dock": {"lat": 37.44262, "lon": -122.14322, "alt": 1.2},
        "main_gate": {"lat": 37.44241, "lon": -122.14351, "alt": 18.0},
        "parking": {"lat": 37.44195, "lon": -122.14305, "alt": 22.0},
        "garage": {"lat": 37.44168, "lon": -122.14262, "alt": 16.0},
        "loading_dock": {"lat": 37.44142, "lon": -122.14284, "alt": 14.0},
        "perimeter_east": {"lat": 37.44202, "lon": -122.14182, "alt": 28.0},
    },
}

# Compressed 12h patrol. Each item is what the camera/VLM would emit at that waypoint.
_RAW = [
    {
        "ts": "2026-12-12T11:45:00",
        "location": "drone_dock",
        "caption": "Frame 1: docked drone on the charging pad. Yard is quiet, no people or vehicles in view.",
        "battery": 100,
        "docked": True,
        "airspeed": 0,
        "heading": 180,
    },
    {
        "ts": "2026-12-12T11:52:00",
        "location": "main_gate",
        "caption": "Frame 2: a blue Ford F150 entered the main gate and paused at the badge reader.",
        "battery": 97,
        "heading": 210,
    },
    {
        "ts": "2026-12-12T12:00:00",
        "location": "garage",
        "caption": "Frame 3: blue Ford F150 parked at the garage. Driver walking toward the office door.",
        "battery": 94,
        "heading": 95,
    },
    {
        "ts": "2026-12-12T12:08:00",
        "location": "parking",
        "caption": "Frame 4: empty visitor parking. One person in a high-vis vest walking between cars.",
        "battery": 91,
        "heading": 140,
    },
    {
        "ts": "2026-12-12T14:20:00",
        "location": "loading_dock",
        "caption": "Frame 5: a white delivery van backed into the loading dock. Two workers unloading pallets.",
        "battery": 86,
        "heading": 270,
    },
    {
        "ts": "2026-12-12T14:28:00",
        "location": "loading_dock",
        "caption": "Frame 6: white van still at the loading dock. Workers stacking boxes on a pallet jack.",
        "battery": 84,
        "heading": 268,
    },
    {
        "ts": "2026-12-12T16:40:00",
        "location": "main_gate",
        "caption": "Frame 7: the same blue Ford F150 entered the main gate a second time today.",
        "battery": 78,
        "heading": 208,
    },
    {
        "ts": "2026-12-12T16:45:00",
        "location": "garage",
        "caption": "Frame 8: blue Ford F150 at the garage again. No other vehicles nearby.",
        "battery": 76,
        "heading": 92,
    },
    {
        "ts": "2026-12-12T18:10:00",
        "location": "perimeter_east",
        "caption": "Frame 9: east fence line is clear. No people, no cut fencing, no objects on the ground.",
        "battery": 71,
        "heading": 90,
    },
    {
        "ts": "2026-12-12T21:55:00",
        "location": "drone_dock",
        "caption": "Frame 10: drone back on the dock for a battery top-up. Yard lights on, no activity.",
        "battery": 68,
        "docked": True,
        "airspeed": 0,
        "heading": 180,
    },
    {
        "ts": "2026-12-12T22:10:00",
        "location": "main_gate",
        "caption": "Frame 11: an unknown dark sedan stopped at the main gate after hours. Engine idling, no badge scan.",
        "battery": 96,
        "heading": 212,
    },
    {
        "ts": "2026-12-12T23:40:00",
        "location": "main_gate",
        "caption": "Frame 12: a person in a dark hoodie standing near the main gate, looking toward the camera.",
        "battery": 93,
        "heading": 214,
    },
    {
        "ts": "2026-12-12T23:48:00",
        "location": "main_gate",
        "caption": "Frame 13: the same person in a dark hoodie is still loitering near the main gate.",
        "battery": 91,
        "heading": 214,
    },
    {
        "ts": "2026-12-13T00:01:00",
        "location": "main_gate",
        "caption": "Frame 14: the same person in a dark hoodie is still loitering near the main gate at midnight, now testing the pedestrian latch.",
        "battery": 88,
        "heading": 216,
    },
    {
        "ts": "2026-12-13T00:08:00",
        "location": "main_gate",
        "caption": "Frame 15: person has left. An unattended black backpack sits against the main gate post.",
        "battery": 86,
        "heading": 215,
    },
    {
        "ts": "2026-12-13T00:18:00",
        "location": "perimeter_east",
        "caption": "Frame 16: east perimeter still clear. Backpack remains a gate-side concern, not visible from here.",
        "battery": 83,
        "heading": 88,
    },
]


def load_raw_frames() -> list[FrameEvent]:
    frames: list[FrameEvent] = []
    for i, row in enumerate(_RAW, start=1):
        zone = PROPERTY["zones"][row["location"]]
        docked = bool(row.get("docked", False))
        frames.append(
            FrameEvent(
                frame_id=i,
                ts=row["ts"],
                location=row["location"],
                caption=row["caption"],
                telemetry=Telemetry(
                    lat=zone["lat"],
                    lon=zone["lon"],
                    alt_m=zone["alt"] if not docked else 1.2,
                    heading_deg=row.get("heading", 0),
                    battery_pct=row["battery"],
                    airspeed_mps=row.get("airspeed", 6.5 if not docked else 0.0),
                    docked=docked,
                ),
            )
        )
    return frames
