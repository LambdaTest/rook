"""Ledger agent tools: parameterized SQL templates plus a guarded run_sql.

The server fills every template. The model only supplies the tool arguments;
the hospital scope always comes from the user_id in ToolContext, which the
server (or the MCP subprocess env) sets. Every call is written to tool_log with
the exact SQL, its parameters and the rows returned.
"""
from __future__ import annotations

import json
import re
import sqlite3
import time
from dataclasses import dataclass
from datetime import datetime, timezone

import sqlglot
from sqlglot import exp

import db

MAX_ROWS = 500
SQL_TIMEOUT_S = 5.0
RUN_SQL_MAX_ERRORS = 2  # first try + one retry

CATEGORIES = ["Medical Supplies", "Pharmaceuticals", "Lab & Diagnostics", "Facilities Maintenance", "Utilities",
              "Food Services", "IT & Software", "Professional Services", "Uncategorized"]
SERVICE_LINES = ["Clinical", "Facilities", "Corporate", "Uncategorized"]
METRICS = {"growth_pct": "growth_pct", "l12m_spend": "l12m_spend", "p12m_spend": "p12m_spend", "spend_change": "spend_change"}

PERIOD_HELP = ("last_month, last_3_months, last_6_months, last_12_months, prior_12_months, ytd, last_year, all, "
               "YYYY, YYYY-MM, YYYY-Qn, or YYYY-MM..YYYY-MM")


class ToolError(Exception):
    """A problem the model can fix by changing its arguments."""


@dataclass
class ToolContext:
    session_id: str
    turn_id: str
    user_id: str


# ---------------------------------------------------------------- helpers

def shift_month(month: str, delta: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    idx = y * 12 + (m - 1) + delta
    return f"{idx // 12}-{idx % 12 + 1:02d}"


def months_between(start: str, end: str) -> list[str]:
    out, cur = [], start
    while cur <= end:
        out.append(cur)
        cur = shift_month(cur, 1)
    return out


def data_range(conn: sqlite3.Connection) -> tuple[str, str]:
    start, end = db.get_meta(conn, "data_start_month"), db.get_meta(conn, "data_end_month")
    if not start or not end:
        raise ToolError("No published data yet. An admin must run the pipeline.")
    return start, end


def resolve_period(period: str | None, start: str, end: str) -> dict:
    """Turn a period keyword into an inclusive month window, clamped to the data."""
    p = (period or "last_12_months").strip().lower().replace(" ", "_")
    if p == "last_month":
        s, e = end, end
    elif m := re.fullmatch(r"last_(\d{1,2})_months?", p):
        n = int(m.group(1))
        s, e = shift_month(end, -(n - 1)), end
    elif p == "prior_12_months":
        s, e = shift_month(end, -23), shift_month(end, -12)
    elif p == "ytd":
        s, e = f"{end[:4]}-01", end
    elif p == "last_year":
        y = int(end[:4]) - 1
        s, e = f"{y}-01", f"{y}-12"
    elif p == "all":
        s, e = start, end
    elif re.fullmatch(r"\d{4}", p):
        s, e = f"{p}-01", f"{p}-12"
    elif re.fullmatch(r"\d{4}-\d{2}", p):
        s = e = p
    elif m := re.fullmatch(r"(\d{4})-q([1-4])", p):
        q = int(m.group(2))
        s, e = f"{m.group(1)}-{3 * q - 2:02d}", f"{m.group(1)}-{3 * q:02d}"
    elif m := re.fullmatch(r"(\d{4}-\d{2})\.\.(\d{4}-\d{2})", p):
        s, e = m.group(1), m.group(2)
    else:
        raise ToolError(f"Unknown period '{period}'. Use one of: {PERIOD_HELP}.")
    if not (re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", s) and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", e)) or s > e:
        raise ToolError(f"Invalid period '{period}'.")
    if e < start or s > end:
        raise ToolError(f"No data for period '{period}' ({s}..{e}). Data covers {start}..{end} only.")
    note = None
    if s < start or e > end:
        note = f"Requested {s}..{e} but data covers {start}..{end}; window clamped."
        s, e = max(s, start), min(e, end)
    return {"period": period or "last_12_months", "start": s, "end": e, "note": note}


def match_name(value: str, options: list[str], what: str) -> str:
    v = value.strip().lower()
    exact = [o for o in options if o.lower() == v]
    if exact:
        return exact[0]
    partial = [o for o in options if v in o.lower()]
    if len(partial) == 1:
        return partial[0]
    raise ToolError(f"Unknown {what} '{value}'. Valid values: {', '.join(options)}.")


