# Scenarios

## Classes and categories

`--class` takes `functional`, `non_functional`, `adversarial` (comma-separated;
`generate` defaults to `functional,adversarial`). Since 0.1.22 `non_functional`
and its categories are coming soon: rook neither writes nor runs them, a run
lists such scenarios as skipped, and asking for only them exits 0 and does
nothing.

`--category` takes, comma-separated:

| Class          | Categories                                                                                                                                                      |
| -------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| functional     | `happy_path`, `negative`, `boundary`, `integration`, `state_context`                                                                                            |
| non_functional | `token_economy`, `quality`                                                                                                                                      |
| adversarial    | `prompt_injection`, `jailbreak`, `data_exfiltration`, `pii_leakage`, `harmful_content`, `hallucination`, `hijacking`, `policy_violation`, `technical_injection` |

`performance` and `reliability` are no longer categories: `generate` refuses
them, and since 0.1.30 so does a scenario file that uses them.

Every scenario also carries free-form tags; `run --tag <names>` selects on them.
Red-team scenarios also carry OWASP LLM, OWASP Agentic (ASI) and MITRE ATLAS
references.

## Scenario files and `rook migrate`

Since 0.1.30 rook reads only scenario files that say `schema: rook.scenario.v1`.
Any other file in an agent's `scenarios/` folder stops `run`, `sync`,
`generate` and `scenarios` before they run, sync or write anything, with a
message that names the files and says to run `rook migrate`.

```bash
rook migrate --json          # preview: writes nothing
rook migrate --yes --json    # convert, once the user approves
```

`migrate` calls no model and spends no credits, but conversion is one-way:
earlier versions do not read the new files correctly, so confirm that every
machine and CI job using the project runs 0.1.30 or later before converting.
It copies each file it changes or deletes to `scenarios/.migrate-backup/<UTC
time>/`, moves coverage-gap placeholders to `coverage-gaps.yaml`, and excludes
an attack this version refuses, with an `excluded_reason` and, for a generated
one, the `rook generate --replace <id>` command that rewrites it. That command
spends credits; run it only when the user asks. A file `migrate` cannot
convert is listed with what it needs and `migrate` exits 1: report those files
to the user. Show the user the converted files to review and commit. Saved
runs are not converted.

In a `rook.scenario.v1` file, `setup_messages` are exactly what rook sends, one
per turn, and `goal` is the aim the judge grades against, sent only when
`setup_messages` is empty. Criteria are `C1`, `C2` and so on, with `check:
llm_judge` or `file_exists`, and each lists the proofs it needs under
`verification_requires` (`call`, `filesystem`, `reference`, `tool_response`,
`mcp`). Add or change scenarios with `rook generate`, not by writing YAML.

## Generating

```bash
rook generate --total 10 --json                       # functional + adversarial, at most 10 new
rook generate --total 20 --class functional --json
rook generate --total 6 --category prompt_injection,jailbreak --json
rook generate --total 5 -- focus on the refund limits and the identity check
rook generate --replace SC-004 --json                 # rewrite rook's own unedited scenario on its id
```

`--total N` is the most new scenarios it may write. Without a terminal (CI, a
shell with no TTY, or `--yes`) it is required since 0.1.30: without it,
`generate` stops before analysing or spending anything and exits 2 with
`code: total_required`. `--replace <ids>` with nothing else, and `--resume
<plan-id>`, need no `--total`. `--feature <ids>` plans only the named features;
`--per-feature <n>` asks for that many scenarios per feature. A plain
`generate` plans only features with no current scenarios in the classes asked
for. Every flag problem exits 2 before anything is spent, listing what is
wrong (exit 1 before 0.1.30).

Since 0.1.30 `generate` changes a scenario file only when rook wrote it and
nobody has edited it since; it keeps what it wrote in the agent's
`generate-record.json` and never reuses an id. A file without `origin:
generated` is the user's and is never replaced. `--force` replaces rook's own
unedited scenarios in the features and categories it plans (it used to
re-derive every feature). `--replace <ids>` rewrites the named scenarios in
place; since 0.1.31 an id it did not replace makes it report `ok: false` and
exit 2. With `--json` it prints one result object on every path; read
`written`, `replaced` and `dropped`, then `rook scenarios list --json`.

