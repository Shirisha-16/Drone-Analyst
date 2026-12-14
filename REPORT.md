# Report — Northline Drone Security Analyst

FlytBase Agentic AI assignment. Built as a working prototype you can open, query, and replay. Code is the argument; this document is how the work was directed.

## 1. What I built

A **docked-drone security analyst** for one yard (Northline Logistics). It:

- Ingests **simulated telemetry + frame captions** as if a camera/VLM were streaming.
- Turns captions into **objects** (vehicles, people, bags).
- **Tracks** the same object across the day (blue Ford F150 enters twice).
- **Alerts** on rules: after-hours person/vehicle, gate loitering at midnight, unattended bag, repeat vehicle.
- **Indexes every frame** in SQLite + FTS5, queryable by time, zone, object, or free text.
- Answers **follow-up questions** from that index.
- Shows a **SOC-style dashboard** with patrol replay, logs, alerts, search, and chat.

The assignment’s example outputs are produced literally:

- Log: `Blue Ford F150 spotted at garage, 12:00.`
- Alert: `Person loitering at main gate at midnight, 00:01.`
- Query: “show all truck events” returns the F150 frames including 12:00 and 16:40.

## 2. Approach and design

I split the problem the way a real FlytBase pipeline would, even though frames here are text.

```
Simulator  →  Perception  →  Tracker  →  Alert rules  →  SQLite index
   (captions + GPS)   (VLM stand-in)  (object IDs)   (deterministic)    (queryable memory)

Query agent  →  retrieve evidence  →  phrase answer  (optional LLM)
Dashboard    →  replay + search + ask
```

**Why this split.** Correctness and tests live in perception, tracking, and rules. The model is not allowed to decide whether midnight loitering “counts.” Evaluation asks for relevant alerts *and* reasoning about scale. A prompt-only agent would demo well and fail both.

**Data contract.** Each frame is `{timestamp, location, caption, telemetry}`. That is the same envelope a later stack would fill with RTSP + MAVLink + a VLM caption. Swapping the simulator does not rewrite the rest of the system.

**Scenario as a test fixture.** Sixteen frames compress a day: quiet dock, F150 in twice, daytime van and workers, after-hours sedan, hoodie at the gate through midnight, backpack left behind. I wrote the story first so rules and queries had something true to hit.

## 3. Decisions (and why)

### 3.1 Captions instead of pixels

The brief says to simulate frames with text. I treated captions as **the VLM output**, not as a shortcut around vision. Perception is a parser over that contract. A later YOLO/CLIP/VLM drops in behind `parse_caption()` without touching tracker, alerts, or FTS.

I did **not** ship CLIP or BLIP in the prototype. They would add GPU, model download, and a fake “accuracy” number on synthetic images, without proving the agent loop. The scoring rubric cares that frames are described meaningfully, objects persist, and alerts fire — not that we hosted ViT-B/32.

### 3.2 Signature tracking instead of appearance Re-ID

Track ID is `type | color | make | model` (e.g. `vehicle|pickup|blue|ford|f150`). A 30+ minute gap **at the main gate** increments `visit_count`. That is enough for “entered twice today.” Appearance embeddings belong after you have real video and occlusion. For a docked, repeating patrol, gate-crossing is the visit that matters, not every garage re-sight.

### 3.3 Rules in code, language in the agent

Alerts are Python predicates:

| Rule | Why it exists |
| --- | --- |
| After-hours person (22:00–06:00) | Property is closed; a person is already a safety event. |
| After-hours vehicle at gate | Unbadged sedan is the classic tailgate/intrusion start. |
| Loitering at main gate (≥3 frames or ≥15 min) | Matches the brief’s midnight example; dwell + frame count so sparse patrols still fire. |
| Repeat vehicle | Watch list, severity `info` — not an alarm. Owners care, guards should not be paged. |
| Unattended bag | Left object after the person leaves; different from loitering. |

Recommendations are attached to each alert so the dashboard is an **analyst**, not a log dump.

### 3.4 SQLite + FTS5 for the frame index

The brief asks to index frames and learn a store. Options I considered:

| Option | Rejected / kept | Why |
| --- | --- | --- |
| JSON file | Rejected | Not queryable; no FTS; would not teach indexing. |
| Vector DB (Chroma/FAISS) | Deferred | Useful for “frames like this clip,” overkill for time/object filters on 16–10k captions, extra deploy surface. |
| Postgres + pgvector | Deferred | Right at fleet scale; wrong for a one-process demo reviewers can open. |
| **SQLite + FTS5** | **Kept** | Real SQL, time range, object column, full-text (`hoodie`), zero ops, survives a Render dyno. |

Scale path: same schema, Postgres partition by day, object table as the entity index, embeddings in a side table keyed by `frame_id`. The query agent already talks to `search()`, not to files.

### 3.5 Tool-first agent, optional LLM

Follow-ups (“what objects were in the video?”, “show all truck events”) are **retrieve then phrase**. Routing is keyword/tool selection against the index. If `GROQ_API_KEY` or `OPENAI_API_KEY` is set, the same evidence is sent to a small chat model for wording. If not, the deterministic answer still ships.

**Why not LangChain.** A 16-frame mission does not need a graph of agents. A tool list over SQLite is the same idea, readable in one file, and testable without mocking a chain. If the stack later adds a real VLM, LangGraph/Crew would sit *around* these tools, not replace them.

### 3.6 Python + FastAPI + static SOC UI

Python matches the brief and the rest of drone/vision tooling. FastAPI is one process: API + dashboard. No Node build, no two deploys. The UI is a dark operations console because reviewers open a **link**, not a repo — they need to see logs, alerts, and queries in one pass.

