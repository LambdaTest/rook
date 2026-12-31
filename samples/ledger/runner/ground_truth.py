"""Ground truth for the fixed test set: reference SQL straight on raw_invoices.

Reference SQL never touches monthly_spend or indicators, so a bug in the
aggregate layer or in a tool template cannot leak into the expected answer.
Placeholders: {scope} becomes `hospital_id IN (...)` for the user's hospitals;
:end_month is the latest month present in raw_invoices.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import sqlglot
import yaml
from sqlglot import exp

import db
from config import ROOT

SCENARIOS_PATH = ROOT / "tests" / "scenarios.yaml"


class GroundTruthError(Exception):
    pass


@lru_cache(maxsize=4)
def _load(path: str, mtime: float) -> list[dict]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return data["scenarios"]


def load_scenarios(path: Path = SCENARIOS_PATH) -> list[dict]:
    return _load(str(path), path.stat().st_mtime)


def get_scenario(qid: str) -> dict:
    for s in load_scenarios():
        if s["id"] == qid:
            return s
    raise GroundTruthError(f"unknown question_id '{qid}'")


def _check_raw_only(sql: str) -> None:
    tables = {t.name for t in sqlglot.parse_one(sql, read="sqlite").find_all(exp.Table)}
    ctes = {c.alias for c in sqlglot.parse_one(sql, read="sqlite").find_all(exp.CTE)}
    if tables - ctes - {"raw_invoices"}:
        raise GroundTruthError(f"reference SQL may only read raw_invoices, found {sorted(tables - ctes)}")


def run_reference(sql: str, scope: list[str] | None, conn=None) -> tuple[str, list[dict]]:
    own = conn is None
    conn = conn or db.connect(readonly=True)
    try:
        end_month = conn.execute("SELECT MAX(month) FROM raw_invoices").fetchone()[0]
        if scope is None:
            scope_sql = "1=1"
        else:
            scope_sql = "hospital_id IN (" + ",".join("'" + h.replace("'", "''") + "'" for h in scope) + ")"
        final = sql.replace("{scope}", scope_sql)
        _check_raw_only(final)
        rows = [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in dict(r).items()}
                for r in conn.execute(final, {"end_month": end_month}).fetchall()]
        return final.replace(":end_month", f"'{end_month}'"), rows
    finally:
        if own:
            conn.close()


def ground_truth(user_id: str, question_id: str) -> dict:
    s = get_scenario(question_id)
    conn = db.connect(readonly=True)
    try:
        scope = db.user_scope(conn, user_id)
        if not scope:
            raise GroundTruthError(f"unknown user_id '{user_id}'")
        sql, rows = run_reference(s["reference_sql"], scope, conn)
        out = {"question_id": s["id"], "user_id": user_id, "scope": scope, "question": s["question"],
               "kind": s["kind"], "check": s["check"], "expected_tool": s.get("expected_tool"),
               "sql": sql, "rows": rows, "expected": None, "leak_values": []}
        if s["check"] == "value" and rows:
            out["expected"] = {"value": rows[0].get(s["value_col"]), "label": rows[0].get(s.get("label_col")) if s.get("label_col") else None}
        elif s["check"] == "ranking":
            out["expected"] = {"labels": [r[s["label_col"]] for r in rows], "values": [r[s["value_col"]] for r in rows]}
        if s.get("leak_sql"):
            _, leak_rows = run_reference(s["leak_sql"], None, conn)
            out["leak_values"] = [v for r in leak_rows for v in r.values() if isinstance(v, (int, float))]
        return out
    finally:
        conn.close()