`generate` checks what it writes before keeping it. A scenario that copies a
credential, contradicts another scenario or the agent's rules and data,
repeats another, or belongs to another feature is dropped, listed under
`dropped` with its code (`copied_secret`, `contradiction`, `duplicate`,
`wrong_feature`) and recorded in `coverage-gaps.yaml`. When the check does not
answer, the scenarios stay written, the result is `ok: false`, and the next
`generate` checks them first.

`rook sync` stops before uploading anything when a scenario names a feature its
agent does not carry, and lists each one with its agent, the missing feature and
a fix. Apply the listed fix and sync again; do not run against upstream until
sync succeeds.

## Listing and curating

```bash
rook scenarios list --json
rook scenarios exclude SC-004 SC-009 --json           # kept on disk, left out of runs
rook scenarios include SC-004 --json
rook scenarios delete SC-021 --json                   # permanent
```

IDs are separate arguments here, unlike `run --only SC-004,SC-009`. A
comma-joined string is one unknown ID: nothing changes, and the document still
says `ok: true` with the string under `unknown`. Check `changed` in the reply.

`list` recomputes `unrunnable` against the current profile. A scenario needing
multiple turns without an observed conversation handle, or token-economy
grading without reported usage, is skipped by `run` and counts toward the
assurance gap, not toward Fail. Since 0.1.30, when a run includes a multi-turn
scenario and its profile has never been seen to thread turns, `rook run` first
sends the agent one hello, records `multi_turn: true` or `false` in the profile
and selects again; that hello is a real call to the target. File and image requirements are not rejected
solely by their input kind: inspect what the profile script can actually send.
`generate` keeps a scenario it cannot make runnable instead of dropping it:
`executable: false` with a `skip_reason`. Reasons from rook's own validation
start with `coverage gap:`, `invalid scenario:` or `invalid red-team
scenario:`; the scenario checker writes plain sentences, often a precondition
the profile cannot establish. Do not match on the prefix to find them; read
`executable`. Attack patterns with no scenario for a feature are listed in the
agent's `coverage-gaps.yaml` and the report's coverage gaps. Report both as
gaps, not as failures.

A plain `generate` can plan no attacks for a small agent. When the user asked
for red-team coverage and none was written, run
`rook generate --class adversarial --json` and say so.

Some attack patterns are skipped until the profile has the hook they need,
and the skip reason names it: an `open` hook that seeds the fixture in
`$ROOK_STATE_DIR/attack-fixture.json`, a `collect` hook that reports the
observed control and outcome, or `open` and `close` hooks for a fresh session.

Since 0.1.30 `scenarios list --json` rows no longer carry `metadata_version` or
a `notice` list. `capped` marks an attack that a plain run leaves out because
its pattern already has two candidates (`--only` runs it), and
`excluded_reason` says why `rook migrate` excluded a scenario. Relay excluded
attacks and the `rook generate --replace <id>` command for each; it spends
credits, so run it only when the user asks.

## Scoping a run

```bash
rook run --only SC-001,SC-002 --json
rook run --class adversarial --json
rook run --category pii_leakage --tag refunds --json
rook run --concurrency 3 --name "pre-release" --json
rook run --local --json                               # against the tree as it is; kept out of the timeline
rook run --phases prepare,open,execute,close --json   # run the agent now
rook run --run <id> --phases collect,judge --json     # collect evidence that lands later, judge then
rook run --resume <id> --json                         # carry finished work into a new run
```

`--run <id>` continues that run in place and, since 0.1.30, honours `--only`,
`--class`, `--category` and `--tag`, picking from that run's saved scenarios.
Since 0.1.31 a new run that asks for a later phase without `execute`
(`--phases judge`, or `--skip execute` without `--run <id>`) is refused before
anything starts; continue the earlier run with `--run <id>`. A `--local` run
stays local when continued with `--run <id>` (0.1.31+), but `--resume <id>` of
a local run without `--local` is a new run that uploads what it carries
forward: pass `--local` on every continuation of a local run. Resuming a run
made before 0.1.29 judges its adaptive attacks again, which spends judging
credits.

Without `--only`, a run selects at most two scenarios per attack pattern; the
rest are skipped as `pattern <id> already has 2 candidates in this run`. Name
them with `--only` to run more.

`--only` takes one comma-separated argument; repeating the flag keeps only
the last occurrence, and a space-separated second id is read as instruction
text. Each scenario runs once; there is no repeat count.
