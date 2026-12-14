# Deploy (needed for FlytBase)

The assignment requires a **live URL**, not GitHub. A Cloudflare quick tunnel is only as long as this PC stays awake.

## Durable option: Render

1. Push this folder to GitHub.
2. On [render.com](https://render.com) create a Web Service from that repo.
3. Use Docker, or:
   - Build: `pip install -r requirements.txt`
   - Start: `uvicorn analyst.server:app --host 0.0.0.0 --port $PORT`
4. Leave the service running while they review.

`Dockerfile`, `Procfile`, and `render.yaml` are already in the repo.

## After it is live

- Deployed link: `https://<your-service>.onrender.com`
- Report: upload `REPORT.md` to Google Drive (anyone with the link) **or** send `/report` on the deployed app plus a Drive copy
- Video: follow `VIDEO_SCRIPT.md` (must have your voice)
