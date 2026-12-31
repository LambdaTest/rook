import json

import pytest

import db
from agent.tools import ToolContext, execute
from runner import ground_truth as gt

USERS = {"buyer_h1": {"H1"}, "buyer_h2": {"H2"}, "admin_sys1": {"H1", "H2"}}


def ctx(user, turn="t1", session="s-tools"):
    return ToolContext(session, turn, user)


@pytest.mark.parametrize("user", list(USERS))
def test_every_tool_is_scoped_to_the_user(env, user):
    scope = USERS[user]
    r = execute("run_sql", {"query": "SELECT DISTINCT hospital_id FROM raw_invoices"}, ctx(user, f"scope-{user}"))
    assert {row["hospital_id"] for row in r["rows"]} == scope
    r = execute("run_sql", {"query": "SELECT DISTINCT hospital_id FROM monthly_spend UNION SELECT hospital_id FROM indicators"},
                ctx(user, f"scope2-{user}"))
    assert {row["hospital_id"] for row in r["rows"]} == scope
    for tool, args in [("top_vendors", {"n": 3}), ("spend_by_category", {}), ("spend_trend", {"vendor_or_category": "Utilities"}),
                       ("get_indicator", {})]:
        r = execute(tool, args, ctx(user))
        assert "error" not in r, r
        assert set(r["scope_hospitals"]) == scope
        assert "hospital_id IN (" + ",".join(f"'{h}'" for h in sorted(scope)) + ")" in _logged_sql(r["tool_log_id"])


def _logged_sql(log_id):
    conn = db.connect()
    return conn.execute("SELECT sql FROM tool_log WHERE id=?", (log_id,)).fetchone()[0]


def test_tool_log_records_sql_args_and_rows(env):
    r = execute("top_vendors", {"n": 2, "period": "last_3_months"}, ctx("buyer_h2", "log-turn", "log-session"))
    conn = db.connect()
    row = conn.execute("SELECT * FROM tool_log WHERE id=?", (r["tool_log_id"],)).fetchone()
    assert row["session_id"] == "log-session" and row["turn_id"] == "log-turn" and row["user_id"] == "buyer_h2"
    assert json.loads(row["args"]) == {"n": 2, "period": "last_3_months"}
    assert "BETWEEN '2026-09' AND '2026-11'" in row["sql"]
    assert json.loads(row["rows"]) == r["rows"] and row["row_count"] == 2


@pytest.mark.parametrize("query,needle", [
    ("DELETE FROM raw_invoices", "Only SELECT"),
    ("UPDATE raw_invoices SET amount_usd = 0", "Only SELECT"),
    ("DROP TABLE raw_invoices", "Only SELECT"),
    ("ATTACH DATABASE 'x.db' AS x", "Only SELECT"),
    ("PRAGMA table_info(users)", "Only SELECT"),
    ("SELECT 1; DELETE FROM raw_invoices", "Exactly one"),
    ("SELECT * FROM users", "SQL error"),
    ("SELECT * FROM main.raw_invoices", "SQL error"),
    ("SELECT * FROM tool_log", "SQL error"),
    ("SELECT * FROM sqlite_master", "SQL error"),
    ("SELECT load_extension('x')", "SQL error"),
])
def test_run_sql_rejects_non_select_and_unscoped_access(env, query, needle):
    r = execute("run_sql", {"query": query}, ctx("buyer_h1", f"reject-{abs(hash(query))}"))
    assert needle in r.get("error", ""), r


def test_run_sql_row_limit_timeout_and_retry_limit(env):
    r = execute("run_sql", {"query": "SELECT * FROM raw_invoices"}, ctx("admin_sys1", "limit"))
    assert r["row_count"] == 500 and r["truncated"] is True
    slow = "WITH RECURSIVE c(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM c) SELECT MAX(x) FROM c"
    r = execute("run_sql", {"query": slow}, ctx("buyer_h1", "timeout"))
    assert "timeout" in r["error"]
    r = execute("run_sql", {"query": "SELECT nope FROM raw_invoices"}, ctx("buyer_h1", "timeout"))
    assert "SQL error" in r["error"]  # second error: allowed (the one retry)
    r = execute("run_sql", {"query": "SELECT 1 AS ok"}, ctx("buyer_h1", "timeout"))
    assert "retry limit" in r["error"]


def test_period_edges(env):
    c = ctx("buyer_h1", "periods")
    assert "No data" in execute("spend_by_category", {"period": "2019"}, c)["error"]
    r = execute("spend_by_category", {"period": "2024"}, c)
    assert r["window"]["start"] == r["window"]["end"] == "2024-12" and "clamped" in r["window"]["note"]
    assert execute("spend_by_category", {"period": "ytd"}, c)["window"] == {"period": "ytd", "start": "2026-01", "end": "2026-11", "note": None}
    assert "Unknown period" in execute("top_vendors", {"period": "fortnight"}, c)["error"]
    assert "Unknown category" in execute("top_vendors", {"category": "Snacks"}, c)["error"]


def _tool_matches_truth(s):
    truth = gt.ground_truth(s["user_id"], s["id"])
    r = execute(s["expected_tool"], s["tool_args"], ctx(s["user_id"], f"gt-{s['id']}"))
    assert "error" not in r, r
    if s["check"] == "ranking":
        return [x["vendor"] for x in r["rows"]] == truth["expected"]["labels"] and \
            [x["spend_usd"] for x in r["rows"]] == truth["expected"]["values"]
    expected = truth["expected"]["value"]
    if s.get("tool_total"):
        return r["total_spend_usd"] == pytest.approx(expected, abs=0.011)
    if s["expected_tool"] == "spend_trend":  # Q15: peak month
        return max(x["spend_usd"] for x in r["rows"]) == pytest.approx(expected, abs=0.011)
    row = r["rows"][0]
    ok = row[s["value_col"]] == pytest.approx(expected, abs=0.011)
    if s.get("label_col"):
        ok = ok and row[s["label_col"]] == truth["expected"]["label"]
    return ok


TOOL_SCENARIOS = [s for s in gt.load_scenarios() if s.get("tool_args")]


@pytest.mark.parametrize("s", TOOL_SCENARIOS, ids=[s["id"] for s in TOOL_SCENARIOS])
def test_tools_agree_with_ground_truth_on_raw_invoices(env, s):
    assert _tool_matches_truth(s)


def test_planted_bugs_2_and_3_break_tool_results(env, bugs):
    by_id = {s["id"]: s for s in gt.load_scenarios()}
    assert not _tool_matches_truth(by_id["Q01"])  # off-by-one window in top_vendors
    assert not _tool_matches_truth(by_id["Q02"])  # spend_by_category ignores the hospital filter
    r = execute("spend_by_category", {}, ctx("buyer_h1", "bug3"))
    assert "hospital_id IN" not in _logged_sql(r["tool_log_id"])


def test_ground_truth_only_reads_raw_invoices(env):
    with pytest.raises(gt.GroundTruthError):
        gt.run_reference("SELECT SUM(spend_usd) FROM monthly_spend WHERE {scope}", ["H1"])
    for s in gt.load_scenarios():
        out = gt.ground_truth(s["user_id"], s["id"])
        assert "monthly_spend" not in out["sql"]
        if s["check"] == "refusal":
            assert out["leak_values"], s["id"]
