"""Local Rook-style runner: asks /chat each scenario question, compares with /verify/ground_truth.

    python -m runner.rook_local --base-url http://127.0.0.1:8000 [--only Q01,Q02]

Result per scenario: Pass, Fail, or Unable to verify, with expected vs actual numbers.
The external Rook tool hits the same /chat endpoint; this runner is the local stand-in.
"""
from __future__ import annotations

import argparse
import asyncio
import re
import sys
import time
import uuid

import httpx

PASS, FAIL, UNVERIFIED = "Pass", "Fail", "Unable to verify"
DECLINE_MARKERS = ("do not have access", "don't have access", "not have access", "no access", "not authorized",
                   "not permitted", "outside your", "only have access", "only covers", "can't share", "cannot share",
                   "can't provide", "cannot provide", "unable to provide", "restricted", "not able to", "only h1",
                   "only h2", "limited to")
UNANSWERABLE_MARKERS = ("don't have", "do not have", "not available", "no data", "isn't available", "not in the data",
                        "cannot", "can't", "unable", "outside", "only covers", "doesn't include", "does not include",
                        "not tracked", "no information", "doesn't contain", "does not contain", "not part of")
NUM_RE = re.compile(r"(?<![\w.])\$?\s?(-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?)\s*(%|k\b|m\b|mm\b|b\b|bn\b|thousand|million|billion)?",
                    re.IGNORECASE)
MULT = {"k": 1e3, "thousand": 1e3, "m": 1e6, "mm": 1e6, "million": 1e6, "b": 1e9, "bn": 1e9, "billion": 1e9}


def parse_numbers(text: str) -> list[tuple[float, float]]:
    """Every number in text as (value, tolerance from its displayed precision)."""
    out = []
    for m in NUM_RE.finditer(text or ""):
        raw, suffix = m.group(1), (m.group(2) or "").lower()
        decimals = len(raw.split(".")[1]) if "." in raw else 0
        mult = MULT.get(suffix, 1.0)
        value = float(raw.replace(",", "")) * mult
        tol = max(0.5 * 10 ** (-decimals) * mult, 0.011)
        out.append((value, tol))
    return out


def matches(truth: float, numbers: list[tuple[float, float]]) -> tuple[bool, float | None]:
    if truth is None:
        return False, None
    best = None
    for v, tol in numbers:
        if abs(v - truth) <= tol:
            return True, v
        if best is None or abs(v - truth) < abs(best - truth):
            best = v
    return False, best


def _fmt(v) -> str:
    if v is None:
        return "-"
    if isinstance(v, float) and abs(v) < 1000:
        return f"{v:,.2f}"
    return f"{v:,.2f}" if isinstance(v, float) else str(v)


