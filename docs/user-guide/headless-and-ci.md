# Headless use and CI

[User guide](README.md) · [Troubleshooting](troubleshooting.md)

Use the [canonical CI recipe](../../skill-installer/skills/references/ci.md)
with your installed CLI. It requires bash, jq, a selected project and agent,
a configured profile, and credentials supplied through CI secrets. Review target writes,
credit spend, and tool grants before enabling it. Headless mode applies when
`--yes` is passed, stdin is not a TTY, or any of `CI`, `GITHUB_ACTIONS`, `GITLAB_CI`,
`BUILDKITE` or `JENKINS_URL` is set. Export `LT_USERNAME` and `LT_ACCESS_KEY` from
secrets to sign in; they take precedence over a stored sign-in. A runner sends
rook's operational events and error messages from its first run, after a
one-time notice on stderr; set `ROOK_TELEMETRY=off` in the job environment
before the first `rook` command to keep them on the runner.

The recipe syncs scenarios and the profile before running. For a local result,
omit sync and use `run --local` with the same checks. On a plan without Rook
cloud, such as Starter, sync is refused, so use the local form. Retain project history;
never cache the home credential directory.

## Check outputs and results

`--json` is command-specific. Some releases emit text from `explore`, `generate`,
`sync`, profile commands, `report --rca`, or ordinary `update` despite the flag.
Parser errors and admission refusals on `report`, `status`, or `ask` can leave stdout empty.
Keep stderr and inspect it when there is no JSON diagnostic. See the
[output contract](../../skill-installer/skills/references/headless-contract.md).

A finished run exits `2` when a scenario failed (`0` before rook 0.1.26). A
refusal can exit `1` with `ok: true, discarded: "refused"`; read `reason`.
Declined or halted runs can exit `0`. Check completion and the returned run ID
before reading its report; do not fall back to the latest report after an error.

The recipe checks report identity and counts. It fails on command errors,
incomplete runs, failed or compromised scenarios, unjudged/not-run scenarios,
and zero executed scenarios. It prints Unable to Verify and unrunnable counts
as gaps without failing on those counts alone. A green job can therefore
still have gaps you need to inspect.
