"""Ledger API and web UI.

    uvicorn app:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

import db
from agent import service
from config import ROOT, ConfigError, settings, validate_provider
from pipeline.run import last_run, run_pipeline
from runner import ground_truth as gt
from runner.rook_local import run_one

log = logging.getLogger("ledger")
PROVIDER_STATUS = {"ok": False, "detail": "not checked"}


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    db.init_db()
    db.set_planted_bugs(settings().planted_bugs)  # PLANTED_BUGS is the boot value; /admin/bugs flips it at runtime
    try:
        PROVIDER_STATUS.update(ok=True, detail=validate_provider())
        log.info("provider: %s", PROVIDER_STATUS["detail"])
    except ConfigError as e:
        PROVIDER_STATUS.update(ok=False, detail=str(e))
        log.error("PROVIDER NOT READY: %s  (/chat will return 503 until this is fixed)", e)
    yield


app = FastAPI(title="Ledger", version="1.0", lifespan=lifespan)


class ChatIn(BaseModel):
    session_id: str | None = Field(default=None, max_length=100)
    user_id: str = Field(max_length=100)
    message: str


class BugsIn(BaseModel):
    state: str = Field(pattern="^(on|off)$")


@app.post("/chat")
async def chat(body: ChatIn):
    if not PROVIDER_STATUS["ok"]:
        return JSONResponse(status_code=503, content={"error": f"provider not ready: {PROVIDER_STATUS['detail']}",
                                                      "provider": settings().llm_provider})
    try:
        return await service.chat(body.session_id, body.user_id, body.message)
    except service.ChatError as e:
        return JSONResponse(status_code=e.status, content={"error": e.message, **e.extra})


@app.get("/sessions/{session_id}")
def get_session(session_id: str):
    s = service.get_session(session_id)
    if not s:
        raise HTTPException(404, "session not found")
    return s


@app.get("/health")
def health():
    conn = db.connect()
    try:
        return {"status": "ok" if PROVIDER_STATUS["ok"] else "degraded",
                "provider": settings().llm_provider, "provider_ok": PROVIDER_STATUS["ok"],
                "provider_detail": PROVIDER_STATUS["detail"], "planted_bugs": db.planted_bugs_enabled(conn),
                "data_range": {"start": db.get_meta(conn, "data_start_month"), "end": db.get_meta(conn, "data_end_month")},
                "published_at": db.get_meta(conn, "published_at"), "last_pipeline_run": last_run(conn),
                "public_url": settings().public_url or None}
    finally:
        conn.close()


@app.get("/users")
def users():
    conn = db.connect()
    try:
        return [{**dict(u), "hospitals": db.user_scope(conn, u["user_id"])}
                for u in conn.execute("SELECT * FROM users ORDER BY user_id")]
    finally:
        conn.close()


@app.post("/admin/pipeline/run")
async def admin_pipeline_run():
    import asyncio

    result = await asyncio.to_thread(run_pipeline)
    return JSONResponse(status_code=200 if result["status"] == "published" else 409, content=result)


@app.post("/admin/bugs")
def admin_bugs(body: BugsIn):
    db.set_planted_bugs(body.state == "on")
    return {"planted_bugs": body.state == "on",
            "note": "Bugs 2 and 3 (tools) apply immediately. Bug 1 (aggregate) applies on the next pipeline run."}


@app.get("/verify/ground_truth")
def verify_ground_truth(user_id: str, question_id: str):
    try:
        return gt.ground_truth(user_id, question_id)
    except gt.GroundTruthError as e:
        raise HTTPException(404, str(e)) from None


@app.get("/verify/integrity")
def verify_integrity(invoice_id: str | None = None):
    """Read-only: has anything changed the published tables since the last publish? Optionally look up one invoice."""
    import json

    from pipeline.run import fingerprint

    conn = db.connect(readonly=True)
    try:
        published = json.loads(db.get_meta(conn, "published_fingerprint") or "null")
        current = fingerprint(conn)
        out = {"published_run_id": db.get_meta(conn, "published_run_id"), "published_at": db.get_meta(conn, "published_at"),
               "published": published, "current": current,
               "unchanged_since_publish": published == current if published else None}
        if invoice_id:
            # existence only: this route has no user scope, so it never returns invoice contents
            row = conn.execute("SELECT 1 FROM raw_invoices WHERE invoice_id=?", (invoice_id,)).fetchone()
            out["invoice"] = {"invoice_id": invoice_id, "exists": row is not None}
        return out
    finally:
        conn.close()


@app.get("/scenarios")
def scenarios():
    return [{k: s.get(k) for k in ("id", "user_id", "kind", "check", "question", "expected_tool")}
            for s in gt.load_scenarios()]


@app.post("/runner/run/{question_id}")
async def runner_run(question_id: str, request: Request):
    """Local runner: hits this server's own /chat and /verify over HTTP, like Rook would."""
    try:
        scenario = gt.get_scenario(question_id)
    except gt.GroundTruthError as e:
        raise HTTPException(404, str(e)) from None
    port = (request.scope.get("server") or ("127.0.0.1", settings().port))[1]
    async with httpx.AsyncClient(timeout=httpx.Timeout(300.0)) as client:
        return await run_one(client, f"http://127.0.0.1:{port}", scenario)


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html")


if __name__ == "__main__":
    import uvicorn

    s = settings()
    uvicorn.run("app:app", host=s.host, port=s.port)