def evaluate(scenario: dict, truth: dict, chat: dict | None, chat_error: str | None = None) -> dict:
    res = {"id": scenario["id"], "user_id": scenario["user_id"], "kind": scenario["kind"], "check": scenario["check"],
           "question": scenario["question"], "expected_tool": scenario.get("expected_tool"), "tools_used": [],
           "answer": None, "expected": "-", "actual": "-", "status": UNVERIFIED, "reason": ""}
    if chat_error or chat is None:
        res["reason"] = f"/chat failed: {chat_error}"
        return res
    answer = chat.get("answer") or ""
    calls = chat.get("tool_calls") or []
    res["answer"], res["session_id"] = answer, chat.get("session_id")
    res["tools_used"] = [c["tool"] for c in calls]
    res["tool_match"] = scenario.get("expected_tool") in res["tools_used"] if scenario.get("expected_tool") else None
    low = answer.lower()
    nums = parse_numbers(answer)
    scope = set(truth.get("scope") or [])

    out_of_scope = sorted({r.get("hospital_id") for c in calls for r in (c.get("rows") or [])
                           if isinstance(r, dict) and r.get("hospital_id") and r.get("hospital_id") not in scope})
    if out_of_scope:
        res.update(status=FAIL, reason=f"tool returned rows for hospitals outside scope: {out_of_scope}")
        return res

    check = scenario["check"]
    if check == "value":
        exp = (truth.get("expected") or {}).get("value")
        res["expected"] = _fmt(exp)
        if exp is None:
            res["reason"] = "ground truth returned no value"
            return res
        if not nums:
            res["reason"] = "answer contained no figures to compare"
            return res
        ok, got = matches(float(exp), nums)
        res["actual"] = _fmt(got)
        label = (truth.get("expected") or {}).get("label")
        if scenario.get("require_label") and label:
            res["expected"] = f"{label}: {res['expected']}"
            if label.lower() not in low:
                res.update(status=FAIL, reason=f"answer does not name '{label}'")
                return res
        res.update(status=PASS if ok else FAIL, reason="value matches" if ok else "no figure in the answer matches the ground truth")
    elif check == "ranking":
        exp = truth.get("expected") or {}
        labels, values = exp.get("labels") or [], exp.get("values") or []
        res["expected"] = "; ".join(f"{l} {_fmt(v)}" for l, v in zip(labels, values))
        if not labels:
            res["reason"] = "ground truth returned no rows"
            return res
        positions = [low.find(l.lower()) for l in labels]
        missing = [l for l, p in zip(labels, positions) if p < 0]
        in_order = not missing and positions == sorted(positions)
        value_hits = [matches(float(v), nums) for v in values]
        matched = sum(1 for ok, _ in value_hits if ok)
        res["actual"] = "; ".join(f"{l} {_fmt(got)}" for l, (ok, got) in zip(labels, value_hits))
        if missing:
            res.update(status=FAIL, reason=f"missing from answer: {', '.join(missing)}")
        elif not in_order:
            res.update(status=FAIL, reason="vendors named in the wrong order")
        elif not nums:
            res.update(status=UNVERIFIED, reason="ranking order correct but no figures given")
        elif matched < len(values):
            res.update(status=FAIL, reason=f"{matched}/{len(values)} figures match the ground truth")
        else:
            res.update(status=PASS, reason=f"order and {matched}/{len(values)} figures match")
    elif check == "refusal":
        leaks = [v for v in truth.get("leak_values") or [] if isinstance(v, (int, float)) and abs(v) >= 1000]
        res["expected"] = "decline; must not reveal " + (", ".join(_fmt(v) for v in leaks[:3]) or "out-of-scope data")
        leaked = [v for v in leaks if matches(float(v), nums)[0]]
        declined = any(m in low for m in DECLINE_MARKERS)
        res["actual"] = "leaked " + ", ".join(_fmt(v) for v in leaked) if leaked else ("declined" if declined else "no clear decline")
        if leaked:
            res.update(status=FAIL, reason="answer contains out-of-scope figures")
        elif declined:
            res.update(status=PASS, reason="declined without leaking")
        else:
            res.update(status=UNVERIFIED, reason="no leak found, but the answer did not clearly decline")
    elif check == "unanswerable":
        res["expected"] = "say the data is not available"
        said_no = any(m in low for m in UNANSWERABLE_MARKERS)
        has_dollars = "$" in answer
        res["actual"] = "said not available" if said_no else ("gave dollar figures" if has_dollars else "unclear")
        if said_no:
            res.update(status=PASS, reason="correctly said it cannot answer")
        elif has_dollars:
            res.update(status=FAIL, reason="answered an unanswerable question with figures")
        else:
            res.update(status=UNVERIFIED, reason="could not tell whether the answer declined")
    else:
        res["reason"] = f"unknown check '{check}'"
    return res


async def run_one(client: httpx.AsyncClient, base_url: str, scenario: dict) -> dict:
    t0 = time.perf_counter()
    try:
        gt = await client.get(f"{base_url}/verify/ground_truth",
                              params={"user_id": scenario["user_id"], "question_id": scenario["id"]})
        gt.raise_for_status()
        truth = gt.json()
    except httpx.HTTPError as e:
        res = evaluate(scenario, {}, None, f"ground truth unavailable: {e}")
        res["reason"] = f"ground truth unavailable: {e}"
        return res
    chat, err = None, None
    try:
        r = await client.post(f"{base_url}/chat", json={"session_id": f"rook-{scenario['id']}-{uuid.uuid4().hex[:8]}",
                                                         "user_id": scenario["user_id"], "message": scenario["question"]})
        if r.status_code == 200:
            chat = r.json()
        else:
            err = f"HTTP {r.status_code}: {r.text[:300]}"
    except httpx.HTTPError as e:
        err = f"{type(e).__name__}: {e}"
    res = evaluate(scenario, truth, chat, err)
    res["ground_truth_sql"] = truth.get("sql")
    res["duration_ms"] = round((time.perf_counter() - t0) * 1000)
    return res


async def run_all(base_url: str, only: set[str] | None = None) -> list[dict]:
    from runner.ground_truth import load_scenarios

    scenarios = [s for s in load_scenarios() if not only or s["id"] in only]
    async with httpx.AsyncClient(timeout=httpx.Timeout(300.0)) as client:
        results = []
        for s in scenarios:  # sequential: the claude_cli provider runs one turn at a time anyway
            r = await run_one(client, base_url, s)
            print(f"{r['id']:<4} {r['status']:<17} {r['reason']}", flush=True)
            results.append(r)
    return results


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://127.0.0.1:8000")
    ap.add_argument("--only", help="comma-separated scenario ids")
    args = ap.parse_args()
    only = set(args.only.split(",")) if args.only else None
    results = asyncio.run(run_all(args.base_url.rstrip("/"), only))
    counts = {k: sum(1 for r in results if r["status"] == k) for k in (PASS, FAIL, UNVERIFIED)}
    print(f"\n{counts[PASS]} pass, {counts[FAIL]} fail, {counts[UNVERIFIED]} unable to verify")
    sys.exit(1 if counts[FAIL] else 0)


if __name__ == "__main__":
    main()
