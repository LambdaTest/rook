"""SQLite helpers and schema. Uses stdlib sqlite3 only."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from config import settings

SCHEMA = """
CREATE TABLE IF NOT EXISTS hospitals (
    hospital_id TEXT PRIMARY KEY, system_id TEXT NOT NULL, name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY, display_name TEXT NOT NULL, role TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS user_hospitals (
    user_id TEXT NOT NULL, hospital_id TEXT NOT NULL, PRIMARY KEY (user_id, hospital_id)
);
CREATE TABLE IF NOT EXISTS category_map (
    rule_id INTEGER PRIMARY KEY, priority INTEGER NOT NULL,
    vendor_name TEXT, gl_keyword TEXT, category TEXT NOT NULL, service_line TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS raw_invoices (
    invoice_id TEXT PRIMARY KEY, system_id TEXT NOT NULL, hospital_id TEXT NOT NULL,
    vendor_name TEXT NOT NULL, gl_description TEXT NOT NULL, paid_date TEXT NOT NULL,
    month TEXT NOT NULL, amount_usd REAL NOT NULL, amount_cents INTEGER NOT NULL,
    category TEXT, service_line TEXT, source_file TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS rejected_rows (
    id INTEGER PRIMARY KEY AUTOINCREMENT, source_file TEXT NOT NULL, line_no INTEGER NOT NULL,
    invoice_id TEXT, reason TEXT NOT NULL, raw TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS monthly_spend (
    month TEXT NOT NULL, system_id TEXT NOT NULL, hospital_id TEXT NOT NULL, vendor TEXT NOT NULL,
    category TEXT NOT NULL, service_line TEXT NOT NULL, spend_usd REAL NOT NULL,
    spend_cents INTEGER NOT NULL, invoice_count INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS indicators (
    hospital_id TEXT NOT NULL, system_id TEXT NOT NULL, category TEXT NOT NULL, service_line TEXT NOT NULL,
    l12m_spend REAL NOT NULL, p12m_spend REAL NOT NULL, growth_pct REAL,
    window_l12m TEXT NOT NULL, window_p12m TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS pipeline_runs (
    run_id INTEGER PRIMARY KEY AUTOINCREMENT, started_at TEXT NOT NULL, finished_at TEXT,
    status TEXT NOT NULL, planted_bugs INTEGER NOT NULL, detail TEXT
);
CREATE TABLE IF NOT EXISTS pipeline_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, run_id INTEGER NOT NULL, step TEXT NOT NULL,
    status TEXT NOT NULL, detail TEXT NOT NULL, logged_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    session_id TEXT PRIMARY KEY, user_id TEXT NOT NULL, provider TEXT NOT NULL,
    claude_session_id TEXT, provider_state TEXT, created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS turns (
    turn_id TEXT PRIMARY KEY, session_id TEXT NOT NULL, user_id TEXT NOT NULL, provider TEXT NOT NULL,
    message TEXT NOT NULL, answer TEXT, chart TEXT, error TEXT,
    started_at TEXT NOT NULL, finished_at TEXT, duration_ms INTEGER
);
CREATE TABLE IF NOT EXISTS tool_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, turn_id TEXT NOT NULL,
    user_id TEXT NOT NULL, tool TEXT NOT NULL, args TEXT NOT NULL, sql TEXT, params TEXT,
    rows TEXT, row_count INTEGER, error TEXT, duration_ms INTEGER, created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS ix_tool_log_turn ON tool_log(session_id, turn_id);
CREATE INDEX IF NOT EXISTS ix_ms_scope ON monthly_spend(hospital_id, month);
"""


def db_path() -> Path:
    return settings().db_path


def connect(path: Path | str | None = None, readonly: bool = False) -> sqlite3.Connection:
    p = Path(path or db_path())
    if readonly:
        conn = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True, timeout=10, check_same_thread=False)
    else:
        p.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(p, timeout=10, check_same_thread=False)
        conn.execute("PRAGMA journal_mode=WAL")
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=10000")
    return conn


def init_db(conn: sqlite3.Connection | None = None) -> None:
    own = conn is None
    conn = conn or connect()
    conn.executescript(SCHEMA)
    conn.commit()
    if own:
        conn.close()


def get_meta(conn: sqlite3.Connection, key: str, default: str | None = None) -> str | None:
    row = conn.execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute("INSERT INTO meta(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))


def user_scope(conn: sqlite3.Connection, user_id: str) -> list[str]:
    """Hospitals a user may see. This is the only source of scope."""
    rows = conn.execute(
        "SELECT hospital_id FROM user_hospitals WHERE user_id=? ORDER BY hospital_id", (user_id,)
    ).fetchall()
    return [r["hospital_id"] for r in rows]


def planted_bugs_enabled(conn: sqlite3.Connection | None = None) -> bool:
    """Runtime switch. The DB value wins over PLANTED_BUGS so the MCP subprocess sees UI toggles."""
    own = conn is None
    try:
        conn = conn or connect()
        row = conn.execute("SELECT value FROM app_settings WHERE key='planted_bugs'").fetchone()
        if row:
            return row["value"] == "on"
    except sqlite3.Error:
        pass
    finally:
        if own and conn is not None:
            conn.close()
    return settings().planted_bugs


def set_planted_bugs(on: bool, conn: sqlite3.Connection | None = None) -> None:
    own = conn is None
    conn = conn or connect()
    init_db(conn)
    conn.execute(
        "INSERT INTO app_settings(key,value) VALUES('planted_bugs',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        ("on" if on else "off",),
    )
    conn.commit()
    if own:
        conn.close()


def rows_to_dicts(rows) -> list[dict]:
    return [dict(r) for r in rows]


def dumps(obj) -> str:
    return json.dumps(obj, default=str)
