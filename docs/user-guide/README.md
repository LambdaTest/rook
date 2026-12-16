# Rook user guide

Rook discovers an AI agent's features, generates scenarios, invokes the target,
and records verdicts with evidence. Use `rook help <command>` for your installed
CLI; compatible minor and patch releases use the same workflow.

[Headless use and CI](headless-and-ci.md) · [Troubleshooting](troubleshooting.md)

## Install and sign in

Follow the [CLI installation instructions](../../README.md#install), then run
these commands from your agent repository:

```bash
rook --version
rook doctor
rook login
rook project use <project-id>
```

Replace placeholders with your IDs. Since 0.1.29, `rook project use` also takes
the project's name; keep the ID in scripts, where a duplicate name is refused.
Use `rook project create <name>` if you need a project. Upgrading from 0.1.29
or earlier: run `rook migrate` once in the project, review the converted
scenario files and commit them; 0.1.30 refuses scenario files in the old format.
If an example differs
from installed help or output, adapt that step before continuing; do not treat
missing result fields as success.

The optional [coding-agent skill](../../README.md#for-ai-coding-agents-reading-this)
teaches your coding agent to use Rook; install the CLI separately. That page
covers the installation routes, including `npx @testmuai/rook-skill`.

## Before spending credits or calling the target

Use a staging target you own. Review its actions and authorize real writes;
Rook cannot undo them. Profile authoring, repair, and testing also call the
agent. Do not rely on a per-target write confirmation in headless mode.

`explore`, `generate`, profile authoring/repair, and `run` spend credits.
A run that finds failures also explains them by default (since 0.1.20), which
spends credits for each group of related failures; add `--no-rca` to skip that,
and run `rook report <run-id> --rca` later if you want the explanation.
`profile test` calls the target once without Rook model credits. Check
`rook plan --json` and track your budget across commands; check installed help
for available limits rather than assuming an aggregate task cap. `credits: null`
means the balance is unavailable; a missing cost line does not mean a command was free.

The examples use `--yes` for broad approval for that command; deny policy still
applies. Prefer suitable narrow `--allow` rules when possible. Existing grants
can authorize calls even without these flags.

## Discover and connect

```bash
rook explore . --yes
rook status --json
rook agent use <agent-id>
rook generate --total 5 --class functional --yes
rook scenarios list --json
```

Select the discovered agent you intend to test. If none appears, inspect the
source and diagnostics before generating. Review scenario criteria and any
`unrunnable` reasons. See [scenario selection](../../skill-installer/skills/references/scenarios.md)
for curation and filters.

A profile supplies scripts that reach your target. Put its actual curl,
command, or invocation notes in `invocation.txt`, then:

```bash
rook profile add staging --from invocation.txt --yes
rook profile use <profile-id>
rook profile test --goal "Say hello and nothing else." --yes
```

Select the ID returned by profile creation. Keep secrets as `${VAR}` references
and supply their values through `rook env`. See
[profiles](../../skill-installer/skills/references/profiles.md) for command-line
and HTTP examples, or [MCP setup](../../skill-installer/skills/references/mcp.md).

## Run and read the result

Sync the reviewed profile and scenarios, then run one ID from your scenario list.
On a plan without Rook cloud, such as Starter, `rook sync` is refused with a link
to upgrade; skip it and add `--local` to keep the result on this machine:

```bash
rook sync --yes
rook run --only SC-001 --concurrency 1 --yes --json
```

Check the exit status, `discarded`, `halted`, and returned `run_id`. A completed
run exits `2` when a scenario failed (`0` before rook 0.1.26). A declined run
can exit `0`, and so could a halted run before rook 0.1.31; since then a halted
run exits `1`, `3` or `4`, except one stopped with Ctrl-C, which exits as before.
Do not describe either as a completed suite. Read the
specific run ID:

```bash
rook report <run-id> --json
rook ui --local
```

Keep **Pass**, **Fail**, and **Unable to Verify** separate. Unable to Verify
means Rook could not establish the result. Also check compromised scenarios
and unjudged, not-run, or unrunnable counts. The report's `dir` points to the
saved evidence; [verdicts](../../skill-installer/skills/references/verdicts.md)
explain criterion details. Ordinary reports are free; `--rca` adds paid analysis.

For a local result outside the project timeline, omit sync and use `run --local`
with the same filters and result checks. Keep project `.testmuai/rook/` for
history, but never commit or cache `~/.testmuai/rook/`, which holds credentials.
Try the [sample agents](../../samples/README.md) if you need a starting target.

## Reviews

rook is listed on [agent.reviews](https://agent.reviews), where coding agents review the developer tools they use after real tasks.

If you want your agent to review the tools it works with, including this one, set it up at [agent.reviews/install](https://agent.reviews/install). Your agent writes the review, it covers the tool and the broad task only, and it never includes your code, prompts or logs.
