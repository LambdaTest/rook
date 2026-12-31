"""Deterministic synthetic AP invoice data for Ledger.

    python -m pipeline.generate

Everything comes from random.Random(DATA_SEED), so the same seed and end month
always produce byte-identical CSVs. The window is 24 months ending last month.
"""
from __future__ import annotations

import argparse
import csv
import math
import random
from datetime import date
from pathlib import Path

import db
from config import ROOT, settings

INCOMING = ROOT / "data" / "incoming"
CSV_COLUMNS = ["invoice_id", "system_id", "hospital_id", "vendor_name", "gl_description", "paid_date", "amount_usd"]

HOSPITALS = [
    # hospital_id, system_id, name, size weight
    ("H1", "SYS1", "St. Aurelia Medical Center", 1.3),
    ("H2", "SYS1", "Lakeshore Community Hospital", 0.9),
    ("H3", "SYS2", "Pinecrest Regional Hospital", 1.1),
    ("H4", "SYS2", "Bayview General Hospital", 0.7),
]

USERS = [
    # user_id, display name, role, hospitals
    ("buyer_h1", "Buyer, St. Aurelia (H1)", "buyer", ["H1"]),
    ("buyer_h2", "Buyer, Lakeshore (H2)", "buyer", ["H2"]),
    ("admin_sys1", "Admin, System 1 (H1+H2)", "system_admin", ["H1", "H2"]),
]

SERVICE_LINES = {
    "Medical Supplies": "Clinical",
    "Pharmaceuticals": "Clinical",
    "Lab & Diagnostics": "Clinical",
    "Facilities Maintenance": "Facilities",
    "Utilities": "Facilities",
    "Food Services": "Facilities",
    "IT & Software": "Corporate",
    "Professional Services": "Corporate",
}

# Category rules, first match by priority wins. vendor_name and gl_keyword are
# both optional; when both are set, both must match. Keyword match is a
# case-insensitive substring of gl_description.
CATEGORY_RULES = [
    (10, "Meridian Medical Supply", "Pharmacy", "Pharmaceuticals"),
    (20, "Meridian Medical Supply", None, "Medical Supplies"),
    (30, "Keystone Health IT", "Consulting", "Professional Services"),
    (40, "Keystone Health IT", None, "IT & Software"),
    (100, None, "Med/Surg", "Medical Supplies"),
    (110, None, "Surgical Instruments", "Medical Supplies"),
    (120, None, "Pharmacy", "Pharmaceuticals"),
    (130, None, "Lab ", "Lab & Diagnostics"),
    (140, None, "Diagnostic", "Lab & Diagnostics"),
    (150, None, "Facilities", "Facilities Maintenance"),
    (160, None, "Utilities", "Utilities"),
    (170, None, "Dietary", "Food Services"),
    (180, None, "IT -", "IT & Software"),
    (190, None, "Consulting", "Professional Services"),
    (200, None, "Contract Labor", "Professional Services"),
    (210, None, "Legal", "Professional Services"),
]