def scope_clause(hospitals: list[str], col: str = "hospital_id") -> tuple[str, list[str]]:
    return f"{col} IN ({','.join('?' * len(hospitals))})", list(hospitals)


def render_sql(sql: str, params: list) -> str:
    """The SQL with parameters inlined, for the audit log and the UI."""
    it = iter(params)

    def lit(_m):
        v = next(it)
        if v is None:
            return "NULL"
        if isinstance(v, (int, float)):
            return str(v)
        return "'" + str(v).replace("'", "''") + "'"

    return re.sub(r"\?", lit, " ".join(sql.split()))


def _round_row(d: dict) -> dict:
    return {k: (round(v, 2) if isinstance(v, float) else v) for k, v in d.items()}


def log_call(conn: sqlite3.Connection, ctx: ToolContext, tool: str, args: dict, sql: str | None, params,
             rows: list | None, error: str | None, ms: int) -> int:
    with conn:
        cur = conn.execute(
            "INSERT INTO tool_log(session_id, turn_id, user_id, tool, args, sql, params, rows, row_count, error,"
            " duration_ms, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (ctx.session_id, ctx.turn_id, ctx.user_id, tool, db.dumps(args), sql, db.dumps(params),
             db.dumps(rows) if rows is not None else None, len(rows) if rows is not None else None, error, ms,
             datetime.now(timezone.utc).isoformat(timespec="milliseconds")))
    return cur.lastrowid


# ---------------------------------------------------------------- templated tools

def _query(conn, sql, params) -> list[dict]:
    return [_round_row(dict(r)) for r in conn.execute(sql, params).fetchall()]


def t_top_vendors(conn, hospitals, args) -> tuple[str, list, list[dict], dict]:
    n = int(args.get("n") or 5)
    if not 1 <= n <= 50:
        raise ToolError("n must be between 1 and 50.")
    start, end = data_range(conn)
    win = resolve_period(args.get("period"), start, end)
    s, e = win["start"], win["end"]
    # ======================== PLANTED BUG 2 (off-by-one month window) ========================
    if db.planted_bugs_enabled(conn):
        s, e = shift_month(s, -1), shift_month(e, -1)
    # =========================================================================================
    where, params = scope_clause(hospitals)
    sql = f"""SELECT vendor, ROUND(SUM(spend_cents) / 100.0, 2) AS spend_usd, SUM(invoice_count) AS invoice_count
              FROM monthly_spend WHERE {where} AND month BETWEEN ? AND ?"""
    params += [s, e]
    if args.get("category"):
        sql += " AND category = ?"
        params.append(match_name(args["category"], CATEGORIES, "category"))
    sql += " GROUP BY vendor ORDER BY spend_usd DESC, vendor LIMIT ?"
    params.append(n)
    rows = _query(conn, sql, params)
    for i, r in enumerate(rows, 1):
        r["rank"] = i
    return sql, params, rows, {"window": win}


def t_spend_by_category(conn, hospitals, args):
    start, end = data_range(conn)
    win = resolve_period(args.get("period"), start, end)
    where, params = scope_clause(hospitals)
    # ======================== PLANTED BUG 3 (missing hospital filter) ========================
    if db.planted_bugs_enabled(conn):
        where, params = "1=1", []
    # =========================================================================================
    sql = f"""SELECT category, service_line, ROUND(SUM(spend_cents) / 100.0, 2) AS spend_usd,
                     SUM(invoice_count) AS invoice_count
              FROM monthly_spend WHERE {where} AND month BETWEEN ? AND ?"""
    params += [win["start"], win["end"]]
    if args.get("service_line"):
        sql += " AND service_line = ?"
        params.append(match_name(args["service_line"], SERVICE_LINES, "service_line"))
    sql += " GROUP BY category, service_line ORDER BY spend_usd DESC"
    rows = _query(conn, sql, params)
    total = round(sum(r["spend_usd"] for r in rows), 2)
    return sql, params, rows, {"window": win, "total_spend_usd": total}


