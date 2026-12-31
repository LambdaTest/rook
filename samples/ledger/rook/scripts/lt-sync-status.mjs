// After a Rook run with the ledger-ui-lt profile: set each LambdaTest session's status from Rook's verdict.
//
//   node <this file> [run-id]     (default: the newest run)
//
// Rook judges after the browser has closed, so the hook can only mark a session by whether the
// conversation completed. This script reads each scenario's verdict.yaml and the LambdaTest test id
// that the hook recorded in evidence/collect.json (observed.lambdatest), then updates the session:
// Pass -> passed, Fail -> failed, Unable to Verify -> unknown (set LT_UTV_STATUS to change it).
// LT_USERNAME and LT_ACCESS_KEY come from the environment; the key is never printed.
import { existsSync, readdirSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const user = process.env.LT_USERNAME;
const key = process.env.LT_ACCESS_KEY;
if (!user || !key) {
  console.error("LT_USERNAME and LT_ACCESS_KEY must be set");
  process.exit(2);
}

// This file sits in the agent's scripts folder; its runs are in ../runs.
const runsDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "runs");
const runs = (existsSync(runsDir) ? readdirSync(runsDir) : [])
  .map((name) => ({ name, dir: path.join(runsDir, name) }))
  .sort((a, b) => a.name.localeCompare(b.name));
const wanted = process.argv[2];
const run = wanted ? runs.find((r) => r.name === wanted) : runs[runs.length - 1];
if (!run) {
  console.error(`run not found: ${wanted ?? "(none)"}`);
  process.exit(2);
}

const auth = "Basic " + Buffer.from(`${user}:${key}`).toString("base64");
const scenariosDir = path.join(run.dir, "scenarios");
const builds = new Set();
let updated = 0;

console.log(`run ${run.name}`);
for (const sc of existsSync(scenariosDir) ? readdirSync(scenariosDir) : []) {
  const verdictFile = path.join(scenariosDir, sc, "verdict.yaml");
  const collectFile = path.join(scenariosDir, sc, "evidence", "collect.json");
  if (!existsSync(verdictFile) || !existsSync(collectFile)) continue;
  const verdict = readFileSync(verdictFile, "utf8").match(/^status:\s*(.+)$/m)?.[1]?.trim() ?? "unknown";
  const lt = JSON.parse(readFileSync(collectFile, "utf8"))?.observed?.lambdatest;
  if (!lt?.test_id) {
    console.log(`  ${sc}: no LambdaTest session recorded (not a cloud run)`);
    continue;
  }
  // LambdaTest also accepts skipped, ignored, unknown and error. Unable to Verify means Rook could not
  // decide, so it maps to unknown rather than failed (override with LT_UTV_STATUS).
  const status = verdict === "Pass" ? "passed"
    : verdict === "Unable to Verify" ? (process.env.LT_UTV_STATUS || "unknown")
    : "failed";
  const reason = `Rook verdict: ${verdict} (run ${run.name})`;
  const res = await fetch(`https://api.lambdatest.com/automation/api/v1/sessions/${encodeURIComponent(lt.test_id)}`, {
    method: "PATCH",
    headers: { Authorization: auth, "Content-Type": "application/json" },
    body: JSON.stringify({ status_ind: status, reason }),
  });
  const ok = res.ok;
  if (ok) updated += 1;
  if (lt.build_url) builds.add(lt.build_url);
  console.log(`  ${sc}: Rook ${verdict} -> LambdaTest ${status}${ok ? "" : ` (update failed: HTTP ${res.status})`}`);
  console.log(`    test:  ${lt.test_url ?? lt.test_id}`);
}
for (const b of builds) console.log(`build: ${b}`);
console.log(`${updated} session(s) updated`);
