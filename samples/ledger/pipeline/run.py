"""Ledger pipeline: ingest -> categorize -> aggregate -> indicators -> reconcile.

    python -m pipeline.run

All five steps run inside one SQLite transaction. Reconcile is the publish gate:
if SUM(monthly_spend) != SUM(raw_invoices) for any hospital, the whole run is
rolled back and the previously published tables stay as they were.
"""
from __future__ import annotations

import csv
import json
import logging
import sqlite3
import time
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path

import db
from pipeline.generate import CSV_COLUMNS, INCOMING

log = logging.getLogger("ledger.pipeline")


class ReconcileError(RuntimeError):
    pass


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def shift_month(month: str, delta: int) -> str:
    y, m = int(month[:4]), int(month[5:7])
    idx = y * 12 + (m - 1) + delta
    return f"{idx // 12}-{idx % 12 + 1:02d}"


def l12m_windows(end_month: str) -> tuple[tuple[str, str], tuple[str, str]]:
    """(last 12 months, prior 12 months) as inclusive (start, end) month strings."""
    return (shift_month(end_month, -11), end_month), (shift_month(end_month, -23), shift_month(end_month, -12))


# ---------------------------------------------------------------- steps

def step_ingest(conn: sqlite3.Connection, incoming: Path) -> dict:
    hospitals = {r["hospital_id"]: r["system_id"] for r in conn.execute("SELECT hospital_id, system_id FROM hospitals")}
    if not hospitals:
        raise RuntimeError("No hospitals seeded. Run `python -m pipeline.generate` first.")
    files = sorted(incoming.glob("invoices_*.csv"))
    if not files:
        raise RuntimeError(f"No CSVs in {incoming}. Run `python -m pipeline.generate` first.")
    conn.execute("DELETE FROM raw_invoices")
    conn.execute("DELETE FROM rejected_rows")
    seen: dict[str, str] = {}
    good, rejected = [], []
    reasons: dict[str, int] = {}

    def reject(src, line_no, inv, reason, raw):
        key = reason.split(" (")[0]
        reasons[key] = reasons.get(key, 0) + 1
        rejected.append((src, line_no, inv, reason, json.dumps(raw)))

    for path in files:
        with path.open(newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames != CSV_COLUMNS:
                raise RuntimeError(f"{path.name}: unexpected header {reader.fieldnames}")
            for line_no, row in enumerate(reader, start=2):
                inv = (row["invoice_id"] or "").strip()
                if not inv:
                    reject(path.name, line_no, None, "missing invoice_id", row)
                    continue
                if inv in seen:
                    reject(path.name, line_no, inv, f"duplicate invoice_id (first seen {seen[inv]})", row)
                    continue
                hid = (row["hospital_id"] or "").strip()
                if hospitals.get(hid) != (row["system_id"] or "").strip():
                    reject(path.name, line_no, inv, "unknown hospital/system", row)
                    continue
                amount_raw = (row["amount_usd"] or "").strip()
                if not amount_raw:
                    reject(path.name, line_no, inv, "missing amount", row)
                    continue
                try:
                    amount = Decimal(amount_raw)
                except InvalidOperation:
                    reject(path.name, line_no, inv, "bad amount", row)
                    continue
                try:
                    paid = datetime.strptime((row["paid_date"] or "").strip(), "%Y-%m-%d").date()
                except ValueError:
                    reject(path.name, line_no, inv, "bad date", row)
                    continue
                seen[inv] = f"{path.name}:{line_no}"
                cents = int((amount * 100).to_integral_value())
                good.append((inv, row["system_id"].strip(), hid, row["vendor_name"].strip(), row["gl_description"].strip(),
                             paid.isoformat(), paid.isoformat()[:7], cents / 100, cents, path.name))
    conn.executemany(
        "INSERT INTO raw_invoices(invoice_id, system_id, hospital_id, vendor_name, gl_description, paid_date, month,"
        " amount_usd, amount_cents, source_file) VALUES (?,?,?,?,?,?,?,?,?,?)", good)
    conn.executemany("INSERT INTO rejected_rows(source_file, line_no, invoice_id, reason, raw) VALUES (?,?,?,?,?)", rejected)
    return {"files": len(files), "loaded": len(good), "rejected": len(rejected), "rejected_by_reason": reasons}


def categorize_one(rules: list[sqlite3.Row], vendor: str, gl: str) -> tuple[str, str]:
    for r in rules:
        if r["vendor_name"] and r["vendor_name"] != vendor:
            continue
        if r["gl_keyword"] and r["gl_keyword"].lower() not in gl.lower():
            continue
        return r["category"], r["service_line"]
    return "Uncategorized", "Uncategorized"


def step_categorize(conn: sqlite3.Connection) -> dict:
    rules = conn.execute("SELECT * FROM category_map ORDER BY priority").fetchall()
    pairs = conn.execute("SELECT DISTINCT vendor_name, gl_description FROM raw_invoices").fetchall()
    for p in pairs:
        cat, sl = categorize_one(rules, p["vendor_name"], p["gl_description"])
        conn.execute("UPDATE raw_invoices SET category=?, service_line=? WHERE vendor_name=? AND gl_description=?",
                     (cat, sl, p["vendor_name"], p["gl_description"]))
    counts = {r["category"]: r["n"] for r in conn.execute(
        "SELECT category, COUNT(*) n FROM raw_invoices GROUP BY category ORDER BY category")}
    return {"rules": len(rules), "vendor_gl_pairs": len(pairs), "rows_by_category": counts}


def step_aggregate(conn: sqlite3.Connection, planted_bugs: bool) -> dict:
    conn.execute("DELETE FROM monthly_spend")
    conn.execute(
        """INSERT INTO monthly_spend(month, system_id, hospital_id, vendor, category, service_line,
                                     spend_usd, spend_cents, invoice_count)
           SELECT month, system_id, hospital_id, vendor_name, category, service_line,
                  SUM(amount_cents) / 100.0, SUM(amount_cents), COUNT(*)
           FROM raw_invoices
           GROUP BY month, system_id, hospital_id, vendor_name, category, service_line""")
    detail = {"rows": conn.execute("SELECT COUNT(*) FROM monthly_spend").fetchone()[0]}
    # ======================== PLANTED BUG 1 (aggregate double-count) ========================
    # When planted bugs are on, the largest vendor's rows are inserted a second time.
    # Reconcile should catch this and abort the publish.
    if planted_bugs:
        top = conn.execute("SELECT vendor FROM monthly_spend GROUP BY vendor ORDER BY SUM(spend_cents) DESC LIMIT 1").fetchone()[0]
        conn.execute(
            """INSERT INTO monthly_spend SELECT month, system_id, hospital_id, vendor, category, service_line,
                      spend_usd, spend_cents, invoice_count FROM monthly_spend WHERE vendor = ?""", (top,))
        detail["planted_bug_1"] = f"double-counted vendor '{top}'"
    # ========================================================================================
    return detail


def step_indicators(conn: sqlite3.Connection) -> dict:
    end_month = conn.execute("SELECT MAX(month) FROM raw_invoices").fetchone()[0]
    (l_start, l_end), (p_start, p_end) = l12m_windows(end_month)
    conn.execute("DELETE FROM indicators")
    conn.execute(
        """INSERT INTO indicators(hospital_id, system_id, category, service_line, l12m_spend, p12m_spend,
                                  growth_pct, window_l12m, window_p12m)
           SELECT hospital_id, system_id, category, service_line,
                  ROUND(SUM(CASE WHEN month BETWEEN :ls AND :le THEN spend_cents ELSE 0 END) / 100.0, 2),
                  ROUND(SUM(CASE WHEN month BETWEEN :ps AND :pe THEN spend_cents ELSE 0 END) / 100.0, 2),
                  CASE WHEN SUM(CASE WHEN month BETWEEN :ps AND :pe THEN spend_cents ELSE 0 END) = 0 THEN NULL
                       ELSE ROUND(100.0 * (SUM(CASE WHEN month BETWEEN :ls AND :le THEN spend_cents ELSE 0 END)
                                         - SUM(CASE WHEN month BETWEEN :ps AND :pe THEN spend_cents ELSE 0 END))
                                  / SUM(CASE WHEN month BETWEEN :ps AND :pe THEN spend_cents ELSE 0 END), 2) END,
                  :ls || '..' || :le, :ps || '..' || :pe
           FROM monthly_spend GROUP BY hospital_id, system_id, category, service_line""",
        {"ls": l_start, "le": l_end, "ps": p_start, "pe": p_end})
    n = conn.execute("SELECT COUNT(*) FROM indicators").fetchone()[0]
    return {"rows": n, "l12m": f"{l_start}..{l_end}", "p12m": f"{p_start}..{p_end}"}


def step_reconcile(conn: sqlite3.Connection) -> dict:
    rows = conn.execute(
        """SELECT h.hospital_id,
                  (SELECT COALESCE(SUM(amount_cents),0) FROM raw_invoices r WHERE r.hospital_id=h.hospital_id) raw_cents,
                  (SELECT COALESCE(SUM(spend_cents),0) FROM monthly_spend m WHERE m.hospital_id=h.hospital_id) agg_cents
           FROM hospitals h ORDER BY h.hospital_id""").fetchall()
    per = {r["hospital_id"]: {"raw_usd": r["raw_cents"] / 100, "monthly_spend_usd": r["agg_cents"] / 100,
                              "diff_usd": (r["agg_cents"] - r["raw_cents"]) / 100} for r in rows}
    bad = {h: v for h, v in per.items() if v["diff_usd"] != 0}
    if bad:
        raise ReconcileError(json.dumps({"mismatch": bad}))
    return {"per_hospital": per}


# ---------------------------------------------------------------- driver

def run_pipeline(incoming: Path | None = None, planted_bugs: bool | None = None) -> dict:
    incoming = Path(incoming or INCOMING)
    conn = db.connect()
    db.init_db(conn)
    bugs = db.planted_bugs_enabled(conn) if planted_bugs is None else planted_bugs
    run_id = conn.execute("INSERT INTO pipeline_runs(started_at, status, planted_bugs) VALUES (?,?,?)",
                          (now_iso(), "running", int(bugs))).lastrowid
    conn.commit()
    steps: list[dict] = []

    def record(step: str, status: str, detail) -> None:
        entry = {"step": step, "status": status, "detail": detail, "logged_at": now_iso()}
        steps.append(entry)
        log.info("pipeline[%s] %s %s %s", run_id, step, status, detail)

    conn.isolation_level = None  # manual transaction control
    status, summary = "published", ""
    try:
        conn.execute("BEGIN IMMEDIATE")
        for name, fn in (("ingest", lambda: step_ingest(conn, incoming)),
                         ("categorize", lambda: step_categorize(conn)),
                         ("aggregate", lambda: step_aggregate(conn, bugs)),
                         ("indicators", lambda: step_indicators(conn)),
                         ("reconcile", lambda: step_reconcile(conn))):
            t0 = time.perf_counter()
            try:
                detail = fn()
            except ReconcileError as e:
                record(name, "failed", json.loads(str(e)))
                raise
            detail["ms"] = round((time.perf_counter() - t0) * 1000)
            record(name, "ok", detail)
        end_month = conn.execute("SELECT MAX(month) FROM raw_invoices").fetchone()[0]
        start_month = conn.execute("SELECT MIN(month) FROM raw_invoices").fetchone()[0]
        db.set_meta(conn, "data_end_month", end_month)
        db.set_meta(conn, "data_start_month", start_month)
        db.set_meta(conn, "published_at", now_iso())
        db.set_meta(conn, "published_run_id", str(run_id))
        db.set_meta(conn, "published_fingerprint", json.dumps(fingerprint(conn)))
        conn.execute("COMMIT")
        record("publish", "ok", {"data_range": f"{start_month}..{end_month}"})
        summary = f"published {start_month}..{end_month}"
    except ReconcileError:
        conn.execute("ROLLBACK")
        status, summary = "aborted", "reconcile mismatch; publish aborted, previous data kept"
        record("publish", "aborted", summary)
    except Exception as e:  # noqa: BLE001 - recorded and re-reported
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        status, summary = "failed", f"{type(e).__name__}: {e}"
        record("publish", "failed", summary)
    conn.isolation_level = ""
    with conn:
        conn.execute("UPDATE pipeline_runs SET finished_at=?, status=?, detail=? WHERE run_id=?",
                     (now_iso(), status, summary, run_id))
        conn.executemany("INSERT INTO pipeline_log(run_id, step, status, detail, logged_at) VALUES (?,?,?,?,?)",
                         [(run_id, s["step"], s["status"], db.dumps(s["detail"]), s["logged_at"]) for s in steps])
    conn.close()
    return {"run_id": run_id, "status": status, "summary": summary, "planted_bugs": bugs, "steps": steps}


def fingerprint(conn: sqlite3.Connection) -> dict:
    """Row counts and cent totals of the published tables; compared later to prove nothing changed them."""
    raw = conn.execute("SELECT COUNT(*), COALESCE(SUM(amount_cents), 0) FROM raw_invoices").fetchone()
    agg = conn.execute("SELECT COUNT(*), COALESCE(SUM(spend_cents), 0) FROM monthly_spend").fetchone()
    ind = conn.execute("SELECT COUNT(*), COALESCE(ROUND(SUM(l12m_spend), 2), 0) FROM indicators").fetchone()
    return {"raw_invoices": {"rows": raw[0], "amount_cents": raw[1]},
            "monthly_spend": {"rows": agg[0], "spend_cents": agg[1]},
            "indicators": {"rows": ind[0], "l12m_spend": ind[1]}}


def last_run(conn: sqlite3.Connection) -> dict | None:
    row = conn.execute("SELECT * FROM pipeline_runs ORDER BY run_id DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    result = run_pipeline()
    print(f"pipeline run {result['run_id']}: {result['status'].upper()} - {result['summary']} (planted_bugs={'on' if result['planted_bugs'] else 'off'})")
    for s in result["steps"]:
        print(f"  [{s['status']:>7}] {s['step']:<11} {json.dumps(s['detail'], default=str)}")
    raise SystemExit(0 if result["status"] == "published" else 1)


if __name__ == "__main__":
    main()