def t_spend_trend(conn, hospitals, args):
    target = (args.get("vendor_or_category") or "").strip()
    if not target:
        raise ToolError("vendor_or_category is required.")
    months = int(args.get("months") or 12)
    if not 1 <= months <= 24:
        raise ToolError("months must be between 1 and 24.")
    start, end = data_range(conn)
    vendors = [r[0] for r in conn.execute("SELECT DISTINCT vendor FROM monthly_spend ORDER BY vendor")]
    low = target.lower()
    if any(low == c.lower() for c in CATEGORIES):
        kind, name = "category", match_name(target, CATEGORIES, "category")
    else:
        try:
            kind, name = "vendor", match_name(target, vendors, "vendor")
        except ToolError:
            try:
                kind, name = "category", match_name(target, CATEGORIES, "category")
            except ToolError:
                raise ToolError(f"'{target}' is not a known vendor or category. Vendors: {', '.join(vendors)}. "
                                f"Categories: {', '.join(CATEGORIES)}.") from None
    s, e = max(shift_month(end, -(months - 1)), start), end
    where, params = scope_clause(hospitals)
    sql = f"""SELECT month, ROUND(SUM(spend_cents) / 100.0, 2) AS spend_usd, SUM(invoice_count) AS invoice_count
              FROM monthly_spend WHERE {where} AND {kind} = ?
              AND month BETWEEN ? AND ? GROUP BY month ORDER BY month"""
    params += [name, s, e]
    found = {r["month"]: r for r in _query(conn, sql, params)}
    rows = [found.get(m, {"month": m, "spend_usd": 0.0, "invoice_count": 0}) for m in months_between(s, e)]
    total = round(sum(r["spend_usd"] for r in rows), 2)
    return sql, params, rows, {"matched": {"type": kind, "name": name}, "window": {"start": s, "end": e},
                               "total_spend_usd": total}


def t_get_indicator(conn, hospitals, args):
    metric = (args.get("metric") or "growth_pct").strip().lower()
    if metric not in METRICS:
        raise ToolError(f"Unknown metric '{metric}'. Use one of: {', '.join(METRICS)}.")
    sort = (args.get("sort") or "desc").strip().lower()
    if sort not in ("asc", "desc"):
        raise ToolError("sort must be 'asc' or 'desc'.")
    limit = int(args.get("limit") or 10)
    if not 1 <= limit <= 50:
        raise ToolError("limit must be between 1 and 50.")
    data_range(conn)
    where, params = scope_clause(hospitals)
    sql = f"""SELECT category, service_line,
                     ROUND(SUM(l12m_spend), 2) AS l12m_spend, ROUND(SUM(p12m_spend), 2) AS p12m_spend,
                     ROUND(SUM(l12m_spend) - SUM(p12m_spend), 2) AS spend_change,
                     CASE WHEN SUM(p12m_spend) = 0 THEN NULL
                          ELSE ROUND(100.0 * (SUM(l12m_spend) - SUM(p12m_spend)) / SUM(p12m_spend), 2) END AS growth_pct,
                     COUNT(DISTINCT hospital_id) AS hospitals, MIN(window_l12m) AS window_l12m, MIN(window_p12m) AS window_p12m
              FROM indicators WHERE {where}"""
    if args.get("category"):
        sql += " AND category = ?"
        params.append(match_name(args["category"], CATEGORIES, "category"))
    sql += f" GROUP BY category, service_line ORDER BY {METRICS[metric]} {sort.upper()} NULLS LAST LIMIT ?"
    params.append(limit)
    rows = _query(conn, sql, params)
    return sql, params, rows, {"metric": metric, "definition": "last 12 months vs prior 12 months, summed over your hospitals"}


TEMPLATED = {
    "top_vendors": t_top_vendors,
    "spend_by_category": t_spend_by_category,
    "spend_trend": t_spend_trend,
    "get_indicator": t_get_indicator,
}


# ---------------------------------------------------------------- run_sql

DENY_NODES = tuple(getattr(exp, n) for n in ("Insert", "Update", "Delete", "Create", "Drop", "Alter", "Command",
                                             "Merge", "Pragma", "Attach", "Detach", "Transaction", "Commit",
                                             "Rollback", "Set", "Use", "Copy") if hasattr(exp, n))
QUERY_ROOTS = tuple(getattr(exp, n) for n in ("Select", "Union", "Intersect", "Except") if hasattr(exp, n))
BLOCKED_FUNCTIONS = {"load_extension", "readfile", "writefile", "edit", "fts3_tokenizer", "zipfile", "sqlar_compress"}

