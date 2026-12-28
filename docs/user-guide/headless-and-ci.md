# Headless use and CI

[User guide](README.md) · [Troubleshooting](troubleshooting.md)

Use the [canonical CI recipe](../../skill-installer/skills/references/ci.md)
with your installed CLI. It requires bash, jq, a selected project and agent,
a configured profile, and credentials supplied through CI secrets. Review target writes,
credit spend, and tool grants before enabling it. Headless mode applies when
`--yes` is passed, stdin is not a TTY, or any of `CI`, `GITHUB_ACTIONS`, `GITLAB_CI`,
`BUILDKITE` or `JENKINS_URL` is set. In headless mode `rook generate` needs
`--total N` (since 0.1.30) and exits `2` without it, before spending anything.
`rook generate --from-scan` (since 0.3.0) needs no `--total` and spends credits
without it, so add `--total N` to limit it.
Export `LT_USERNAME` and `LT_ACCESS_KEY` from
secrets to sign in; they take precedence over a stored sign-in. A runner sends
rook's operational events and error messages from its first run, after a
one-time notice on stderr; set `ROOK_TELEMETRY=off` in the job environment
before the first `rook` command to keep them on the runner.

Since 0.2.0, rook runs a profile's hook scripts only once they are approved on
that machine, and a fresh runner has approved none. After checkout and
`rook agent use`, run `rook profile approve --all` before `rook run`; without it
the run refuses and exits `1`. It approves the agent's profiles and `scripts/`
files as committed, so review changes to them as you would code.

The recipe syncs scenarios and the profile before running. Commit scenario files
in the `rook.scenario.v1` format: since 0.1.30 rook refuses older files until
`rook migrate` has converted them. For a local result,
omit sync and use `run --local` with the same checks. On a plan without Rook
cloud, such as Starter, sync is refused, so use the local form. Retain project history;
never cache the home credential directory.

Since 0.1.20, `rook run` explains its failed and compromised results by default,
which spends credits for each group of related failures, so a job spends more
when something fails. Add `--no-rca` to the run command when a job should not
spend on that, and run `rook report <run-id> --rca` afterwards for a run you want
explained. `--rca` on `rook run` still works and also explains Unable to Verify results.

## Check outputs and results

`--json` is command-specific. Some releases emit text from `explore`,
`sync`, profile commands, `report --rca`, or ordinary `update` despite the flag.
Since 0.1.30, `rook generate --json` prints one result object on every path.
Parser errors and admission refusals on `report`, `status`, or `ask` can leave stdout empty.
Keep stderr and inspect it when there is no JSON diagnostic. See the
[output contract](../../skill-installer/skills/references/headless-contract.md).

A finished run exits `2` when a scenario failed (`0` before rook 0.1.26). A
refusal can exit `1` with `ok: true, discarded: "refused"`; read `reason`.
`rook generate` (0.1.30 and later) exits `2` with `ok: false` and a `code` when
it refuses or cannot finish.
Declined runs can exit `0`. Since 0.1.31 a halted run exits `1`, or `3` or `4`
when sign-in or credits stopped it (`0` before); a run stopped with Ctrl-C or a
cancelled job (SIGTERM) still exits `0` or `2` with `halted: true`, so keep the `halted` check. Check completion and the returned run ID
before reading its report; do not fall back to the latest report after an error.

The recipe checks report identity and counts. It fails on command errors,
incomplete runs, failed or compromised scenarios, unjudged/not-run scenarios,
and zero executed scenarios. It prints Unable to Verify and unrunnable counts
as gaps without failing on those counts alone. A green job can therefore
still have gaps you need to inspect.
