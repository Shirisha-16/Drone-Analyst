"""Follow-up questions over the indexed mission.

The agent is tool-first: retrieve from SQLite, then phrase an answer.
No model key is required, so the deployed demo always works. If GROQ_API_KEY or
OPENAI_API_KEY is set, the same evidence is passed to an LLM for a richer reply.
"""

from __future__ import annotations

import os
import re
from typing import Any

from analyst.index_store import FrameIndex
from analyst.models import MissionSummary


def build_summary(index: FrameIndex, property_name: str) -> MissionSummary:
    frames = index.all_frames()
    tracks = index.all_tracks()
    alerts = index.all_alerts()
    counts: dict[str, int] = {}
    labels = []
    for t in tracks:
        counts[t["object_type"]] = counts.get(t["object_type"], 0) + 1
        labels.append(t["label"])
    f150 = next((t for t in tracks if "f150" in t["label"].lower() or "f150" in t.get("signature", "")), None)
    loiter = next((a for a in alerts if a["rule"] == "loitering_gate"), None)
    bag = next((a for a in alerts if a["rule"] == "unattended_object"), None)
    parts = [
        f"{property_name} patrol indexed {len(frames)} frames",
    ]
    if f150:
        parts.append(f"a {f150['label']} entered {f150['visit_count']} times")
    if loiter:
        parts.append("a person loitered at the main gate around midnight")
    if bag:
        parts.append("an unattended backpack was left at the gate")
    sentence = "; ".join(parts) + "."
    return MissionSummary(
        property_name=property_name,
        sentence=sentence,
        object_counts=counts,
        unique_objects=labels,
        alert_count=len(alerts),
        frame_count=len(frames),
    )


def answer(question: str, index: FrameIndex, summary: MissionSummary) -> dict[str, Any]:
    q = question.strip()
    ql = q.lower()
    tool, evidence = _retrieve(ql, index, summary)
    text = _deterministic_answer(ql, tool, evidence, summary)
    llm = _maybe_llm(q, text, evidence, summary)
    return {
        "question": q,
        "answer": llm or text,
        "tool": tool,
        "used_llm": bool(llm),
        "evidence": evidence,
    }


def _retrieve(ql: str, index: FrameIndex, summary: MissionSummary) -> tuple[str, list[dict]]:
    if any(w in ql for w in ("alert", "loiter", "midnight", "backpack", "unattended", "emergency")):
        alerts = index.all_alerts()
        if "midnight" in ql or "loiter" in ql:
            alerts = [a for a in alerts if a["rule"] == "loitering_gate" or "midnight" in a["message"].lower()]
        if "backpack" in ql or "unattended" in ql:
            alerts = [a for a in alerts if a["rule"] == "unattended_object"]
        return "list_alerts", alerts
    if any(w in ql for w in ("summary", "summarize", "what happened", "overview")):
        return "summarize", [summary.model_dump()]
    if any(w in ql for w in ("object", "what was in", "detected")):
        return "list_objects", index.all_tracks()
    if "telemetry" in ql or "altitude" in ql or "battery" in ql:
        return "telemetry", index.all_frames()[-3:]
    needle = _object_needle(ql)
    if needle:
        frames = index.events_for_object(needle)
        if needle == "truck":
            extra = index.events_for_object("f150") + index.events_for_object("pickup")
            seen = {f["frame_id"] for f in frames}
            for row in extra:
                if row["frame_id"] not in seen:
                    frames.append(row)
                    seen.add(row["frame_id"])
            frames.sort(key=lambda f: f["ts"])
        return "search_frames", frames
    if re.search(r"\d{2}:\d{2}", ql) or "after hours" in ql or "night" in ql:
        frames = index.search()
        if "after hours" in ql or "night" in ql:
            frames = [f for f in frames if f["ts"][11:13] >= "22" or f["ts"][11:13] < "06"]
        m = re.search(r"(\d{2}:\d{2})", ql)
        if m:
            hhmm = m.group(1)
            frames = [f for f in frames if f["ts"][11:16] == hhmm]
        return "search_frames", frames
    return "search_frames", index.search(query=_fts_query(ql) if ql else None)