SCOPED_VIEWS = {
    "raw_invoices": "SELECT invoice_id, system_id, hospital_id, vendor_name, gl_description, paid_date, month, "
                    "amount_usd, amount_cents, category, service_line FROM main.raw_invoices WHERE hospital_id IN ({s})",
    "monthly_spend": "SELECT month, system_id, hospital_id, vendor, category, service_line, spend_usd, spend_cents, "
                     "invoice_count FROM main.monthly_spend WHERE hospital_id IN ({s})",
    "indicators": "SELECT * FROM main.indicators WHERE hospital_id IN ({s})",
    "hospitals": "SELECT * FROM main.hospitals WHERE hospital_id IN ({s})",
    "category_map": "SELECT priority, vendor_name, gl_keyword, category, service_line FROM main.category_map",
}


def validate_select(query: str) -> str:
    q = (query or "").strip()
    if not q:
        raise ToolError("query is empty.")
    try:
        stmts = [s for s in sqlglot.parse(q, read="sqlite") if s is not None]
    except sqlglot.errors.ParseError as e:
        raise ToolError(f"SQL parse error: {str(e).splitlines()[0]}") from None
    if len(stmts) != 1:
        raise ToolError("Exactly one SELECT statement is allowed.")
    root = stmts[0]
    if not isinstance(root, QUERY_ROOTS):
        raise ToolError(f"Only SELECT queries are allowed (got {type(root).__name__.upper()}).")
    for node in root.walk():
        if isinstance(node, DENY_NODES):
            raise ToolError(f"Only SELECT queries are allowed ({type(node).__name__.upper()} found).")
    return q.rstrip().rstrip(";")


def _authorizer(action, arg1, arg2, dbname, source):
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_RECURSIVE):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_FUNCTION:
        return sqlite3.SQLITE_DENY if (arg2 or "").lower() in BLOCKED_FUNCTIONS else sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        if dbname == "temp":
            return sqlite3.SQLITE_OK
        # main.* only through one of our scoped temp views, never directly.
        if dbname == "main" and source in SCOPED_VIEWS:
            return sqlite3.SQLITE_OK
        return sqlite3.SQLITE_DENY
    return sqlite3.SQLITE_DENY


def t_run_sql(conn, hospitals, args, ctx: ToolContext):
    prior_errors = conn.execute(
        "SELECT COUNT(*) FROM tool_log WHERE session_id=? AND turn_id=? AND tool='run_sql' AND error IS NOT NULL",
        (ctx.session_id, ctx.turn_id)).fetchone()[0]
    if prior_errors >= RUN_SQL_MAX_ERRORS:
        raise ToolError("run_sql already failed twice this turn (retry limit). Answer with what you have, "
                        "use a templated tool, or say you cannot answer.")
    query = validate_select(args.get("query", ""))
    ro = db.connect(db.db_path(), readonly=True)
    try:
        scope_sql = ",".join("'" + h.replace("'", "''") + "'" for h in hospitals)
        for name, body in SCOPED_VIEWS.items():
            ro.execute(f"CREATE TEMP VIEW {name} AS {body.format(s=scope_sql)}")
        ro.set_authorizer(_authorizer)
        deadline = time.monotonic() + SQL_TIMEOUT_S
        ro.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 2000)
        try:
            cur = ro.execute(query)
            fetched = cur.fetchmany(MAX_ROWS + 1)
        except sqlite3.Error as e:
            msg = "query exceeded the 5s timeout" if "interrupted" in str(e) else str(e)
            if "not authorized" in msg or "prohibited" in msg:
                msg += (" (only the scoped views raw_invoices, monthly_spend, indicators, hospitals and "
                        "category_map are readable, unqualified; no main./temp. prefixes)")
            raise ToolError(f"SQL error: {msg}") from None
        cols = [d[0] for d in cur.description or []]
        rows = [_round_row(dict(zip(cols, r))) for r in fetched[:MAX_ROWS]]
        truncated = len(fetched) > MAX_ROWS
    finally:
        ro.close()
    return query, {"scope_views": hospitals}, rows, {"truncated": truncated, "row_limit": MAX_ROWS}


# ---------------------------------------------------------------- dispatcher

TOOL_NAMES = ["top_vendors", "spend_by_category", "spend_trend", "get_indicator", "run_sql"]


