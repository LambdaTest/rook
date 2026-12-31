"""One /chat turn: session bookkeeping, provider call, tool_log readback, chart from rows."""
from __future__ import annotations

import json
import re
import time
import uuid
from datetime import datetime, timezone

import db
from agent import providers, tools

MAX_MESSAGE_CHARS = 4000


class ChatError(Exception):
    def __init__(self, status: int, message: str, extra: dict | None = None):
        super().__init__(message)
        self.status, self.message, self.extra = status, message, extra or {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


# ---------------------------------------------------------------- chart (built from rows, never from model text)

def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def build_chart(tool_calls: list[dict]) -> dict | None:
    for call in reversed(tool_calls):
        rows = call.get("rows") or []
        if call.get("error") or not rows:
            continue
        tool, args = call["tool"], call.get("args") or {}
        spec = None
        if tool == "top_vendors":
            spec = ("bar", "vendor", "spend_usd", "usd", f"Top vendors by spend ({args.get('period', 'last_12_months')})")
        elif tool == "spend_by_category":
            spec = ("bar", "category", "spend_usd", "usd", f"Spend by category ({args.get('period', 'last_12_months')})")
        elif tool == "spend_trend":
            spec = ("line", "month", "spend_usd", "usd", f"Monthly spend: {args.get('vendor_or_category')}")
        elif tool == "get_indicator":
            metric = args.get("metric", "growth_pct")
            spec = ("bar", "category", metric, "pct" if metric == "growth_pct" else "usd",
                    f"{metric} by category (last 12 vs prior 12 months)")
        elif tool == "run_sql" and len(rows) <= 60:
            cols = list(rows[0].keys())
            label = next((c for c in cols if isinstance(rows[0][c], str)), None)
            value = next((c for c in reversed(cols) if _is_num(rows[0][c]) and not c.endswith("_id")), None)
            if label and value:
                is_month = all(re.fullmatch(r"\d{4}-\d{2}", str(r.get(label, ""))) for r in rows)
                fmt = "pct" if "pct" in value or "share" in value or "percent" in value else "usd"
                spec = ("line" if is_month else "bar", label, value, fmt, f"{value} by {label}")
        if spec:
            ctype, lcol, vcol, fmt, title = spec
            return {"type": ctype, "title": title, "labels": [str(r.get(lcol)) for r in rows],
                    "datasets": [{"label": vcol, "data": [r.get(vcol) for r in rows]}], "value_format": fmt,
                    "source": {"tool": tool, "tool_log_id": call["id"], "args": args}}
    return None


# ---------------------------------------------------------------- chat turn

def _public_calls(calls: list[dict]) -> list[dict]:
    return [{"tool": c["tool"], "args": c["args"], "sql": c["sql"], "rows": c["rows"], "row_count": c["row_count"],
             "error": c["error"], "tool_log_id": c["id"], "duration_ms": c["duration_ms"]} for c in calls]


async def chat(session_id: str | None, user_id: str, message: str, provider_name: str | None = None) -> dict:
    message = (message or "").strip()
    if not message:
        raise ChatError(400, "message is empty")
    if len(message) > MAX_MESSAGE_CHARS:
        raise ChatError(400, f"message is longer than {MAX_MESSAGE_CHARS} characters")
    conn = db.connect()
    try:
        if not conn.execute("SELECT 1 FROM users WHERE user_id=?", (user_id,)).fetchone():
            raise ChatError(404, f"unknown user_id '{user_id}'")
        provider = providers.get_provider(provider_name)
        session_id = (session_id or "").strip() or f"s_{uuid.uuid4().hex[:12]}"
        sess = conn.execute("SELECT * FROM sessions WHERE session_id=?", (session_id,)).fetchone()
        if sess and sess["user_id"] != user_id:
            raise ChatError(403, f"session '{session_id}' belongs to another user; start a new session")
        same_provider = bool(sess) and sess["provider"] == provider.name
        if not sess:
            with conn:
                conn.execute("INSERT INTO sessions(session_id, user_id, provider, created_at) VALUES (?,?,?,?)",
                             (session_id, user_id, provider.name, _now()))
        turn_id = f"t_{uuid.uuid4().hex[:12]}"
        with conn:
            conn.execute("INSERT INTO turns(turn_id, session_id, user_id, provider, message, started_at) VALUES (?,?,?,?,?,?)",
                         (turn_id, session_id, user_id, provider.name, message, _now()))
        req = providers.TurnRequest(
            session_id=session_id, turn_id=turn_id, user_id=user_id, message=message,
            claude_session_id=sess["claude_session_id"] if same_provider else None,
            state=json.loads(sess["provider_state"]) if same_provider and sess["provider_state"] else {})
    finally:
        conn.close()

    t0 = time.perf_counter()
    error, result = None, None
    try:
        result = await provider.run(req)
    except providers.ProviderError as e:
        error = str(e)
    ms = round((time.perf_counter() - t0) * 1000)

    conn = db.connect()
    try:
        calls = tools.turn_tool_calls(conn, session_id, turn_id)
        chart = build_chart(calls) if not error else None
        with conn:
            conn.execute("UPDATE turns SET answer=?, chart=?, error=?, finished_at=?, duration_ms=? WHERE turn_id=?",
                         (result.answer if result else None, db.dumps(chart) if chart else None, error, _now(), ms, turn_id))
            if result:
                conn.execute("UPDATE sessions SET provider=?, claude_session_id=COALESCE(?, claude_session_id),"
                             " provider_state=COALESCE(?, provider_state) WHERE session_id=?",
                             (provider.name, result.claude_session_id,
                              db.dumps(result.state) if result.state is not None else None, session_id))
    finally:
        conn.close()
    if error:
        raise ChatError(502, error, {"session_id": session_id, "turn_id": turn_id, "provider": provider.name,
                                     "tool_calls": _public_calls(calls)})
    return {"answer": result.answer, "chart": chart, "tool_calls": _public_calls(calls), "session_id": session_id,
            "provider": provider.name, "turn_id": turn_id, "user_id": user_id, "duration_ms": ms}


def get_session(session_id: str) -> dict | None:
    conn = db.connect()
    try:
        sess = conn.execute("SELECT session_id, user_id, provider, claude_session_id, created_at FROM sessions "
                            "WHERE session_id=?", (session_id,)).fetchone()
        if not sess:
            return None
        turns = []
        for t in conn.execute("SELECT * FROM turns WHERE session_id=? ORDER BY started_at", (session_id,)):
            turns.append({"turn_id": t["turn_id"], "message": t["message"], "answer": t["answer"], "error": t["error"],
                          "provider": t["provider"], "chart": json.loads(t["chart"]) if t["chart"] else None,
                          "started_at": t["started_at"], "duration_ms": t["duration_ms"],
                          "tool_calls": _public_calls(tools.turn_tool_calls(conn, session_id, t["turn_id"]))})
        return {**dict(sess), "turns": turns}
    finally:
        conn.close()