def _object_needle(ql: str) -> str | None:
    for word in ("ford", "f150", "truck", "van", "sedan", "person", "hoodie", "backpack", "worker"):
        if word in ql:
            return word
    return None


def _fts_query(ql: str) -> str | None:
    tokens = re.findall(r"[a-z0-9]+", ql)
    stop = {"the", "a", "an", "all", "show", "me", "what", "where", "when", "is", "in", "of", "to", "and", "events"}
    keep = [t for t in tokens if t not in stop]
    return " ".join(keep) if keep else None


def _deterministic_answer(ql: str, tool: str, evidence: list[dict], summary: MissionSummary) -> str:
    if tool == "summarize":
        return summary.sentence
    if tool == "list_objects":
        if not evidence:
            return "No objects were indexed."
        names = ", ".join(f"{t['label']} ({t['track_id']}, {t['visit_count']} visit(s))" for t in evidence)
        return f"Indexed objects: {names}."
    if tool == "list_alerts":
        if not evidence:
            return "No alerts matched that question."
        return " ".join(a["message"] for a in evidence)
    if tool == "telemetry":
        last = evidence[-1]
        return (
            f"Latest telemetry at {last['location']}: alt {last['alt_m']} m, "
            f"battery {last['battery_pct']}%, heading {last['heading_deg']}°."
        )
    if not evidence:
        return "No indexed frames matched. Try 'show all truck events' or 'what objects were in the video?'."
    if "truck" in ql or "f150" in ql or "ford" in ql:
        times = [f"{f['ts'][11:16]} at {f['location'].replace('_',' ')}" for f in evidence]
        return f"Truck / Ford F150 events: " + "; ".join(times) + "."
    lines = []
    for f in evidence[:8]:
        labels = ", ".join(d["label"] for d in f["detections"]) or "no objects"
        lines.append(f"{f['ts'][11:16]} {f['location'].replace('_',' ')}: {labels}.")
    return " ".join(lines)


def _maybe_llm(question: str, fallback: str, evidence: list[dict], summary: MissionSummary) -> str | None:
    groq = os.getenv("GROQ_API_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")
    if not groq and not openai_key:
        return None
    prompt = (
        "You are a docked-drone security analyst for Northline Logistics Yard. "
        "Answer the operator using only the evidence. One to three sentences.\n"
        f"Question: {question}\n"
        f"Fallback: {fallback}\n"
        f"Day summary: {summary.sentence}\n"
        f"Evidence JSON (truncated): {str(evidence)[:4000]}"
    )
    try:
        if groq:
            import urllib.request

            req = urllib.request.Request(
                "https://api.groq.com/openai/v1/chat/completions",
                data=(
                    '{"model":"llama-3.1-8b-instant","messages":'
                    '[{"role":"user","content":'
                    + _json_str(prompt)
                    + "}],\"temperature\":0.2}"
                ).encode(),
                headers={
                    "Authorization": f"Bearer {groq}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                import json

                data = json.loads(resp.read().decode())
                return data["choices"][0]["message"]["content"].strip()
        if openai_key:
            import json
            import urllib.request

            body = json.dumps(
                {
                    "model": "gpt-4o-mini",
                    "temperature": 0.2,
                    "messages": [{"role": "user", "content": prompt}],
                }
            ).encode()
            req = urllib.request.Request(
                "https://api.openai.com/v1/chat/completions",
                data=body,
                headers={
                    "Authorization": f"Bearer {openai_key}",
                    "Content-Type": "application/json",
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=12) as resp:
                data = json.loads(resp.read().decode())
                return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
    return None


def _json_str(text: str) -> str:
    import json

    return json.dumps(text)
