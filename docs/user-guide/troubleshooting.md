# Troubleshooting

[User guide](README.md) · [Headless use and CI](headless-and-ci.md)

Start with these free setup checks:

```bash
rook doctor
rook auth status
rook plan --json
rook status --json
```

Read diagnostics as well as exit codes: an unreachable `auth status` can exit
`0`, and `credits: null` means the balance could not be fetched.

| Problem | Next action |
| --- | --- |
| Signed out | `rook login`; supply credentials through secrets in CI |
| Missing project or agent | Select the intended ID with `project use` or `agent use` |
| Scenario files not in the `rook.scenario.v1` format | Run `rook migrate`, review the converted files and commit them; fix by hand any file it lists, then run it again |
| `headless generate needs --total N` | Add `--total N`, the most scenarios to write, or use `--replace <id>` alone |
| Access denied or no credits | Ask your organization admin for access or check `rook plan` |
| Refused for the plan (`plan_required` or `upgrade_plan`) | Open the billing link the refusal names, or ask your admin; nothing ran or was charged. On Starter, keep work local with `rook run --local` |
| Exploration found no agents | Check the source path and saved state before another paid attempt |
| Profile failed or `agent_never_ran` | Inspect the exchange; test or repair the profile after approving target calls and any credits |
| Unable to Verify | Inspect the criterion and saved evidence to identify what Rook could not observe |

For a refused command, read `error`, `reason`, or `remedy` when present.
If stdout is empty, use stderr. The [troubleshooting reference](../../skill-installer/skills/references/troubleshooting.md)
explains remedies and version-specific evidence limits, including empty call
arrays and JSON-string responses. Confirm a limitation applies to your release.
Preserve unknowns rather than changing criteria to obtain a pass. [Profile instructions](../../skill-installer/skills/references/profiles.md)
cover connection tests and repair.

For a bug or disputed verdict, follow [CONTRIBUTING.md](../../CONTRIBUTING.md).
Include the command, Rook version, OS, run/scenario IDs, and the relevant
criterion and evidence. You can prepare logs with
`rook export logs --out ./rook-logs`; review them before sharing. Keep
credentials, customer data, and transcripts out of public issues. Follow
[SECURITY.md](../../SECURITY.md) for security reports.
