import filecmp

import db
from pipeline.generate import generate
from pipeline.run import run_pipeline
from tests.conftest import END_MONTH, SEED


def test_generate_is_deterministic(env, tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    generate(out_dir=a, seed=SEED, end_month=END_MONTH)
    generate(out_dir=b, seed=SEED, end_month=END_MONTH)
    files = sorted(p.name for p in a.glob("*.csv"))
    assert len(files) == 24
    match, mismatch, errors = filecmp.cmpfiles(a, b, files, shallow=False)
    assert not mismatch and not errors
    # and identical to the fixture's data
    match, mismatch, _ = filecmp.cmpfiles(a, env["incoming"], files, shallow=False)
    assert not mismatch


def test_pipeline_published_and_logged(env):
    steps = [s["step"] for s in env["run"]["steps"]]
    assert steps == ["ingest", "categorize", "aggregate", "indicators", "reconcile", "publish"]
    conn = db.connect()
    assert db.get_meta(conn, "data_end_month") == "2026-11"
    assert db.get_meta(conn, "data_start_month") == "2024-12"
    logged = conn.execute("SELECT COUNT(*) FROM pipeline_log WHERE run_id=?", (env["run"]["run_id"],)).fetchone()[0]
    assert logged == 6


def test_ingest_rejects_and_dedupes(env):
    conn = db.connect()
    gen = env["gen"]
    raw = conn.execute("SELECT COUNT(*), COUNT(DISTINCT invoice_id) FROM raw_invoices").fetchone()
    assert raw[0] == raw[1] == gen["clean_invoices"]
    reasons = dict(conn.execute("SELECT substr(reason, 1, 20), COUNT(*) FROM rejected_rows GROUP BY 1").fetchall())
    assert reasons["duplicate invoice_id"] == gen["messy_rows"]["duplicate_invoice_id"]
    assert reasons["missing amount"] == gen["messy_rows"]["missing_amount"]
    assert reasons["bad date"] == gen["messy_rows"]["bad_date"]
    total = sum(gen["messy_rows"].values())
    assert 0.015 < total / gen["clean_invoices"] < 0.025  # ~2% messy
    assert conn.execute("SELECT COUNT(*) FROM raw_invoices WHERE source_file IS NULL").fetchone()[0] == 0


def test_categories_and_service_lines(env):
    conn = db.connect()
    cats = {r[0] for r in conn.execute("SELECT DISTINCT category FROM raw_invoices")}
    lines = {r[0] for r in conn.execute("SELECT DISTINCT service_line FROM raw_invoices WHERE category <> 'Uncategorized'")}
    assert len(cats - {"Uncategorized"}) == 8 and "Uncategorized" in cats
    assert lines == {"Clinical", "Facilities", "Corporate"}
    # vendor + GL keyword rule: Meridian's pharmacy lines are Pharmaceuticals, the rest Medical Supplies
    rows = dict(conn.execute("SELECT gl_description, category FROM raw_invoices WHERE vendor_name='Meridian Medical Supply' "
                             "GROUP BY gl_description").fetchall())
    assert rows["Pharmacy - General Formulary"] == "Pharmaceuticals"
    assert rows["Med/Surg Supplies - Wound Care"] == "Medical Supplies"


def test_aggregate_reconciles_with_raw(env):
    conn = db.connect()
    for h, raw, agg in conn.execute(
            "SELECT h.hospital_id, (SELECT SUM(amount_cents) FROM raw_invoices r WHERE r.hospital_id=h.hospital_id),"
            " (SELECT SUM(spend_cents) FROM monthly_spend m WHERE m.hospital_id=h.hospital_id) FROM hospitals h"):
        assert raw == agg, h


def test_skew_and_indicators(env):
    conn = db.connect()
    spend = [r[0] for r in conn.execute("SELECT SUM(spend_cents) FROM monthly_spend GROUP BY vendor ORDER BY 1 DESC")]
    assert len(spend) == 15
    assert sum(spend[:3]) / sum(spend) > 0.4  # a few large vendors
    assert conn.execute("SELECT COUNT(*) FROM indicators").fetchone()[0] == 36  # 4 hospitals x 9 categories


def test_planted_bug_1_is_caught_by_reconcile(env, bugs):
    conn = db.connect()
    before = conn.execute("SELECT SUM(spend_cents), COUNT(*) FROM monthly_spend").fetchone()
    conn.close()
    result = run_pipeline(incoming=env["incoming"])
    assert result["status"] == "aborted"
    failed = [s for s in result["steps"] if s["status"] == "failed"]
    assert failed and failed[0]["step"] == "reconcile"
    agg = next(s for s in result["steps"] if s["step"] == "aggregate")
    assert "double-counted" in agg["detail"]["planted_bug_1"]
    conn = db.connect()
    assert tuple(conn.execute("SELECT SUM(spend_cents), COUNT(*) FROM monthly_spend").fetchone()) == tuple(before)
    assert conn.execute("SELECT status FROM pipeline_runs ORDER BY run_id DESC LIMIT 1").fetchone()[0] == "aborted"