I did not use Streamlit. It is faster to sketch and worse as a presentable security console.

### 3.7 No API key required for the live demo

Reviewers will not paste OpenAI keys. The prototype must be correct with rules + index alone. LLM is a brownie-point phrasing layer, not the source of truth.

## 4. Assumptions

- One property, one drone, repeating waypoints (dock, gate, parking, garage, loading dock, east fence).
- Captions are a stand-in for a VLM; they are slightly noisy English, not COCO labels.
- “Same” vehicle means same coarse signature, not a plate (plates are a next-step sensor).
- After hours is 22:00–06:00 for this yard; real sites would load a schedule.
- Patrol is sparse (minutes between frames). Loitering therefore uses **dwell or frame count**, not “30 fps in ROI.”
- Telemetry is GPS + alt + heading + battery + docked flag, enough to bind an object to a zone.

## 5. Testing

`pytest` covers the behaviours the brief names plus emergency paths.

| Case | What must be true |
| --- | --- |
| Truck logged | Log contains `Blue Ford F150 spotted at garage, 12:00.` |
| Repeat visit | F150 `visit_count == 2` |
| Midnight alert | `loitering_gate` message includes `00:01` and main gate |
| After hours | Dark sedan at 22:10 raises `after_hours_vehicle` |
| Unattended object | Backpack raises `unattended_object` |
| Index by object/time/zone | F150 frames include 12:00 and 16:40; night window; `main_gate` filter |
| FTS | Query `hoodie` only returns hoodie captions |
| Agent | Truck question cites both times; midnight question mentions loiter |
| HTTP | `/` serves the dashboard; `/api/ask` answers |

Dynamic input is the search box and `/api/ask`. Emergency input is the midnight + backpack stretch of the scenario.

## 6. Results (from a full mission run)

- 16 frames indexed, several tracks (F150, van, sedan, workers/driver, hoodie person, backpack).
- F150: gate 11:52, garage 12:00, gate again 16:40, garage 16:45 → **two entries**.
- Alerts include after-hours sedan, after-hours person, **critical loitering at 00:01**, unattended backpack, info-level repeat vehicle.
- One-sentence summary names the F150’s two visits, midnight loitering, and the bag.

## 7. Scalability (how this survives real video)

The prototype is 16 frames. A docked drone at 1 fps is ~86k frames/day. The architecture is built so that number is an **ops problem**, not a rewrite:

1. **Perception** becomes a GPU worker (YOLO/VLM) writing the same `Detection` schema. Burst to a queue (NATS/Kafka), do not run detection in the API process.
2. **Tracker** becomes BoT-SORT / ReID on the worker; visit logic stays “gate crossing + time gap.”
3. **Alerts** stay in the API or a rules service. They only see tracks, not pixels. That keeps paging decisions auditable.
4. **Index:** day-partitioned Postgres; FTS or OpenSearch on captions; pgvector on clip embeddings for “frames like this.” Object table is the entity index (`track_id`, visits).
5. **Hot path vs cold path.** Alerts and last N minutes live in memory/Redis. Historical “show all trucks last month” hits the warehouse.
6. **Dashboard** already polls a mission snapshot; live would be WebSocket of new frames + alerts.

What would *not* scale: stuffing raw frames into SQLite on the web dyno, or asking an LLM to watch every frame.

## 8. Experimentation (what I tried conceptually, what I kept)

- **LLM-as-detector:** rejected for tests and cost; captions already are the detector output.
- **Vector search only:** rejected as the primary index; operators ask “when / what / where,” not “nearest neighbour to this embedding.”
- **One giant prompt with the whole day:** works at 16 frames, dies at 86k. Retrieval is the product.
- **Severity for repeat vehicles as high:** too noisy; owners want the fact, not a page.
- **Loitering by wall-clock only:** too slow if the drone visits the gate every 20 minutes; combined with frame count.

The “fresh” piece is not a new model. It is treating the docked drone as a **memory system** (tracks + FTS + rules) with an analyst on top, which is how this survives FlytBase’s real telemetry/video mix.

## 9. AI tool usage (this session)

I used Cursor (Grok) as the implementation partner, not as an unsupervised generator.

- I specified the product split (perceive / track / rule / index / ask) before files existed.
- I chose SQLite FTS, deterministic alerts, and optional LLM after comparing CLIP, LangChain, and Streamlit.
- The scenario, rule thresholds, and tests were written to match the brief’s examples on purpose.
- Generated code was checked for visit counting, loitering conditions, and log string format so evaluation cases would actually pass.

I had not used SQLite FTS5 in a drone-style pipeline before; the index module is the “learn it and build it” item from the brief.

## 10. Next steps (if this were a FlytBase sprint)

- Replace captions with a VLM on sampled keyframes; keep 1 Hz telemetry.
- Plate OCR at the gate only (not every waypoint).
- Site schedule and geofence polygons instead of named zones.
- Operator feedback loop: dismiss / confirm alert writes a label for rules and models.
- Multi-drone: one index per site, agent scoped by `site_id`.
- Load test the query path at 100k frames/day.

## 11. What reviewers should click

1. Replay patrol — watch F150 at noon, then midnight at the gate.
2. Logs — confirm the garage 12:00 line.
3. Alerts — critical loitering + backpack.
4. Frame index — search `truck` / `hoodie`.
5. Ask the agent — the three canned questions.

Video walkthrough script: `VIDEO_SCRIPT.md`. Feature spec: `FEATURE_SPEC.md`.
