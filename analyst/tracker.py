"""Persist object identity across frames.

Re-ID here is signature-based (type + color + make/model), not appearance
embeddings. That is enough to answer 'the blue Ford F150 entered twice' and
'same person still at the gate' without a GPU. Later this becomes ReID/BoT-SORT.
"""

from __future__ import annotations

from collections import defaultdict

from analyst.models import Detection, FrameEvent, Track


class ObjectTracker:
    def __init__(self) -> None:
        self._seq = defaultdict(int)
        self._live: dict[str, Track] = {}
        self.tracks: dict[str, Track] = {}

    def update(self, frame: FrameEvent) -> list[Detection]:
        assigned: list[Detection] = []
        seen_now: set[str] = set()
        for det in frame.detections:
            sig = det.signature or det.label
            track = self._live.get(sig) or self._continue_person(det, frame)
            if track is None:
                self._seq[det.object_type] += 1
                tid = f"{det.object_type[:3].upper()}-{self._seq[det.object_type]:03d}"
                track = Track(
                    track_id=tid,
                    object_type=det.object_type,
                    signature=sig,
                    label=det.label,
                    first_seen=frame.ts,
                    last_seen=frame.ts,
                    visit_count=1,
                    locations=[frame.location],
                    location_history=[frame.location],
                    frame_ids=[frame.frame_id],
                )
                self._live[sig] = track
                self.tracks[tid] = track
            else:
                gap = _minutes_between(track.last_seen, frame.ts)
                # A long gap at the gate counts as a new visit, not one parked stay.
                new_visit = frame.location == "main_gate" and gap >= 30
                if new_visit:
                    track.visit_count += 1
                track.last_seen = frame.ts
                track.frame_ids.append(frame.frame_id)
                track.location_history.append(frame.location)
                if frame.location not in track.locations:
                    track.locations.append(frame.location)
            det.track_id = track.track_id
            self._live[sig] = track
            seen_now.add(sig)
            assigned.append(det)
        return assigned

    def _continue_person(self, det: Detection, frame: FrameEvent) -> Track | None:
        """Keep a person ID when the caption drops a detail (hoodie) but they never left the zone."""
        if det.object_type != "person":
            return None
        best: Track | None = None
        for track in self.tracks.values():
            if track.object_type != "person":
                continue
            if not track.location_history or track.location_history[-1] != frame.location:
                continue
            if _minutes_between(track.last_seen, frame.ts) > 30:
                continue
            best = track
        return best

    def dwell_minutes(self, track_id: str) -> float:
        track = self.tracks.get(track_id)
        if not track:
            return 0.0
        return _minutes_between(track.first_seen, track.last_seen)


def _minutes_between(a: str, b: str) -> float:
    from datetime import datetime

    return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60.0
