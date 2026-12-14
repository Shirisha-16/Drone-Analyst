# Walkthrough script (5–8 minutes, with voice)

Record the dashboard in the browser. Speak this; do not submit a silent video.

## 0:00–0:40 — Problem (process, ~20%)

“FlytBase asked for a drone security analyst on a fixed property. I did not start by prompting a model to ‘watch video.’ I split the job: ingest telemetry with each frame, parse objects, keep IDs across the day, fire rules immediately, and index every frame so we can ask questions later.”

Show `FEATURE_SPEC.md` or the architecture diagram in `REPORT.md` for a few seconds.

## 0:40–6:30 — Demo (~80%)

1. Open the deployed link. Point at KPIs: frames, objects, alerts, F150 visits = 2.
2. Read the one-sentence summary.
3. Hit **Replay patrol**. Narrate:
   - Docked drone, then blue F150 at the gate and garage at 12:00.
   - White van at the loading dock (daytime, no alarm).
   - F150 **second entry** at 16:40 — visit count is how we remember, not a second anonymous truck.
   - After hours: unknown sedan, then a hoodie at the gate, still there at 00:01.
4. Alerts pane: after-hours vehicle, person, **critical loitering at midnight**, unattended backpack, info-level repeat vehicle. Read the recommendation on loitering.
5. Logs: find `Blue Ford F150 spotted at garage, 12:00.`
6. Frame index: search `hoodie`, then object `truck`. Show time + zone filters.
7. Ask the agent:
   - “What objects were in the video?”
   - “Show all truck events”
   - “What happened at midnight?”
   Mention the answer is retrieved from SQLite; an LLM is optional for wording.

## 6:30–7:30 — Scale

“Sixteen frames here. A real docked bird at one frame per second is tens of thousands a day. Detection would move to a GPU worker. This API would still only see tracks. Postgres replaces SQLite with the same schema. We would not send every frame to an LLM.”

## Close

“The prototype is the agent loop FlytBase would wrap around live video and telemetry: remember, interrupt, and answer.”
