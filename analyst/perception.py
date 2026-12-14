"""Turn frame captions into structured detections.

Why parse captions instead of shipping YOLO weights: the assignment asks for a
prototype of the *agent loop* (detect -> remember -> alert -> query), not a
trained detector. The parser is the stand-in for a VLM. Swap this module later
for CLIP/YOLO without touching tracker, alerts, or the index.
"""

from __future__ import annotations

import re

from analyst.models import Detection, FrameEvent

COLORS = (
    "blue",
    "white",
    "black",
    "dark",
    "red",
    "silver",
    "gray",
    "grey",
)
VEHICLES = (
    ("ford f150", "pickup", "Ford", "F150"),
    ("f150", "pickup", "Ford", "F150"),
    ("sedan", "sedan", None, None),
    ("van", "van", None, None),
    ("truck", "truck", None, None),
    ("suv", "suv", None, None),
)
PERSON_WORDS = ("person", "driver", "worker", "workers", "hoodie")
OBJECT_WORDS = (("backpack", "bag"), ("package", "package"), ("pallet", "cargo"))
ACTIONS = (
    "entered",
    "parked",
    "loitering",
    "unloading",
    "walking",
    "stopped",
    "testing",
    "left",
)


def _color(text: str) -> str | None:
    for color in COLORS:
        if re.search(rf"\b{color}\b", text):
            return "black" if color == "dark" else color
    return None


def parse_caption(caption: str) -> list[Detection]:
    text = caption.lower()
    detections: list[Detection] = []
    seen: set[str] = set()

    for key, subtype, make, model in VEHICLES:
        if key in text:
            color = _color(text)
            label_parts = [p for p in (color, make, model or subtype) if p]
            label = " ".join(label_parts)
            sig = "|".join(["vehicle", subtype, color or "", make or "", model or ""]).lower()
            if sig not in seen:
                detections.append(
                    Detection(
                        label=label,
                        object_type="vehicle",
                        color=color,
                        make=make,
                        model=model or subtype,
                        action=next((a for a in ACTIONS if a in text), None),
                        signature=sig,
                        confidence=0.93 if make else 0.86,
                    )
                )
                seen.add(sig)
            break

    person_denied = any(
        phrase in text
        for phrase in ("no people", "has left", "person has left", "no person")
    )
    if not person_denied and any(w in text for w in PERSON_WORDS):
        color = _color(text)
        hoodie = "hoodie" in text
        vest = "high-vis" in text or "high vis" in text
        label = "person"
        if hoodie:
            label = "person in dark hoodie"
        elif vest:
            label = "person in high-vis vest"
        elif "driver" in text:
            label = "driver"
        elif "worker" in text:
            label = "worker"
        sig = "|".join(["person", color or "", "hoodie" if hoodie else "", "vest" if vest else ""])
        if sig not in seen:
            detections.append(
                Detection(
                    label=label,
                    object_type="person",
                    color=color,
                    action=next((a for a in ACTIONS if a in text), "present"),
                    signature=sig,
                    confidence=0.9,
                )
            )
            seen.add(sig)

    for word, otype in OBJECT_WORDS:
        if word in text:
            color = _color(text)
            sig = f"object|{otype}|{color or ''}"
            if sig not in seen:
                detections.append(
                    Detection(
                        label=f"{color + ' ' if color else ''}{word}".strip(),
                        object_type=otype,
                        color=color,
                        action="unattended" if "unattended" in text else "present",
                        signature=sig,
                        confidence=0.88,
                    )
                )
                seen.add(sig)

    return detections


def enrich_frame(frame: FrameEvent) -> FrameEvent:
    frame.detections = parse_caption(frame.caption)
    return frame