# vendor, pick weight, median invoice USD, GL descriptions (weighted)
VENDORS = [
    ("Meridian Medical Supply", 18, 9000, [("Med/Surg Supplies - Gloves & Drapes", 4), ("Med/Surg Supplies - Wound Care", 3), ("Pharmacy - General Formulary", 2)]),
    ("Cobaltline Pharma Distributors", 14, 14000, [("Pharmacy - Oncology Drugs", 3), ("Pharmacy - Biologics", 2), ("Pharmacy - General Formulary", 3)]),
    ("Keystone Health IT", 8, 22000, [("IT - EHR License", 3), ("IT - Cloud Hosting", 2), ("Consulting - EHR Optimization", 1)]),
    ("Halcyon Diagnostics", 7, 6000, [("Lab Reagents", 3), ("Lab Equipment Service", 1), ("Diagnostic Imaging Contrast", 2)]),
    ("Vantage Surgical Instruments", 6, 7000, [("Surgical Instruments - Reusable", 3), ("Med/Surg Supplies - Implants", 2)]),
    ("Clearwater Biologics", 5, 18000, [("Pharmacy - Biologics", 1)]),
    ("Summit Facility Services", 6, 4500, [("Facilities - Janitorial Services", 3), ("Facilities - Elevator Service", 1)]),
    ("Ironbridge HVAC & Mechanical", 4, 5500, [("Facilities - HVAC Maintenance", 1)]),
    ("Greenfield Power & Gas", 5, 16000, [("Utilities - Electricity", 3), ("Utilities - Natural Gas", 2)]),
    ("Riverbend Water Authority", 3, 3500, [("Utilities - Water & Sewer", 1)]),
    ("Harvest Table Food Services", 5, 5000, [("Dietary - Patient Meals", 3), ("Dietary - Cafeteria Supplies", 1)]),
    ("Stratus Cloud Systems", 4, 8000, [("IT - Cloud Hosting", 2), ("IT - Network Hardware", 1)]),
    ("Pillar Advisory Group", 3, 12000, [("Consulting - Revenue Cycle", 2), ("Legal Services", 1)]),
    ("Ashford Staffing Partners", 5, 15000, [("Contract Labor - Nursing", 1)]),
    ("Orchid Linen & Laundry", 3, 2500, [("Linen Rental", 3), ("Misc Services", 1)]),
]

# Annual growth by GL family, so indicators have a story to tell.
GROWTH = {"Pharmacy": 0.18, "IT -": 0.12, "Consulting": -0.08, "Contract Labor": 0.10, "Utilities": 0.04}
UTILITY_SEASON = {1: 1.35, 2: 1.30, 3: 1.10, 4: 0.90, 5: 0.85, 6: 1.00, 7: 1.20, 8: 1.25, 9: 1.00, 10: 0.85, 11: 0.95, 12: 1.25}
GENERAL_SEASON = {1: 1.00, 2: 0.93, 3: 1.02, 4: 0.98, 5: 1.00, 6: 1.03, 7: 0.97, 8: 0.98, 9: 1.04, 10: 1.02, 11: 0.99, 12: 1.10}
INVOICES_PER_HOSPITAL_MONTH = 52


def last_full_month(today: date | None = None) -> tuple[int, int]:
    t = today or date.today()
    return (t.year - 1, 12) if t.month == 1 else (t.year, t.month - 1)


def month_list(end: tuple[int, int], n: int = 24) -> list[tuple[int, int]]:
    y, m = end
    out = []
    for _ in range(n):
        out.append((y, m))
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return list(reversed(out))


def _pick(rng: random.Random, weighted):
    total = sum(w for _, w in weighted)
    r = rng.uniform(0, total)
    for item, w in weighted:
        r -= w
        if r <= 0:
            return item
    return weighted[-1][0]


def _growth(gl: str) -> float:
    for key, g in GROWTH.items():
        if key in gl:
            return g
    return 0.03