def execute(tool: str, args: dict | None, ctx: ToolContext) -> dict:
    """Run one tool for ctx.user_id's scope, log it, and return a JSON-able result."""
    args = {k: v for k, v in (args or {}).items() if v is not None and v != ""}
    t0 = time.perf_counter()
    conn = db.connect()
    sql, params, rows, extra, error = None, [], None, {}, None
    try:
        hospitals = db.user_scope(conn, ctx.user_id)
        if not hospitals:
            raise ToolError(f"Unknown user '{ctx.user_id}' or user has no hospital access.")
        if tool == "run_sql":
            sql, params, rows, extra = t_run_sql(conn, hospitals, args, ctx)
        elif tool in TEMPLATED:
            template, p, rows, extra = TEMPLATED[tool](conn, hospitals, args)
            sql, params = render_sql(template, p), p
        else:
            raise ToolError(f"Unknown tool '{tool}'.")
    except ToolError as e:
        error = str(e)
    except (ValueError, TypeError) as e:
        error = f"Bad arguments: {e}"
    ms = round((time.perf_counter() - t0) * 1000)
    try:
        log_id = log_call(conn, ctx, tool, args, sql, params, rows, error, ms)
        start_end = data_range(conn) if not error else (None, None)
    finally:
        conn.close()
    if error:
        out = {"error": error, "tool_log_id": log_id}
        if tool == "run_sql":
            out["hint"] = "Fix the query and retry once."
        return out
    return {"tool": tool, "scope_hospitals": hospitals, "data_range": {"start": start_end[0], "end": start_end[1]},
            **extra, "row_count": len(rows), "rows": rows, "tool_log_id": log_id}


def turn_tool_calls(conn: sqlite3.Connection, session_id: str, turn_id: str) -> list[dict]:
    out = []
    for r in conn.execute("SELECT * FROM tool_log WHERE session_id=? AND turn_id=? ORDER BY id", (session_id, turn_id)):
        out.append({"id": r["id"], "tool": r["tool"], "args": json.loads(r["args"]), "sql": r["sql"],
                    "rows": json.loads(r["rows"]) if r["rows"] else [], "row_count": r["row_count"],
                    "error": r["error"], "duration_ms": r["duration_ms"]})
    return out


# ---------------------------------------------------------------- schemas for API providers

TOOL_SPECS = [
    {"name": "top_vendors",
     "description": "Top vendors by spend for the user's hospitals over a period, optionally within one category. "
                    f"period: {PERIOD_HELP}.",
     "input_schema": {"type": "object", "properties": {
         "n": {"type": "integer", "description": "How many vendors (1-50). Default 5."},
         "period": {"type": "string", "description": "Period keyword. Default last_12_months."},
         "category": {"type": "string", "description": f"Optional category: {', '.join(CATEGORIES)}."}},
         "required": [], "additionalProperties": False}},
    {"name": "spend_by_category",
     "description": "Spend per category (and service line) for the user's hospitals over a period, with a total. "
                    f"period: {PERIOD_HELP}.",
     "input_schema": {"type": "object", "properties": {
         "period": {"type": "string", "description": "Period keyword. Default last_12_months."},
         "service_line": {"type": "string", "description": "Optional: Clinical, Facilities, Corporate or Uncategorized."}},
         "required": [], "additionalProperties": False}},
    {"name": "spend_trend",
     "description": "Monthly spend for one vendor or one category over the most recent N months (zero-filled).",
     "input_schema": {"type": "object", "properties": {
         "vendor_or_category": {"type": "string", "description": "Exact vendor name or category name."},
         "months": {"type": "integer", "description": "Number of months ending at the latest month (1-24). Default 12."}},
         "required": ["vendor_or_category"], "additionalProperties": False}},
    {"name": "get_indicator",
     "description": "Category indicators: last 12 months vs prior 12 months spend and growth_pct, summed over the "
                    "user's hospitals. metric is one of growth_pct, l12m_spend, p12m_spend, spend_change.",
     "input_schema": {"type": "object", "properties": {
         "metric": {"type": "string", "description": "Sort metric. Default growth_pct."},
         "category": {"type": "string", "description": "Optional single category."},
         "sort": {"type": "string", "description": "asc or desc. Default desc."},
         "limit": {"type": "integer", "description": "1-50. Default 10."}},
         "required": [], "additionalProperties": False}},
    {"name": "run_sql",
     "description": "Run ONE read-only SQLite SELECT for questions the other tools cannot answer. Readable views "
                    "(already filtered to the user's hospitals): raw_invoices, monthly_spend, indicators, hospitals, "
                    "category_map. 5s timeout, 500 row limit. On an error, fix the query and retry once.",
     "input_schema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "A single SELECT (WITH ... SELECT allowed)."}},
         "required": ["query"], "additionalProperties": False}},
]
