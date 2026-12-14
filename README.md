# Northline Drone Security Analyst

Prototype for the FlytBase Agentic AI assignment: a docked drone watches one property, indexes every frame with telemetry, remembers objects across the day, and raises security alerts.

## Run locally

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pytest
uvicorn analyst.server:app --reload --port 8000
```

Open http://127.0.0.1:8000

Optional: set `GROQ_API_KEY` or `OPENAI_API_KEY` if you want LLM-phrased answers. The demo is fully usable without a key.

## Deploy

One web process. Dockerfile and `render.yaml` are included.

```bash
uvicorn analyst.server:app --host 0.0.0.0 --port $PORT
```

## Try on the dashboard

- Replay the patrol (captions + telemetry).
- Search the frame index for `hoodie`, `truck`, or zone `main_gate`.
- Ask: “What objects were in the video?”, “Show all truck events”, “What happened at midnight?”

## Docs

- `FEATURE_SPEC.md` — value and requirements
- `REPORT.md` — decisions, tests, scale, AI usage
- `VIDEO_SCRIPT.md` — 5–8 minute walkthrough
