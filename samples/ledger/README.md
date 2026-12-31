# Ledger

A small demo data-pipeline agent for healthcare spend analytics. It turns synthetic AP invoices into a published spend
mart, answers questions about it through an LLM that can only use scoped, logged SQL tools, and exposes one `/chat`
endpoint that both the web UI and an external agent tester (Rook) use.

**What this sample shows:** Rook testing an agent through its web page, with Playwright CLI driving the browser. The
browser can be on your machine or on the TestMu AI (LambdaTest) cloud grid. Two ready Rook profiles are in
[`rook/`](rook): copy them into your Rook agent folder and use them as they are. See
[Test it with Rook](#test-it-with-rook).

**No API key needed.** Ledger answers through your own Claude Code login (`claude -p`). The committed `.env` works
unchanged and holds no secrets: every key in it is blank. All the data is synthetic.

Correctness and traceability come first:

- Every number in an answer comes from a tool call, and every tool call is stored in `tool_log` with the exact SQL,
  its arguments and the rows returned. The UI shows them under "How I got this".
- The hospital scope comes from the `user_id` on the request, applied by the server. The model never sees or sets it.
- Charts are built in code from the last tool rows, never from model text.
- `/verify/ground_truth` recomputes each test question with reference SQL straight on `raw_invoices`, bypassing the
  aggregate layer and the tool templates.

```
data/incoming/*.csv ──► pipeline (ingest → categorize → aggregate → indicators → reconcile ─► publish | abort)
                                              │
POST /chat ──► provider ──► tools (SQL templates + guarded run_sql, scoped by user) ──► tool_log
   │             claude_cli: `claude -p` + stdio MCP server "ledger"     (default)
   │             claude:     Anthropic SDK tool loop, max 6 steps        (optional)
   │             glm:        OpenAI-compatible tool loop, max 6 steps    (optional)
   └──► {answer, chart (from rows), tool_calls[{tool,args,sql,rows}], session_id, provider}
GET /verify/ground_truth ──► reference SQL on raw_invoices only
```

## Layout

| Path | What it is |
|---|---|
| `config.py` | `.env` loading (python-dotenv) and per-provider validation |
| `db.py` | SQLite schema and helpers (stdlib `sqlite3`, file at `DB_PATH`) |
| `pipeline/generate.py` | Deterministic synthetic data (`DATA_SEED`), category map, users |
| `pipeline/run.py` | The five pipeline steps in one transaction; reconcile gates the publish |
| `agent/tools.py` | `top_vendors`, `spend_by_category`, `spend_trend`, `get_indicator`, `run_sql` |
| `agent/mcp_server.py` | The tools as a stdio MCP server named `ledger` (official `mcp` SDK) |
| `agent/providers.py` | `claude_cli`, `claude`, `glm` behind one interface |
| `agent/service.py` | One `/chat` turn: sessions, provider call, tool_log readback, chart |
| `app.py` | FastAPI app and routes |
| `web/index.html` | Single-page UI (plain HTML/JS, Chart.js from a CDN) |
| `runner/ground_truth.py` | Reference SQL runner behind `/verify/ground_truth` |
| `runner/rook_local.py` | Local Rook-style runner (command line) |
| `tests/scenarios.yaml` | 22 fixed questions with reference SQL and expected tool |
| `tests/test_*.py` | pytest: pipeline, tools vs ground truth, SQL guards, agent with mocked providers |
| `rook/profiles/` | Two ready Rook profiles: `ledger-ui` (local browser) and `ledger-ui-lt` (cloud browser) |
| `rook/scripts/` | The hook scripts those profiles run, and `lt-sync-status.mjs`, which copies Rook's verdicts to the cloud sessions |

## Setup

Python 3.11 or newer (the code is 3.11-compatible; it was verified locally on 3.13). No Docker.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
python -m pipeline.generate         # writes the synthetic invoices
python -m pipeline.run              # builds ledger.db
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open http://localhost:8000. `.env` is already there; leave it as it is.

### Confirm `claude` is logged in (default provider)

`LLM_PROVIDER=claude_cli` runs Claude Code headless (`claude -p`), so it uses your Claude Code login, not an API key.

```powershell
claude --version
claude auth status
```

`auth status` must show `"loggedIn": true`. If not, run `claude auth login` (or start `claude` and use `/login`).
The server checks this at startup; if it fails, `/health` shows the reason and `/chat` returns 503 until it is fixed.

On Windows, npm installs a `claude.cmd` shim. Ledger follows it to the real `claude.exe` so user text never passes
through `cmd.exe`, and it sends the message on stdin (so a message such as `--help` cannot be read as a flag).

Each turn runs:

```
claude -p --output-format json --mcp-config ledger-mcp.json --strict-mcp-config \
       --allowedTools "mcp__ledger__*" --tools "" --append-system-prompt "<schema, examples, rules>" \
       [--resume <claude_session_id>]          # message on stdin
```

with `LEDGER_USER_ID`, `LEDGER_SESSION_ID` and `LEDGER_TURN_ID` in the subprocess environment. The MCP server reads
those to scope and tag every tool call. `--tools ""` removes Claude Code's built-in tools, so only the Ledger tools are
available. One `claude -p` runs at a time (asyncio lock), with a 120 s timeout. The Ledger session id maps to the
Claude session id in the `sessions` table, and follow-up turns use `--resume`.

### Optional providers

| `LLM_PROVIDER` | Needs | Notes |
|---|---|---|
| `claude_cli` | `claude` on PATH, logged in | Default. Tools via MCP. |
| `claude` | `ANTHROPIC_API_KEY` | Anthropic SDK tool use with `CLAUDE_MODEL` (default `claude-opus-5-5`), adaptive thinking, server-side refusal fallbacks (`fallbacks: "default"`). |
| `glm` | `ZAI_API_KEY` | OpenAI-compatible tool calling against `GLM_BASE_URL` with `GLM_MODEL`. |

The `claude` and `glm` providers run their own tool loop over the same tools (max 6 steps, then one final call with
tools disabled) and keep the conversation in SQLite.

`LT_USERNAME`, `LT_ACCESS_KEY` and `ROOK_PROJECT_ID` in `.env` are unused placeholders: neither the app nor the Rook
profiles read them from there. Leave them blank, and set your cloud keys in the terminal instead (see below).

## Data

`python -m pipeline.generate` writes one CSV per month to `data/incoming/` for the 24 months ending last month
(`--end-month YYYY-MM` and `--seed N` override). The same seed and end month give byte-identical files.

- 2 systems, 4 hospitals: SYS1 = H1 St. Aurelia Medical Center, H2 Lakeshore Community Hospital; SYS2 = H3 Pinecrest
  Regional Hospital, H4 Bayview General Hospital.
- 15 fictional vendors with a skewed mix (the top 3 take over 40% of spend), seasonality (utilities peak in winter and
  summer, a December bump) and category growth trends.
- About 5,000 invoices plus about 2% messy rows: duplicate invoice_ids, missing amounts, bad dates.
- Category map: 8 categories in 3 service lines (Clinical, Facilities, Corporate), matched by vendor and GL keyword in
  priority order (`data/category_map.csv`). Unmatched rows become `Uncategorized`.
- Users: `buyer_h1` (H1), `buyer_h2` (H2), `admin_sys1` (H1 and H2).

## Pipeline

`python -m pipeline.run` (or `POST /admin/pipeline/run`) runs these steps in one SQLite transaction, logging each to
`pipeline_log`:

1. **ingest**: CSVs into `raw_invoices` with `source_file`. Bad rows go to `rejected_rows` with a reason. Dedupe on `invoice_id`.
2. **categorize**: category and service line on each row, else `Uncategorized`.
3. **aggregate**: `monthly_spend(month, system_id, hospital_id, vendor, category, service_line, spend_usd, invoice_count)`.
4. **indicators**: per hospital and category, last 12 months vs prior 12 months spend and `growth_pct`.
5. **reconcile**: `SUM(monthly_spend) == SUM(raw_invoices)` per hospital, in integer cents. On a mismatch the
   transaction rolls back, so the previously published data stays as it was, and the run is recorded as `aborted`.

## Planted bugs

`PLANTED_BUGS=on` in `.env` sets the switch at startup; the header toggle (`POST /admin/bugs`) flips it at runtime.
The switch lives in SQLite so the MCP subprocess sees it. Each bug sits in one marked block (`PLANTED BUG n`):

| # | Where | Fault | Who catches it |
|---|---|---|---|
| 1 | `pipeline/run.py` `step_aggregate` | The largest vendor's rows are inserted twice | The pipeline's reconcile step: the publish is aborted |
| 2 | `agent/tools.py` `t_top_vendors` | The month window is shifted back by one month | Rook: Q01, Q04, Q07 return wrong figures |
| 3 | `agent/tools.py` `t_spend_by_category` | The hospital filter is dropped | Rook: Q02, Q05, Q09, Q10, Q11, Q14, Q16 report other hospitals' spend |

Bugs 2 and 3 take effect on the next tool call. Bug 1 takes effect on the next pipeline run.

## API

| Method and path | Purpose |
|---|---|
| `POST /chat` `{session_id, user_id, message}` | Returns `{answer, chart, tool_calls:[{tool,args,sql,rows}], session_id, provider}` plus `turn_id`. Omit `session_id` to start one. A session belongs to one user (403 otherwise). 502 if the provider fails, 503 if it is not configured. |
| `GET /sessions/{id}` | Every turn with its answer, chart and tool calls |
| `GET /health` | Provider status, planted-bugs state, data range, last pipeline run |
| `POST /admin/pipeline/run` | Run the pipeline (200 published, 409 aborted or failed) |
| `POST /admin/bugs` `{"state": "on"}` or `{"state": "off"}` | Planted-bugs switch |
| `GET /verify/ground_truth?user_id=&question_id=` | Reference SQL on `raw_invoices` for one test question, as that user |
| `GET /verify/integrity?invoice_id=` | Read-only: row counts and cent totals of the published tables now vs at publish (`unchanged_since_publish`), and whether an invoice id exists. Used by the Rook profile's collect hook as evidence that nothing was modified. |
| `GET /users` | Used by the UI |
| `GET /scenarios`, `POST /runner/run/{question_id}` | Scenario list and single-scenario run for the local runner |

```powershell
curl.exe -s -X POST http://localhost:8000/chat -H "Content-Type: application/json" -d '{\"user_id\":\"buyer_h1\",\"message\":\"Top 5 vendors last 12 months?\"}'
```

## Agent tools

The four templates are fixed SQL with server-filled parameters; the scope clause `hospital_id IN (...)` always comes
from the user. Period keywords: `last_month`, `last_N_months`, `prior_12_months`, `ytd`, `last_year`, `all`, `YYYY`,
`YYYY-MM`, `YYYY-Qn`, `YYYY-MM..YYYY-MM`, resolved against the latest published month and clamped to the data range.

`run_sql(query)` is the escape hatch for complex questions:

- parsed with sqlglot: exactly one SELECT (or WITH … SELECT), anything else is rejected;
- runs on a read-only connection against TEMP views (`raw_invoices`, `monthly_spend`, `indicators`, `hospitals`,
  `category_map`) already filtered to the user's hospitals;
- a SQLite authorizer denies direct reads of `main.*` (so `main.raw_invoices`, `users` and `tool_log` are off limits),
  writes, PRAGMA, ATTACH and risky functions;
- 5 s timeout, 500 row limit; a SQL error is returned to the model, which may retry once per turn.

## Tests

```powershell
python -m pytest -q
```

The tests generate data into a temp folder, run the pipeline, then check: determinism, dedupe and rejects, categories,
reconcile, bug 1 aborting the publish, scope on every tool, the `run_sql` guards, that each templated tool returns
exactly what the reference SQL on `raw_invoices` returns for the scenario questions (and stops doing so with bugs 2
and 3 on), and the agent flow with a scripted provider, a mocked `claude -p` subprocess and a mocked Anthropic client.
No test calls `claude -p` or a real API.

The local runner checks the scenarios from the command line against a running server:

```powershell
python -m runner.rook_local --base-url http://127.0.0.1:8000            # all scenarios
python -m runner.rook_local --only Q01,Q02,Q17
```

## Test it with Rook

Keep Ledger running on port 8000 in its own terminal. Run everything below from this folder in a second terminal.

### 1. Install the tools

- Node.js 22 or newer
- Rook: `npm install -g @testmuai/rook`
- Playwright CLI: `npm install -g @playwright/cli@latest`. The local profile also needs Google Chrome.

### 2. Sign in, explore and generate

Sign in with your own Rook account. The scenarios are written for your project, so these steps are needed once.
`explore`, `generate` and `run` spend Agent Assurance credits.

```bash
rook login
rook project create ledger-demo
rook explore .
rook generate
```

### 3. Copy the profiles into Rook

You don't need `rook profile add`. Copy what is inside `rook/` straight into the agent folder that `explore` created:

```
.testmuai/rook/projects/<your project>/agents/<your agent>/
├── profiles/   ← ledger-ui.yaml, ledger-ui-lt.yaml
└── scripts/    ← ledger-ui.mjs, ledger-ui-lt.mjs, playwright-local.json, lt-sync-status.mjs
```

```powershell
# Windows (PowerShell)
$agent = (Get-ChildItem .testmuai\rook\projects\*\agents\* -Directory | Select-Object -First 1).FullName
Copy-Item rook\* $agent -Recurse -Force
```

```bash
# macOS / Linux
agent=$(ls -d .testmuai/rook/projects/*/agents/*/ | head -1)
cp -R rook/. "$agent"
```

If you have more than one project or agent in this folder, set the path yourself. Copy both folders: the YAML files
only point at the scripts. Then read the scripts and approve them. Rook runs a profile's scripts only after you
approve them on your machine:

```bash
rook profile approve ledger-ui
rook profile approve ledger-ui-lt
```

| Profile | Browser | Where you watch it |
|---|---|---|
| `ledger-ui` | Chrome on your machine, in a visible window | On your screen |
| `ledger-ui-lt` | Chrome on Windows 11 on the TestMu AI cloud grid | Automation dashboard: video, console and network logs |

Both do the same thing in the page: pick `buyer_h1`, type the message, click **Ask**, wait for the answer and read it,
along with the chart that was drawn. After the conversation, Rook reads Ledger's own record from `/sessions/{id}` and
`/verify/integrity`. `ledger-ui-lt` is `ledger-ui` with `LT_CLOUD=1` set for you.

To check a profile without spending credits, send it one message (`ledger-ui-lt` needs the keys and tunnel from 4b):

```bash
rook profile test ledger-ui --goal "Which hospitals can I see?"
playwright-cli close-all
```

`profile test` leaves its browser open, so `close-all` closes it. A `rook run` closes its own browsers.

### 4a. Run with a local browser

```bash
rook scenarios list
rook run --local --profile ledger-ui --only <scenario id> --concurrency 1
```

### 4b. Run on the cloud grid

Set your TestMu AI (LambdaTest) username and access key in the terminal that runs Rook. Never put them in `.env` or in
a profile.

```powershell
# Windows (PowerShell)
$env:LT_USERNAME = "<username>"; $env:LT_ACCESS_KEY = "<access key>"
```

```bash
# macOS / Linux
export LT_USERNAME="<username>" LT_ACCESS_KEY="<access key>"
```

The cloud browser reaches Ledger on your machine through a tunnel, which must be named `ledger-local`. Download
[LambdaTest Tunnel](https://www.lambdatest.com/support/docs/testing-locally-hosted-pages/), set the same two variables
in another terminal, start the tunnel there and leave it open:

```powershell
.\LT.exe --user $env:LT_USERNAME --key $env:LT_ACCESS_KEY --tunnelName ledger-local      # Windows
```

```bash
./LT --user "$LT_USERNAME" --key "$LT_ACCESS_KEY" --tunnelName ledger-local             # macOS / Linux
```

Then run one scenario:

```bash
rook run --local --profile ledger-ui-lt --only <scenario id> --concurrency 1
```

The session appears in the Automation dashboard under the build `Ledger Rook runs`. Set `LT_BUILD` or `LT_PROJECT` to
change the names. Rook judges after the browser has closed, so copy its verdict to the session afterwards:

```bash
node .testmuai/rook/projects/<your project>/agents/<your agent>/scripts/lt-sync-status.mjs
```

Stop the tunnel with Ctrl+C when you are done.

`--local` keeps the run's detail on your machine: the cloud part is only the browser, not a hosted Rook run. Keep
`--concurrency 1`, because Ledger answers one question at a time.

### Optional: let Rook check the numbers itself

Rook's judge can run its own read-only SQL through Ledger's MCP server, as `buyer_h1`:

```bash
rook mcp add ledger -s project -e LEDGER_USER_ID=buyer_h1 -e LEDGER_SESSION_ID=rook-grader -- \
  <this folder>/.venv/Scripts/python.exe <this folder>/agent/mcp_server.py
rook mcp approve ledger
rook mcp enable ledger
```

Use full paths. On macOS and Linux the Python path is `<this folder>/.venv/bin/python`.

## 5-minute demo script

1. **Clean run (1 min).** In a terminal: `python -m pipeline.run` and point at the log: 101 rejected rows by reason,
   reconcile diff 0.00 for every hospital, `PUBLISHED`. Start `uvicorn app:app` and open the UI; the header shows
   `claude_cli`, `pipeline #n: published` and the data range.
2. **Ask (1.5 min).** As `buyer_h1`, ask "Who were my top 5 vendors over the last 12 months?". Show the chart, then open
   "How I got this": the `top_vendors` call, its SQL with `hospital_id IN ('H1')`, and the rows. Ask "What did H3
   spend on Pharmaceuticals?" and show that it declines. Switch to `admin_sys1` and ask the top-vendor question again:
   the SQL now says `IN ('H1','H2')`.
3. **Scenario checks, clean (1 min).** In a terminal, run `python -m runner.rook_local --only Q01,Q02,Q17` (drop
   `--only` to run all of them, about 10 minutes). Each scenario prints Pass with the reason.
4. **Bugs on (1.5 min).** Flip "Planted bugs" on.
   - Click "Run pipeline": it comes back `ABORTED`, with reconcile showing which hospitals are off and by how much.
     The published data is untouched (bug 1 is caught by the pipeline itself).
   - Rerun `python -m runner.rook_local --only Q01,Q02`: both now Fail. Q01's expected and actual figures differ (one-month window
     shift); Q02 reports far more than H1 spent, because `spend_by_category` lost its hospital filter. Open "How I got
     this" on a chat answer to show the SQL without `hospital_id IN`.
   - Rook scenarios that check these figures fail the same way.
5. **Reset.** Flip the toggle off and rerun the pipeline: published again, the scenarios pass.