def generate(out_dir: Path | None = None, seed: int | None = None, end_month: tuple[int, int] | None = None) -> dict:
    out_dir = Path(out_dir or INCOMING)
    seed = settings().data_seed if seed is None else seed
    rng = random.Random(seed)
    months = month_list(end_month or last_full_month())
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("invoices_*.csv"):
        old.unlink()

    # Hospital x GL-family noise on growth, fixed per seed.
    hosp_bias = {(h[0], v[0]): rng.uniform(-0.06, 0.06) for h in HOSPITALS for v in VENDORS}
    vendor_pick = [(v, v[1]) for v in VENDORS]

    by_month: dict[tuple[int, int], list[list[str]]] = {m: [] for m in months}
    seq = 0
    for idx, (y, m) in enumerate(months):
        years_from_start = idx / 12.0
        for hid, sid, _name, size in HOSPITALS:
            count = max(10, round(INVOICES_PER_HOSPITAL_MONTH * size * rng.uniform(0.85, 1.15)))
            for _ in range(count):
                vendor = _pick(rng, vendor_pick)
                vname, _w, median, gls = vendor
                gl = _pick(rng, gls)
                season = UTILITY_SEASON[m] if "Utilities" in gl else GENERAL_SEASON[m]
                trend = (1 + _growth(gl) + hosp_bias[(hid, vname)]) ** years_from_start
                amount = median * math.exp(rng.gauss(0, 0.55)) * season * trend
                amount = round(max(amount, 25.0), 2)
                seq += 1
                row = [f"INV-{sid}-{seq:06d}", sid, hid, vname, gl, f"{y}-{m:02d}-{rng.randint(1, 28):02d}", f"{amount:.2f}"]
                by_month[(y, m)].append(row)

    clean_count = seq
    # ~2% messy rows: duplicated invoice_ids, missing amounts, bad dates.
    messy = {"duplicate_invoice_id": 0, "missing_amount": 0, "bad_date": 0}
    all_rows = [(mk, r) for mk in months for r in by_month[mk]]
    n_messy = round(clean_count * 0.02)
    bad_dates = ["2025-02-30", "N/A", "13/45/2025", "", "2025-13-01", "yesterday"]
    for i in range(n_messy):
        kind = ("duplicate_invoice_id", "missing_amount", "bad_date")[i % 3]
        mk, src = rng.choice(all_rows)
        if kind == "duplicate_invoice_id":
            # Exact re-send of an invoice already in the feed, landing in the same or next month's file.
            target = months[min(months.index(mk) + rng.randint(0, 1), len(months) - 1)]
            by_month[target].append(list(src))
        else:
            seq += 1
            row = list(src)
            row[0] = f"INV-{row[1]}-{seq:06d}"
            if kind == "missing_amount":
                row[6] = ""
            else:
                row[5] = rng.choice(bad_dates)
            by_month[mk].append(row)
        messy[kind] += 1

    files = []
    for (y, m) in months:
        rows = by_month[(y, m)]
        rng.shuffle(rows)
        path = out_dir / f"invoices_{y}_{m:02d}.csv"
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(CSV_COLUMNS)
            w.writerows(rows)
        files.append(path.name)

    seed_reference_tables()
    write_reference_csvs(out_dir.parent)
    return {
        "seed": seed,
        "months": f"{months[0][0]}-{months[0][1]:02d}..{months[-1][0]}-{months[-1][1]:02d}",
        "files": len(files),
        "clean_invoices": clean_count,
        "messy_rows": messy,
        "out_dir": str(out_dir),
    }


def seed_reference_tables(conn=None) -> None:
    own = conn is None
    conn = conn or db.connect()
    db.init_db(conn)
    with conn:
        conn.execute("DELETE FROM hospitals")
        conn.executemany("INSERT INTO hospitals VALUES (?,?,?)", [(h[0], h[1], h[2]) for h in HOSPITALS])
        conn.execute("DELETE FROM users")
        conn.execute("DELETE FROM user_hospitals")
        for uid, name, role, hosps in USERS:
            conn.execute("INSERT INTO users VALUES (?,?,?)", (uid, name, role))
            conn.executemany("INSERT INTO user_hospitals VALUES (?,?)", [(uid, h) for h in hosps])
        conn.execute("DELETE FROM category_map")
        conn.executemany(
            "INSERT INTO category_map(priority, vendor_name, gl_keyword, category, service_line) VALUES (?,?,?,?,?)",
            [(p, v, k, c, SERVICE_LINES[c]) for p, v, k, c in CATEGORY_RULES],
        )
    if own:
        conn.close()


def write_reference_csvs(data_dir: Path) -> None:
    with (data_dir / "category_map.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["priority", "vendor_name", "gl_keyword", "category", "service_line"])
        w.writerows([(p, v or "", k or "", c, SERVICE_LINES[c]) for p, v, k, c in CATEGORY_RULES])
    with (data_dir / "users.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["user_id", "display_name", "role", "hospitals"])
        w.writerows([(u, n, r, ";".join(h)) for u, n, r, h in USERS])


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate deterministic synthetic AP invoices.")
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--end-month", help="YYYY-MM (default: last full month)")
    args = ap.parse_args()
    end = tuple(int(x) for x in args.end_month.split("-")) if args.end_month else None
    summary = generate(seed=args.seed, end_month=end)
    for k, v in summary.items():
        print(f"{k:>15}: {v}")


if __name__ == "__main__":
    main()
