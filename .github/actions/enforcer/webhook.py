"""Thin FastAPI shim for the Path B worker.

Verifies the webhook signature, filters to reviewable pull_request events, and
hands the payload to app_worker.process_pull_request in a background task so the
webhook returns 200 immediately (the LLM review takes seconds; GitHub expects a
fast ack). BackgroundTasks is fine at test-deployment volume — swap for a real
queue (Redis/RQ, Cloud Tasks) when throughput warrants durability.

    GITHUB_APP_ID, GITHUB_WEBHOOK_SECRET, GITHUB_APP_PRIVATE_KEY[_PATH],
    LITELLM_BASE_URL/API_KEY/MODEL, DATABASE_URL   (see .env.example)

    python -m uvicorn webhook:app --host 0.0.0.0 --port 8080
"""
import json
import os

from fastapi import BackgroundTasks, FastAPI, Request, Response

from app_worker import is_reviewable_event, process_pull_request, verify_signature

app = FastAPI(title="Lintito enforcer webhook")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.post("/webhook")
async def webhook(request: Request, background_tasks: BackgroundTasks):
    body = await request.body()
    secret = os.environ["GITHUB_WEBHOOK_SECRET"].encode()
    if not verify_signature(secret, body, request.headers.get("X-Hub-Signature-256", "")):
        return Response(status_code=401)

    payload = json.loads(body)
    if is_reviewable_event(request.headers.get("X-GitHub-Event", ""), payload):
        background_tasks.add_task(process_pull_request, payload)
    return {"ok": True}
