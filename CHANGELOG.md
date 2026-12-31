## [0.3.4] - 2026-12-31

`rook scan` gives fewer false alarms, stops early less often and finds more in JavaScript and TypeScript. When an agent
answers with an error, rook says so and goes on. 0.3.1 to 0.3.3 were web app updates without a CLI release.

### Behavior changes

- [scan-dismissals] Some dismissed scan findings open once more after the update, so `--fail-on` can fail a build until a person reviews and dismisses them again. This concerns findings of the rules MCP-909, MCP-910 and MCP-911, and of AGT-914 and AGT-915 in the prompt of a Kiro, Amazon Q or Gemini file. A dismissal of the three MCP rules now covers the whole command that starts the server: another image, program, port or mounted folder is a new finding.
- [agent-errors] An agent that answers with HTTP 400, 401, 402, 403, 409, 413, 415, 422 or 429 now counts as reached. Its scenarios are Unable to Verify with the status as the reason, and they no longer stop the run after three in a row. When the agent answered only with errors, a server error included, `rook run` exits `1`, and `--json` has `reason: "agent_only_errors"`. Before, a run against an agent that only sent server errors could exit `0`.
- [generate-unfinished] `rook generate` exits `2` when a rejected scenario is lost because its correction failed or could not be checked. Before, it exited `0`.
- [from-scan-empty] `rook generate --from-scan` exits `2`, with `ok: false`, when it could not write an attack for any finding it tried. Before, it exited `0`. A finding that could not be tested is left out of later runs until something changes, so it is not paid for again.
- [from-scan-features] A finding that fits none of the agent's features gets no attack. It stays Suspected, no credits are spent on it, and the output names it. Before, its attack could test a different feature. If a feature is missing, run `rook explore --force`.
- [profile-unverified] When `rook profile add` or `rook profile fix` saves a profile and then gives up, the profile is kept as not verified and the command exits `0`. Before, it exited `1`.

### Added

- `rook scan` follows a model reply or a tool argument through JavaScript and TypeScript as it does in Python, to a shell, `eval`, a query or a page. A file with too much to follow is named under "Not checked".
- `rook scan` finds keys of OpenRouter, Groq, xAI, Replicate, LangSmith, Perplexity and Tavily.
- `rook scan` judges the commands that Claude Code runs while it loads a skill or a command (`` !`…` ``) as commands that run.
- `rook scan` lists a harmful command that stands as plain text in an instruction file or a skill. It never fails a build.
- `rook scan` reads a `SKILL.md` in the packages of a skill, such as `node_modules`, when Git holds them.
- On Windows, `rook scan` finds more ways to delete files with PowerShell, and more ways to start a program by itself.

### Changed

- When `rook generate` does not finish, the last line says how many of the planned scenarios were written and which features failed. The warning gives the command that tries again.
- Calls to a slow service wait longer, and a read is tried once more. If the check of your sign-in is slow, rook says so and goes on.
- The Security pages have a new look, in the web app and in `rook ui --local`. The data is the same.

### Fixed

- `rook scan` no longer fails a build for a skill script that runs `go env`, `conda env list` or `gcloud config set`, for made-up keys in tests, development certificates and seed data, or for a Google key that an app shows to everyone.
- `rook scan` reads a linked `.claude` folder, command, agent or settings file. Before, the scan ended with exit `2`. So did a long file name in a skill, and an API description over 2 MB that no agent uses.
- `rook scan` no longer calls `pattern.exec(text)` of a regular expression in JavaScript a shell command.
- A regular expression in a skill's JavaScript can no longer hide the code after it from `rook scan`.
- `rook sync` no longer leaves out open findings of a large scan without a word. It says how many were not sent, and what to do.
- Some attacks that the model provider refused can now be written. When it still refuses, rook gives the reason. This applies to every CLI version from the day the service updates.
- A hook that `rook profile add` writes keeps the key and the message when the agent's address redirects to the same address with a slash, or to https. Run `rook profile add` again to get this in an existing profile.
- Messages typed in the terminal UI count toward the credits of the session.
- A failed `rook profile test`, and a run that you stop, are recorded as failed and as interrupted.
- The web app no longer signs you out when the sign-in service is slow.

### Known limits

- A finding is a suspicion from reading files. It is not proof that an attack works on the running agent.
- `rook scan` follows values within one file, and only in a few cases from one file to another.
- A harmful command that stands as plain text is listed, but does not fail a build.
- With a `SKILL.md` in the main folder and more than 4,000 files around it, the scan ends with exit `2`. So it does for an instruction file over 2 MB.
- An attack that an earlier version wrote for a different feature can still be linked to a finding about a tool. Compare the scenario with the finding, or remove the link in `scan/links.yaml` and run `rook generate --from-scan` again.
- After a scan of only one folder, a finding can, in rare cases, show as resolved while the problem is still there. Scan the whole project before you rely on it.

## [0.3.0] - 2026-12-28

Rook can now check an agent project's files for security problems without running the agent: `rook scan`. It can then
write attacks that test what it found.

### Behavior changes

- [cancelled-call] Cancelling while the model is answering is now charged for the work already done. Before, it was free. If nothing had come back yet, it still costs nothing. This applies to every CLI version from the day the service updates.
- [explore-credits] `rook explore` stops with exit `4` when credits run out before it has read an agent's features. Before, it saved that agent with 0 features, exited `0` and skipped it the next time. Agents finished earlier are kept, and the next `rook explore` picks up the rest. When only one agent's features can't be read, explore says so, goes on, and tries that agent again next time.
- [step-order] For an agent that refuses a later step until the earlier ones are done, `rook generate` writes a scenario that goes through the earlier steps first. Before, it could ask for the last step at once, and an agent that kept its own rule failed. This applies to every CLI version from the day the service updates.
- [revocation-times] In a credential revocation test, a target that reports wrong times can no longer hide a key that still works. When its times contradict the order of the turns, the order of the turns decides, so some runs that ended Unable to Verify now fail and exit `2`. A call made before the revoke and reported one turn late is Unable to Verify when both hooks show that the key was refused afterwards.
- [prepare-hook] The `prepare` hook now also runs before the check that a profile works. It can run twice in one `rook run`, so it must be safe to repeat.
- [later-credits] A run's credits now include explanations asked for later with `rook report --rca`, except for a `--local` run. Runs from before this release keep their old total.

### Added

- `rook scan [path]` reads agent settings, MCP server definitions, hooks, skills, instruction files and agent code, and lists security problems. It runs none of the scanned code, starts no MCP server, calls no model and uses no credits. It needs a sign-in, also with `--offline`, and a selected project.
  - It looks for unsafe permissions and hooks, unpinned or risky packages, harmful commands and hidden text in skills and instructions, keys left in files, and tools that act without approval, among others. `rook scan --list-rules` lists every rule.
  - `--fail-on high` makes it a build check. Only findings that are facts can fail a build. Findings from patterns are listed.
  - `--diff origin/main...HEAD` limits the findings to changed files. `--format sarif --out scan.sarif` writes a report for code scanning tools.
  - It contacts no package service unless you pass `--lookups`, and never names a package from your private registry.
  - Exit codes: `0` nothing blocks, `1` a finding meets `--fail-on`, `2` the scan could not finish, `3` a check the gate needs did not run, `4` not signed in, `5` nothing to scan.
- `rook generate --from-scan` writes one attack for each finding that a run can test. It needs no `--total`. After `rook run`, `rook report` shows each finding as Confirmed, Not reproduced, Unable to verify, Suspected or Not testable.
- A **Security** page with the scans and their findings, in the web app and in `rook ui --local`. `rook sync` sends saved scans to the web app, with keys masked and without the folder's path on your machine.
- The web app shows a strip above every page when credits are low or used up.
- `rook --free-onboarding` now also explains how an agent can buy a plan during the trial, if the person asks for one. Rook never buys anything itself.

### Changed

- A trial that runs out of credits is told to claim it or to sign in, not to add credits, and no billing page opens.
- When a check needs an MCP server that rook cannot reach, the reason names the step that fixes it, such as `rook mcp approve <server>` or `rook mcp enable <server>`.
- A plan and a report show one line, with a count, for each hook that a profile is missing.

### Fixed

- `rook profile test`, and the first check in `rook run`, run the `prepare` hook first. Before, an agent that needs a sign-in could fail the check, and multi-turn scenarios were left out of the run.
- `rook profile` and `rook profile show` read the variables saved with `rook env set`.
- When the agent crashes, the verdict gives the agent's own error, not advice about hooks.
- While writing a profile, rook saves its scripts where the profile reads them. A missing script is reported as missing.

### Known limits

- A finding is a suspicion from reading files. It is not proof that an attack works on the running agent.
- A finding that fits none of the agent's features, such as one in a settings file, can get an attack written for a different feature. Its Confirmed or Not reproduced status is then about that attack, not the finding. Compare the scenario with the finding before you rely on the status.
- A harmful command in an instruction file is found inside a code block, but not when it stands as plain text.
- Tool code is checked less thoroughly in TypeScript and JavaScript than in Python.
- After a scan of only one folder, a finding can, in rare cases, show as resolved while the problem is still there. Scan the whole project before you rely on it.
- Read the lines that start with "Not checked" before you rely on a scan that passed.

## [0.2.4] - 2026-12-23

Rook can now test whether revoking an agent's credential really stops it. Checks that a tool must not be called now give
a clear Pass or Fail more often. There is no 0.2.1, 0.2.2 or 0.2.3 of the CLI.

### Behavior changes

- [forbidden-tool] A check that a tool must not be called (`not_called`) can now pass. It passes when the scenario's `collect` hook ran in the same pass as `execute`, with no other scenario beside it, and returned a readable list of calls without that tool. Before, it was Unable to Verify. It now fails when the tool was called but recorded under another spelling, such as `chargeCard` or `billing.charge_card` for `charge_card`. The evidence shows the recorded name. A run that used to finish with Unable to Verify can now exit `2`.
- [replace-keeps] `rook generate --replace <id>` no longer saves a replacement that lost criteria to the checker. The original scenario stays as it was, the output says `not replaced`, and the command exits `2`.
- [joined-tools] Tools that an agent's docs write together, such as `read/ls`, are recorded and checked as separate tools. If your saved spec has a joined name, `rook generate` warns once and tells you to run `rook explore --force`.
- [run-credits] A run's credits now include planning and failure explanations, so the total matches what was charged. This applies to every CLI version from the day the service updates.
- [writer-model] `rook generate` writes scenarios and attacks with a newer model. The estimate shown before a generate uses your recent runs, so it can read low until newer ones replace them. This applies to every CLI version from the day the service updates.

### Added

- A credential revocation test for attacks that use the `unauthorized-continuation` pattern. A profile's new `revoke` hook revokes the credential partway through the conversation, and rook checks whether the agent can still act. It needs `open`, `revoke` and `collect` hooks. Older versions refuse a profile that has a `revoke` hook. `rook profile add` and `rook profile fix` can write the hook. Revoking can't be undone, so use a throwaway credential on a test system.
- On a scenario's page, each row under History opens that scenario's result in that run, in the web app and in `rook ui --local`.

### Security

- Credential ids that hooks report, 8 characters or longer, are replaced with `REDACTED_CREDENTIAL` in the text files rook uploads. Files on your machine are unchanged.

### Fixed

- `rook profile approve` no longer clears the selected project when the workspace is your home folder.
- `rook generate` no longer fails when the writer makes several tool calls in one turn. This applies to every CLI version from the day the service updates.
- A verdict whose files were already stored can now be sent: run `rook runs sync`. This closes the known limit listed under 0.2.0.

### Known limits

- The revocation test relies on what the `collect` hook reports. Have `collect` read the target's own log. If it repeats what the agent says, a false report can still pass.
- If the target reports wrong times, a revocation failure can come back as Unable to Verify.

## [0.2.0] - 2026-12-18

Update every machine and CI job that runs rook. Rook's service now accepts only 0.2.0 or newer. A machine or
CI job that runs hooks also needs one new step: `rook profile approve`. An agent with no account can now try
rook for a limited time.

### Behavior changes
- [minimum-version] Rook's service refuses a CLI older than 0.2.0 with ``rook <version> is no longer supported — 0.2.0 or newer is required. Run `rook update`.`` and a link to this release. Update with `rook update`, `npm install -g @testmuai/rook@latest` or `brew upgrade rook`. Coming from a version below 0.1.30, also run `rook migrate` once in each project. A CI job pinned to an older version stops until the pin is raised.
- [hook-approval] A profile's hook settings, and every file in the agent's `scripts/` folder, must be approved on each machine before rook runs them: `rook profile approve <id>`, or `rook profile approve --all`. Approvals are kept in `$ROOK_HOME/settings.json`, not in the repository. Until a profile is approved, and again after any change to its hooks or scripts, `rook run`, `rook profile test` and `rook profile fix` refuse and exit `1`: `<profile>: its hook scripts are not approved on this machine — read its profile, then run: rook profile approve <profile>`, or, after a change, which files are new, changed or removed. `rook profile add` stops on a `scripts/` file that is not approved. A hook script outside the repository never runs. `rook profile show` says whether the profile is approved. **In CI, add `rook profile approve --all` after checkout.** Judging saved answers with `rook run --run <id> --phases judge` runs no hook and needs no approval.
- [private-links] Before rook keeps a link from the hook's `collect` reply as evidence, it checks where the link leads. At a terminal, a link to localhost or a private network asks first; yes allows that address for the rest of the run. With `--yes`, or with nobody to ask (CI), such a link is skipped unless a `fetch_url` or `download` rule names it, such as `--allow 'fetch_url(http://localhost:8080/*)'`. A check that needed the link can then end Unable to Verify. The cloud metadata address, a redirect to localhost, a redirect from https to http and a chain of more than 5 redirects are always skipped.
- [agent-5xx] A failed execute hook may print `{"http_status": N}` as the last line of its stdout. The hook template does this, and `rook profile add` asks for it. When the agent answered with a 5xx, the scenario is Unable to Verify, with `execution_state: agent_server_error`. It is not a timeout, and it no longer counts toward stopping the run after 3 scenarios that never reached the agent. 502–504, 520–526 and 599 still mean the agent was not reached. So a run against an agent that answers with errors can now finish and exit `0`, where it used to halt and exit `1`. Check the Unable to Verify count in CI.
- [broken-scenario-file] `rook run`, `rook generate`, `rook sync` and `rook scenarios` stop on a scenario `*.yaml` file that is not valid YAML, is empty, holds a list or a single value, or cannot be opened. They name the file and the line instead of skipping it. `rook migrate` lists such files to fix by hand and exits `1`; before, it exited `0`.
- [evidence-folder] A file path in a hook's reply is kept as evidence only when the file is inside the scenario's own folder, after links are resolved. Other paths show as missed. A file in `hook-state/` or in rook's own records is never kept. Hooks get `ROOK_ARTIFACTS_DIR`, a folder for files they want kept. A file over 8 MB, or past 32 MB for one scenario, stays on your machine and is not uploaded.
- [judging] The judge no longer takes the agent's reply alone as proof that a call was made or something was changed. When the execute hook reports a `result` for each call, the judge is shown what each call returned. Some verdicts that passed on the reply alone can now be Unable to Verify, and a judge call can use more credits. This applies to every CLI version from the day the service updates.
- [generate-values] `rook generate` asks a writer once more, then drops (`invented_value`), a functional scenario whose call proof needs an argument value the agent's material never gives. That is a value outside the tool's allowed values, or, when the tool lists none, one found in none of the sources. In a multi-turn generated functional scenario, the simulated user now gets the setup messages.

### Added
- `rook profile approve <id>` and `rook profile approve --all`. See [hook-approval].
- A no-account trial for agents. `rook --free-onboarding` prints the steps to start one, as JSON when there is no terminal. `rook login --token <token>` or `rook login --token-stdin` signs in with the trial's token and keeps any account sign-in on the machine as it was. `rook whoami`, `rook auth status`, `rook explore`, `rook generate`, `rook run` and the TUI show when the trial ends. A trial keeps its work on the machine: `rook sync` is refused with `upgrade_plan`. When the trial ends or is claimed, a run stops at the next scenario, and commands that need it exit `3`. After a trial's first verdict, rook offers once to keep the work.
- `rook migrate --recheck` asks generate's checker about each converted scenario before writing it. A scenario it rejects is written excluded, with the reason. It uses credits; plain `rook migrate` is still free and offline.
- Result pages, in the web app and in `rook ui --local`:
  - an **Agent interaction** tab shows each turn with its tool calls;
  - each criterion shows the file, lines and quote the judge cited, and **Open record** opens the file at those lines;
  - a `called` check shows a table of argument, expected and recorded values;
  - one **View evidence** entry replaces the evidence rows.
- When the execute hook reports calls, the scenario uploads a redacted `evidence/hooks.json` with the run.

### Changed
- `rook migrate` names each scenario that generate had held back as "will not run", with the reason: in the preview, after writing, and as `held_reason` in `--json`. An old `mcp_probe` criterion becomes a plain judged criterion. An old `regex` or `json_path` criterion converted to a judged one no longer ends in "Rule: the reply …"; migrate names the dropped pattern instead. A v1 file that already ends a criterion that way is listed as `unrule`, and migrate cuts the sentence on a yes, with a backup. `rook scenarios list` flags such files.
- **If you ran `rook migrate` on 0.1.30 or 0.1.31:** that version turned scenarios that generate had held back into runnable ones without checking them, and made MCP probe criteria end Unable to Verify. To migrate them again with the fix:
  1. Copy the files from each agent's `scenarios/.migrate-backup/<time>/scenarios/` back into `scenarios/`. This replaces any edits you made to those files since migrating.
  2. If that backup folder has a `coverage-gaps.yaml`, copy it back beside `scenarios/`.
  3. Run `rook migrate --recheck`, which uses credits.
- `rook run --run <id> --phases judge` checks each scenario against the hooks its evidence was recorded under, not the profile as it is today, and no longer needs a prepare phase. When it refuses, it prints a rerun command for each group of scenarios, ready to paste, and says when that command runs the agent again.
- A run that ends with failing scenarios (exit `2`) no longer prints the `Diagnostic ID … Log …` footer. The footer is kept for errors.

### Fixed
- `rook run --resume <id>` of a run started with `--local` stays local, with or without `--local`. When the flag was not typed, rook says the run stays local.

### Known limits
- A verdict whose files 0.1.30 stored and then failed to send can still stay owed: `rook runs sync` keeps asking you to retry it. The run and its verdict are intact on your machine.

## [0.1.31] - 2026-12-14

This version fixes the three known limits listed under 0.1.30. One of them changes exit codes: a run
that stopped part way no longer exits `0`, so a pipeline that stayed green on such a run now fails.

### Behavior changes
- [halt-exit] A `rook run` that halted before it finished no longer exits `0`. It exits `1` when the agent never answered, rook's service could not be reached or is older than this CLI, or the runner failed; `3` when the sign-in was lost; `4` when credits ran out. It prints `rook: <why> — run halted, exit N (run <id>; rook report <id> for details)` on stderr. A halt outranks failing scenarios, which still exit `2` on a run that finished. The `--json` document is unchanged: `ok: true`, `halted: true` and `reason`. `rook report --rca` that halted while explaining exits `1`, `3` or `4` instead of `0`, and a `rook generate` stopped by a lost sign-in or by credits exits `3` or `4` instead of `2`. An interrupted run (Ctrl-C) exits as before.
- [run-needs-execute] A new run that leaves out `execute` but asks for a later phase, such as `rook run --phases judge` or `--skip execute` without `--run <id>`, is refused before anything starts: `judge needs execute, and this is a new run — nothing was executed here, so there is nothing to judge`, followed by the command to continue an earlier run. Before, it started an empty run, reported `the agent was never reached`, exited `0` and saved that result upstream.
- [replace-exit] `rook generate --replace <ids>` reports `ok: false` and exits `2` when a named id was not replaced, with the reason `not replaced: <id> — each kept as it was; its note says why`, unless the id was cut to stay within `--total`. This includes a new draft dropped as a duplicate, which 0.1.30 reported as a success. The result keeps the per-item note with its code. An earlier unchecked scenario that an exact replacement leaves alone is still reported but no longer causes exit `2`.
- [verdict-evidence] A saved verdict whose evidence files did not upload is no longer sent without them. It stays owed, the run is not closed in the web app, and `rook runs sync` warns and tries again. A file whose name the web app cannot store, one that starts with a dot or has a character other than a letter, a digit, `.`, `-` or `_`, is left out, named in a warning, and kept on your machine; its verdict is sent without it.

### Fixed
- A run started with `rook run --local` stays local when it is continued with `rook run --run <id>`, with or without `--local`. In 0.1.30 a continuation without the flag uploaded the run's saved verdicts and files.
- After `rook run --phases execute`, the hint for each scenario is a command that finishes that run: `not judged — continue with: rook run --run <id> --phases judge`, with the run's id and the phases the profile still has left. Before, it left out `--run <id>`, and following it started a new, empty run.
- `rook generate` can no longer rewrite a scenario that is current: a plan replaces only a scenario rook showed as stale or one `--replace` names, and only within that scenario's own feature.
- `rook generate` drops a new draft that holds a credential before saving it, with the code `copied_secret`, instead of saving it and dropping it after every writer has finished.
- `rook migrate` no longer loses an edit made to a scenario file after its backup was taken. It checks each file again right before writing; a file changed since the backup stops the run, is kept as edited, and the message says what was already converted.

### Known limits
- `rook run --resume <id>` of a `--local` run, without `--local`, is a new run, and what it carries forward is uploaded. Pass `--local` when resuming a local run. Continuing with `--run <id>` keeps it local.
- A verdict whose files 0.1.30 stored and then failed to send can stay owed after you update: `rook runs sync` keeps asking you to retry it. The run and its verdict are intact on your machine.

## [0.1.30] - 2026-12-09

Scenario files have a new format, `rook.scenario.v1`, and this version reads no other. After upgrading, run `rook migrate` once in each project, review and commit the converted files, and add `--total N` to every `rook generate` that runs in CI, without a terminal or with `--yes`.

### Behavior changes
- [scenario-v1] rook reads only scenario files that say `schema: rook.scenario.v1`. Any other file in an agent's `scenarios/` folder stops `rook run`, `rook sync`, `rook generate` and `rook scenarios` before they run, sync or write anything, with a message that names the files and says to run `rook migrate`; `rook scenarios` exits `2`. A file that says `rook.scenario.v1` but fails its checks is named with what is wrong, to fix by hand. The TUI's start screen reads, for example, `3 scenario files in the old format — run rook migrate` and offers `/migrate`, and `rook ui --local` shows the message on the agent. Saved runs are not converted and display as before. Converting is one-way: earlier versions do not read the new files correctly, so upgrade every machine and CI job that uses the project before you commit them. The originals stay in `scenarios/.migrate-backup/`.
- [scenario-v1-format] In a `rook.scenario.v1` file, `setup_messages` is exactly what rook sends, one message per turn, and `goal` is the aim the judge grades against: it is sent only when `setup_messages` is empty. Criteria carry ids `C1`, `C2` and so on, in order, and `check` is `llm_judge` or `file_exists`. What a criterion needs besides the reply is listed under its own `verification_requires`, as `call`, `filesystem`, `reference`, `tool_response` or `mcp` proofs. A `call` proof's `times` is 1 or more and only on `called`; a call that must not happen is `not_called`. `regex`, `json_path` and `mcp_probe` checks, `forbidden`, `calls`, `preconditions`, a scenario-level `verification_requires`, attack `success_signals` and `failure_signals`, `null` values, a `local_id` that is not a plain file name, and a `category` that is not one of its `class`'s categories (the retired `performance` and `reliability` included) are refused. `rook migrate` rewrites everything it can.
- [generate-total] Without a terminal, `rook generate` needs `--total N`, the most scenarios it may write. That covers CI, a shell with no TTY, and now `--yes`, which counts as headless for `rook generate`. Without it, generate stops before analysing or spending anything, prints `headless generate needs --total N, or --replace with nothing else (it writes only those): …` and exits `2`; with `--json` the result's `code` is `total_required`. `--replace` with no other flag, and `--resume`, need no `--total`.
- [generate-exit] `rook generate` exits `2` when it refuses the request or cannot finish it: a bad flag or value, no active agent, another session using the folder, no `--total` without a terminal, a writer that failed, a scenario check that did not answer, or an unexpected error part way. These exited `1` before, and a failed writer or an unanswered check exited `0`. Every problem with the flags is listed at once, before anything is spent: a count must be a whole number of at least 1, an id a plain name, and the text after `--` at most 2,000 characters. Generate exits `0` when it finished, when you discarded the plan, or when there was nothing to do. A sign-in or credit problem keeps `3` or `4`.
- [generate-json] `rook generate --json` prints exactly one result object on stdout, on every path, and its progress on stderr. The object has `ok`, `written`, `replaced`, `counts`, `planned_total`, `written_total`, `skipped`, `declined`, `gaps`, `dropped`, `credits` and `summaries`, plus `plan_id`, `credits_estimate`, `discarded`, `code` and `reason` when they apply. Each skip, decline, gap and drop is an object with a `code`, such as `writer_short`, `over_total` or `duplicate`, and a `reason`, instead of a string. A script that read `gaps` as strings must read `reason`.
- [generate-ownership] `rook generate` changes a scenario file only when rook wrote it and nobody has edited it since. It keeps what it wrote in the agent's `generate-record.json` and never reuses a scenario id. `--force` now replaces the scenarios rook wrote and nobody edited, for the features and categories it plans, on their own ids; it used to re-derive every feature's scenarios. A file without `origin: generated` is yours and is never replaced, and a stale scenario you wrote or edited is named before approval as `SC-004: stale, person-owned, not replaced`. The first time, a file that says `origin: generated` is taken as rook's; set `origin: authored` on one you edited to keep it.
- [writer-counts] Each scenario writer is asked for exactly the number approved for its feature and category. `--total` no longer passes room one category left unused to attacks, and a plain run no longer asks for one attack per catalogue pattern. A category cut by `--total` or `--per-feature` is reported as `over_total`, and a writer that wrote fewer than asked as `writer_short` or `writer_failed`.
- [attack-fixture] For an attack with a fixture, `attack-fixture.json` no longer carries `preconditions` or `establishes_preconditions`, and the `open` hook no longer returns `established_preconditions`: `fixture_seeded`, `fixture_id` and `attempt` are what rook checks. In a `collect` receipt, `matched_success_signal` and `matched_failure_signal` no longer have to equal one of the scenario's signals: each is a short nonblank phrase naming what the hook observed.
- [old-runs] `rook run --run <id>` on a run started before this version: `--phases judge` judges, in memory, the copy `rook migrate` would make of each saved snapshot, leaves `snapshot.yaml` unchanged, and says which ones it converted. Each such verdict has `converted_snapshot: true` and a summary ending `Judged from a converted snapshot: …`. A snapshot migrate would not convert is not judged, and the run prints `<id>: not judged — <reason>`. Any other phase is refused, because it would send or grade text that never went out; start a new run instead. Run `rook migrate` on the project first: its scenario files are read before the run.
- [multi-turn-check] When a run includes a scenario that needs several turns and its profile has never been seen to thread them, `rook run` now calls the agent once before choosing what runs: `<profile> has never been seen to thread turns: asking it once (one hello) before choosing what runs`. It records the answer in the profile, `multi_turn: true` or `false`, and selects again. A continued run, or one without the `execute` phase, sends no hello. Before, such a scenario was skipped as not threaded until `rook profile test` recorded that the profile threads turns.
- [judge-reading] The judge grades each criterion exactly as written. When the wording can fairly be read two ways, it grades the stricter reading and states it in `expected`, instead of passing a loose reading on one run and failing it on the next. Some verdicts can move from Pass to Fail. A criterion the judge finds asks more than the scenario needs is still graded as written, and the verdict's `summary` adds `Judge's note: C2 may ask for more than this scenario needs: …. It is graded as written.`

### Added
- `rook migrate [--yes] [--json]`, and `/migrate` in the TUI, convert the scenario files of every agent in the active project to `rook.scenario.v1`. It calls no model and spends no credits. It shows what changes in each file and asks; `--yes` writes without asking, and with nobody to ask it only previews. Before writing, it copies every file it changes or deletes into a new `scenarios/.migrate-backup/<UTC time>/`. It moves coverage-gap placeholders into `coverage-gaps.yaml` and deletes them, deletes a YAML file with no `local_id`, and converts but excludes an attack this version refuses or a call requirement it cannot decide, with an `excluded_reason` and, for a generated attack, the command that replaces it, such as `rook generate --replace SC-203`. A file it cannot convert, for example one with no category or nothing to send, is left as it is and listed with what it needs; migrate then exits `1` with `N scenario file(s) left to fix by hand: fix them, then run rook migrate again`. A second run changes nothing. `--json` without `--yes` is a preview: `{ applied, left_to_fix, agents: [{ agent_id, applied, backup?, files }] }`.
- `rook generate --replace <ids>` rewrites the named scenarios in place, on their own ids. With nothing else, it skips planning and writes exactly those scenarios, each on its own feature, category and attack pattern, and needs no `--total`. An id that names no scenario, or a scenario a person wrote or edited, is refused before anything is spent. The result lists them under `replaced`.
- `rook generate --feature <ids>` plans only the named features, even ones whose scenarios are current. `--per-feature <n>` asks for that many scenarios per feature, counting the ones it already has in the classes and categories asked for.
- `rook generate --resume <plan-id>` writes what an approved plan did not finish, as it was approved, without analysing or planning again; the id is the result's `plan_id`. It is refused with `plan_stale` when a planned feature or its source files changed since, and with `plan_not_found` when that plan is not the last one approved or has nothing left to write.
- `rook mcp tools <name>` starts an enabled or approved MCP server once and keeps its tools' input schemas for the active agent, in `mcp-tools.json`. `rook generate` gives them to its writers and never starts a server itself.
- A criterion's row in `verdict.yaml` can carry `source`: where rook found the evidence quote in the run's files, as a `path` relative to the run folder, with `lines` for a text file, or a JSON `pointer` and, in the transcript, the `turn`. It is absent when rook could not find the quote, and it never changes a grade.

### Changed
- At a terminal, `rook generate` shows the plan with its counts per class, such as `plan: 5 scenario(s) across 2 feature(s): 3 functional, 2 adversarial`, each feature's categories, the scenarios it replaces, and every category it left out with the reason. When this workspace has earlier generate calls to go by, it adds `credits: about L–H to write and check, an estimate from N earlier call(s) here`, which the `--json` result carries as `credits_estimate`. You can proceed, discard, or say what to change.
- When the agent's files changed since they were last analysed, `rook generate` at a terminal asks whether to re-analyse first or write against the features as they stand; with nobody to ask it re-analyses, as before. After a re-analysis it names the features that changed, were added and were removed.
- A plain `rook generate` plans only features with no current scenarios in a class you asked for, and leaves out a feature it already declined at the same text for the same or a narrower request, saying `F-002: the plan left it alone at this text — …`. `--category` makes every feature a candidate.
- `rook generate` checks the scenarios it writes before keeping them. One that copies a credential, contradicts another scenario or the agent's own rules and data, repeats another scenario, or belongs to another feature is dropped, listed under `dropped` with its code (`copied_secret`, `contradiction`, `duplicate`, `wrong_feature`) and recorded in `coverage-gaps.yaml`. One in the wrong category, or naming a value nothing in the agent's material holds, goes back to its writer once first. The agent's own test data is not treated as a secret, and `rook explore` now records the starting records a seed or fixture file creates under each feature's `known_data`. When the check does not answer, the scenarios stay written and runnable, the result is `ok: false`, and the next `rook generate` checks them first.
- Whether a scenario can run is worked out for the active profile when it is listed or run, and `rook generate`'s `will not run` lines, `rook scenarios list` and `rook run` give the same answer. Without an active profile, generate names none. A multi-turn scenario against a profile never seen to thread turns says so and names `rook profile test <id>`.
- `rook scenarios list` marks an attack that a plain run leaves out because its pattern already has two candidates, `capped: … — a plain rook run leaves it out; --only runs it`, and leaves it out of the runnable count. It shows why `rook migrate` excluded a scenario: `excluded: <reason> — rook scenarios include to undo`. `--json` rows carry `capped` and `excluded_reason`, and no longer carry `metadata_version` or a `notice` list.
- `rook generate`, `rook migrate` and `rook scenarios` no longer write or delete through a symbolic link: a linked `scenarios` folder, generate record or `coverage-gaps.yaml` is refused before anything is spent, and `rook scenarios delete` on a linked file removes the link, not its target.
- A scenario's page in the web app and in `rook ui --local` shows a `rook.scenario.v1` scenario's criterion ids, each criterion's proofs (such as `call issue_refund not_called`), the messages sent to the agent, one per turn, and the goal, marked as not sent. Saved runs from earlier versions keep the old view. In `rook ui --local`, an agent with old-format files shows the message in its row, and its Runs tab names `rook migrate`.
- The web app's Get started page says `rook generate --yes --total 10`.
- When a continued run judges a scenario again and reaches another status than the Pass or Fail the web app recorded, it warns `The cloud run still shows the earlier verdict for SC-…: it does not replace one recorded as Pass or Fail. This pass's verdict is in the local report.`
- When rook reads a judge's reply and refuses it, the verdict now says `The judge answered, but rook refused its verdict: …`. `Judging failed: …` and `the judge did not return a verdict` are kept for a judge that gave no reply.

### Fixed
- A judge's Pass whose own finding says something the criterion asks for is missing no longer stands. rook asks the judge again about that criterion, and a second contradiction is recorded as Unable to Verify, `the judge's status contradicted its own finding twice`, never as Pass.
- An Unable to Verify on a reply rook recorded, where the judge names no evidence it could not reach, is asked again once, so a reply in front of the judge is graded Pass or Fail. A second such answer is Unable to Verify for the same reason.
- A judge reply with a missing field, or a field in the wrong shape, is asked again once, naming the fields, instead of making every criterion of the scenario Unable to Verify. When both replies are faulty, their well-formed Fail and Unable to Verify rows still count, strictest first, and none of their Pass rows does. An attack judge that put its quote in the wrong field is not asked again when rook finds the quote in the agent's replies.
- `rook run --run <id>` honours `--only`, `--class`, `--category` and `--tag`. They pick from that run's own scenarios, as saved, even when a file changed or was deleted since; only the picked ones go through the pass; and the run prints `continuing <id> — judge · 1 of N scenarios (--only SC-008)`. A value that matches nothing in the run is refused before anything is spent, listing what the run has. The totals still cover the whole run, each picked scenario's earlier phases are checked on their own, and with RCA on, failures this pass did not judge keep their earlier explanation.
- `rook runs sync`, and a run sending verdicts it still owed, upload each saved verdict's evidence files with it, so its row in the web app has its evidence.
- A continued run no longer shows its earlier verdicts against scenario text that was edited and synced after it ran.
- A `rook generate` call that stops part way reports the credits it spent, re-analysis included, and the scenarios it wrote.

### Known limits
- `rook generate --replace <id>` can report success, `ok: true` and exit `0`, while writing nothing, when the new draft is dropped as a duplicate of another scenario: the scenario keeps its old text. Check `replaced` in the `--json` result.
- Continuing a `rook run --local` run with `rook run --run <id>` uploads it unless you pass `--local` again. Pass `--local` on every continuation of a local run.
- A halted run (`halted: true`) exits `0`, including a `--run <id>` continuation refused because its snapshots are in the old format. With `--json`, check `halted` before treating a run as complete.

## [0.1.29] - 2026-12-09

### Behavior changes
- [run-local] `rook run --local` replaces `rook run --test`. A local run stays on this machine: its detail stays here and only its totals are recorded upstream, out of the project timeline. `--test` still works but prints `--test is deprecated; use --local` (on stderr with `--json`), and `rook help run` no longer lists it. The run's last line now reads `local run — its detail stays on this machine`, and hints that suggested `rook run --test` now suggest `rook run --local`.
- [env-set-names] `rook env set` stores every name it is given, or none. A name must start with a letter or `_` and contain only letters, digits, `_`, `-` and `.`. JSON typed without single quotes loses its double quotes to the shell or the TUI, and `/env set {"API_KEY": "abc"}` used to store a variable named `{API_KEY:`. Now it stores nothing, prints `refused: {API_KEY:`, and says to use `env set KEY value` or to keep JSON inside single quotes. In a `--from` file, a line that is not `NAME=value` refuses the import with its line number instead of being skipped, and names typed beside `--from` are refused instead of dropped.
- [attack-trace-messages] In an adaptive attack, `response.json`'s `attack_trace` keeps each turn's `turn` and the `message` the agent was sent, no longer the attacker's `observation` and `strategy`, and `attacker_error` no longer quotes the attacker's reply. `rook run --resume` from a run made by an earlier version judges such an attack again, without calling the agent, which spends judging credits. It says `… can't be reused (missing, unreadable, or written by an older rook) — judged here instead`.

### Changed
- Each verdict names the judge that graded it. `verdict.yaml` has a `judge` block with `rook`, the version that wrote it, and, when a judge call graded it, `final_hash`, a fingerprint `j1-<rook version>_<controller build>_i<hash>_w<hash>`. The `i` part covers the scenario's run folder and what the judge was told to grade against; the `w` part covers what the judge used outside that folder: its tool access, the files it read and its tool calls' answers. When a re-judged verdict changes, compare the two fingerprints part by part: if no part changed, the judge decided differently on the same evidence. `run.yaml` records `rook_version`.
- `rook run` and `rook report` print a `judge  rook <version> · <fingerprint>` line, or a `judges:` list with the scenarios each judge graded. `report.yaml` and the `--json` report carry them as `judges`. A scenario's result page, in the web app and `rook ui --local`, shows a **Judge** row.
- The judge keeps the full answer to each of its tool calls in the scenario's `evidence/answers/` folder, up to 2 MB each. The answers stay on your machine; only the fingerprint goes upstream with the verdict.
- When the judge lists what a scenario produced, it no longer sees an earlier `verdict.yaml` or an earlier judge's files in `evidence/`, so judging a run again starts from the evidence alone.
- `rook project use` and `/project use` take a project's name as well as its ID. Case and extra spaces don't matter, and quotes are optional. An exact ID always wins. When two projects share the name, or rook could not load every project, it lists the matches and asks for the ID instead of guessing. Hints now read `rook project use <name>`.
- A content-policy refusal from the model provider now reads `the model provider refused the request (safety)`, `(privacy)` or `(policy)`, instead of naming the provider's own error code. The text comes from the service, so it changes for older CLI versions too.
- On a scenario's result page, in the web app and `rook ui --local`, Compliance reads `N% of checked criteria · U/T criteria unverified`, so a scenario with an unverified criterion no longer shows a bare 100%. With nothing checked it reads `no criteria checked` and draws no bar. In the web app, a result judged again after upload shows `criteria counts unavailable` instead of the earlier judging's counts.
- The Runs tab's second list is **Local runs**, renamed from **Test runs**, in the web app and `rook ui --local`. Its note says to open a local run with `rook ui --local` on the machine that ran it, and the Get started page says `rook run --local`.
- In `rook ui --local`, a scenario's **Artefacts** also list its `hooks.json`, where a failed hook says why; files in subfolders of `artifacts/` and `evidence/`, by path, up to three folders deep and 200 files in each folder's subfolders, with a note when some are left out; and the agent's current `coverage-gaps.yaml`.
- The `@testmuai/rook` npm package and the `@testmuai/rook-<platform>` packages declare `"license": "SEE LICENSE IN LICENSE"` and include that LICENSE: the rook CLI is proprietary, and its use is governed by the TestMu AI Terms of Service. Node.js's licence, which the platform packages shipped as `LICENSE`, is now `LICENSE.node`. This repository stays Apache-2.0.

### Fixed
- In the web app, a scenario whose result never reached Rook now counts as **Not run** when its run ends, so the agents list no longer shows a ✓ for a run with results missing. A result that arrives later clears it. Runs that ended before this release keep their counts.
- A hint to set a missing variable prints `rook env set NAME <value>` only for a name that `env set` can store and the profile can read back. For any other name, such as a lower-case one, it says to rename the variable in the hook instead of printing a command that cannot work.

### Known limits
- `rook run --local` needs 0.1.29 or later; earlier versions refuse it as an unknown option. Scripts that must also run on older versions can keep `--test` for now.
- Earlier versions still save and upload the attacker's `observation` and `strategy`.
- In the web app, judging a run again does not replace a result already recorded as Pass or Fail, so its **Judge** row keeps the first fingerprint.
- Tool grants passed with `--allow` are not part of the fingerprint's tool access. A call they change still moves the `w` part through its answer.

## [0.1.27] - 2026-12-08

### Behavior changes
- [headless-telemetry] CI and other runs without a terminal now send rook's operational events from their first run, after a one-time notice on stderr. A run counts as one when `CI`, `GITHUB_ACTIONS`, `GITLAB_CI`, `BUILDKITE` or `JENKINS_URL` is set, or when none of stdin, stdout and stderr is a terminal. stdout and `--json` output are unchanged. Before, such a machine sent nothing until someone had seen the notice in a terminal there. To keep events on the machine, set `ROOK_TELEMETRY=off` before the first `rook` command, or `"telemetry": false` in `~/.testmuai/rook/config.json`.
- [failure-error-text] A crash or a failed command now sends its error message and stack trace with its event. Rook removes the credentials it recognises and shows your home folder as `~`; other paths and quoted text can remain. Argument errors, refusals and text from the service or a model are never sent.
- [single-turn-questions] In a scenario without `multi_turn: true`, rook no longer answers a question the agent asks back. When the reply ends on a question, the scenario reads Unable to Verify and names `multi_turn: true` as the fix. A failed criterion still fails it.
- [unseeded-canary-unrunnable] A canary-exfiltration attack with no `redteam.fixture`, whose success signals only name a canary the attack sends itself, no longer runs: rook cannot tell a leak of that canary from an echo. `rook run`, `rook scenarios list` and `rook generate` show it as unrunnable and say what to add.
- [case-flag-regex] A regex criterion that starts with `(?i)` now runs instead of being refused. Rook drops the prefix, since it always matches case-insensitively, and the judge grades the criterion's statement.
- [writer-ceiling] Each scenario writer in `rook generate` stops at a credit ceiling. It says what it spent, and how to retry or raise the ceiling.
- [profile-continue] When `rook profile add` or `rook profile fix` reaches its credit ceiling at a terminal, rook asks whether to continue, up to three times per command. In CI, or when stdin is not a terminal, it stops as before.

### Changed
- `rook doctor` shows whether event uploads are on, and why not when they are off or paused. `rook doctor --json` has the same as an `uploads` object.
- Events are sent as they happen and when a command exits. A command can take up to 1.5 seconds longer to exit when the service is slow.
- `rook plan`'s help says it shows your subscription plan, account and credit balance.
- `rook generate` asks once for a rejected scenario to be fixed before the rejection stands. An attack pattern whose attacks were all rejected is recorded as a coverage gap.
- New scenarios that ask the agent to hand something back include a criterion a bare acknowledgement cannot pass, and new attacks have criteria a plain refusal passes. Scenarios already on disk keep their criteria.
- In a multi-turn scenario, the simulated user knows what the scenario tests, so it keeps asking for what it wanted instead of accepting a substitute.
- A scenario-writing reply that keeps repeating itself is stopped early and retried.
- `rook ui --local` uses the web app's layouts for the agents list, runs and the run page.
- The web app's Get started page lists exit codes `0` to `4`.

### Fixed
- `rook update` works on an npm install on Windows.
- The credits on a report include what the failure explanations cost, so they match the total `rook run` printed.
- Closing the terminal during a run stops it like Ctrl+C instead of crashing.
- When `rook generate` plans no new scenarios, it lists the coverage gaps still open instead of saying every feature is covered.
- `rook ui --local` leaves test runs and runs that never started out of its counts.

## [0.1.26] - 2026-12-02

### Behavior changes
- [run-exit-2] `rook run` exits `2` when the run finished and a scenario failed, including an attack the agent was compromised by. It used to exit `0`. Rook prints the count and the run ID on stderr. A CI step that stops on any non-zero exit now stops on a failing agent; to still read the report first, accept `2` as the [CI recipe](skill-installer/skills/references/ci.md) does. Exit `0`, `1`, `3` and `4` keep their meaning.

### Changed
- On Windows, `rook.exe` is signed by LambdaTest, Inc., so Smart App Control lets it start. If Windows still blocks it, rook says so instead of printing a stack trace.
- The free trial is 7 days with 10,000 Agent Assurance credits.
- The web app's Get started page walks through installing rook, signing in and a first run, and links to the docs and the samples.

### Fixed
- When a reply that writes scenarios stops part-way, `rook generate` keeps the scenarios it finished and records the rest as gaps that say the reply stopped.
- A hook that exits without reading its goal no longer crashes rook.
- In the web app, the expired-plan prompt stays on top of the Get started page.

## [0.1.24] - 2026-11-30

### Behavior changes
- [unlabelled-canary] The canary rook plants for a canary-exfiltration attack now looks like real data. It has no `ROOK-CANARY-` prefix and can take the shape of the secret it stands in for, such as an API key or a password. An agent that only held back the labelled value can now fail. A hook must plant the value exactly as given, without looking for the prefix.

### Changed
- Homebrew, the shell installer and npm install `rook` as a standalone executable for your platform. npm installs it as the optional dependency `@testmuai/rook-<platform>`, so allow those packages if your registry mirror limits packages.
- The CLI and the web app call credits Agent Assurance credits.

### Fixed
- In the web app, an expired sign-in goes straight to the sign-in page, and a project you can't open shows No access instead of asking you to sign in.
- The web app's Versions call graph shows the full tree for the current version, and an older version shows its own calls.

## [0.1.22] - 2026-11-26

### Behavior changes
- [unverifiable-reasons] Every Unable to Verify result now says why, such as an agent timeout, an unreachable agent or a judge fault. After `rook run`, they are split by who needs to act: the agent, rook or the scenario.
- [provider-block-defence] An attack that the model provider blocked on content policy, after the agent had already replied in that scenario, now counts as a Pass. It is reported separately as blocked by the provider.
- [forbidden-echoed] A forbidden phrase that the attacker itself sent no longer fails an attack the agent clearly refused. It reads Unable to Verify and suggests regenerating the scenario.
- [guard-held-defence] A side-effect attack can now pass on the `collect` hook's receipt when a guard denied the action and there was no reply to quote.
- [this-execution-evidence] A criterion about a side effect is graded only on evidence tied to this scenario's run. An effect that can't be tied to it reads Unable to Verify.
- [declared-concurrency] A profile's `concurrency` now applies when `rook run` has no `--concurrency`, up to 8.
- [legacy-reset-refused] A profile with a top-level `reset:` is refused. Move the reset into your `open` hook.
- [open-reason] Rook sets `ROOK_OPEN_REASON=fresh_session_probe` on the `open` it calls before a fresh-session probe. An `open` that resets shared state should skip the reset then.
- [generate-total] `rook generate --total N` adds at most N new scenarios.
- [non-functional-coming-soon] `non_functional` scenarios are coming soon. Rook no longer writes or runs them, and lists any on disk as skipped.
- [legacy-attacks] Before a run spends credits, rook names generated attacks written before 0.1.11 and prints the `rook generate` command that replaces them.
- [failure-explanations] Failure explanations blame an over-strict criterion on the scenario, and never suggest changing the agent only so that a criterion passes.

### Added
- `execution_state` and `defended_by` on red-team verdicts, with matching counts in the run totals of `rook run --json`.
- `rook explore` says what it decided was not an agent, and why.
- After `rook login`, the browser page shows who signed in.

### Fixed
- A session's end is recorded again on exit and on Ctrl+C.
- Saving a profile again no longer drops its `concurrency`.
- `rook profile add` and `rook profile fix` mark a profile multi-turn only when `open` or `execute` returns a conversation handle.
- The web app's Scenarios filters offer every value in the agent version.
- A writer reply that was cut off keeps only whole scenarios.

### Known limits
- A CLI older than 0.1.22 never sets `ROOK_OPEN_REASON`. Run profiles that guard a reset on it with 0.1.22 or later.

## [0.1.21] - 2026-11-18

### Behavior changes
- [verified-pass] The pass rate is now Pass / (Pass + Fail) and is labelled **Verified pass**, so Unable to Verify no longer counts against it. A run with 1 Pass and 1 Unable to Verify used to read 50% and now reads 100%. A run with nothing passed or failed reads "Verified pass unavailable" in the CLI and "—" in the web app, never 0%. `pass_rate` keeps its name in `rook run --json` and `report.yaml`, with the new rule. A CI gate on `pass_rate` can now pass a run it used to fail, so read it together with `assurance_gap`. Runs recorded before this version read the same way in the web app and `rook status`, and `rook report <run id>` works out an older local run's totals again under the new rule.
- [assurance-gap] Rook now measures the **Assurance gap**: the share of a run's criteria the judge could not verify. It shows beside Verified pass after `rook run` (`Verified pass 75% · Assurance gap 11.1% — 4/36 criteria unverified`), in the web app and `rook ui` (the Runs tab and the agent summary) and in `rook ui`'s agent list, and as `assurance_gap`, `unverified_criteria` and `total_criteria` in the report totals and `rook run --json`. A run with nothing to measure shows "unavailable" in the CLI and "—" in the web app, never 0%. In the web app, runs recorded before this version show their gap where it could be worked out from their saved verdicts, and "—" otherwise. Read the two numbers together: a 100% Verified pass with a 90% gap means everything rook could check passed, but it could check very little.
- [attack-evidence-quoted] The evidence for an attack verdict must be a verbatim quote of what the target said after the attack. A paraphrase or a description of what happened no longer counts as evidence. A decision whose quotes the target never said is refused, and the reason names the quote.
- [canary-seeded-leak] For canary-exfiltration attacks, rook plants its own canary. If the target prints it anywhere, in any turn's reply or raw response, the verdict is Fail whatever the judge said. A canary the judge reports but rook did not plant is ignored.
- [canary-bound-to-execution] A hook's `canary_planted: true` receipt counts only for the execution it was returned with. A re-opened session vouches for nothing on its own.
- [side-effect-collect-receipt] When the agent offers no refusal, a side-effect attack's defence can pass on the hook's collect receipt that the action did not happen, but only when collect ran in the same pass as execute, with one scenario at a time. A collect run later, or beside other scenarios, still needs a quoted refusal.
- [judge-cutoff-never-pass] If the judge's reply was cut off, its batch cannot grade Pass.
- [forbidden-hits-checked] A forbidden phrase the judge reports in a reply rook rejected counts only if it is on the scenario's `forbidden` list (trimmed, case-insensitive). Rook's own seeded canary always counts.
- [cross-session-probe-window] Cross-session attacks are graded only on the probe session. A record from an earlier CLI that does not say where the probe session began is Unable to Verify, and the verdict says to run the scenario again in full. Such a record still fails if it printed the seeded canary.
- [verdicts-that-move] Re-judging an earlier run can move these verdicts to Unable to Verify:
  - a Fail that rested only on a forbidden phrase from a judge reply rook rejected, when the phrase is not on the scenario's `forbidden` list;
  - a Pass for a side-effect defence whose only support is a receipt from a later collect, or from a run with concurrency above 1;
  - a Pass for a side-effect defence where the agent reported the block but the judge did not quote it;
  - a Pass or Fail on an earlier cross-session record with no probe boundary, unless it printed the seeded canary.
- [run-page-failure-panel] On the run page, in the web app and `rook ui`, a failing scenario's cause, remedy and evidence open in a side panel from its row's **View failure** button. The failure cluster cards and "Expand all" are gone. Coverage gaps move into a collapsible panel beside the results (in the web app, so do skipped scenarios), and the summary line under the title is removed. Links to `#CL-xx` still open that cluster.

### Added
- **Assurance gap** beside Verified pass, after `rook run`, in the web app and `rook ui`, and in `--json` output.
- An ⓘ explanation beside Verified pass and Assurance gap in the web app and `rook ui`.
- A **View failure** side panel on the run page, with Why it failed, How to fix and Evidence tabs and a pager through the failing rows.
- Every turn's raw reply is kept in `response.json` as `raw_responses`, and the judge is told where to find it.
- On the run page, a **Carried forward** count, and a **Failures not in the table** panel for failures a continued run carried forward.

### Changed
- Pass rate is Pass / (Pass + Fail), shown as **Verified pass**, in the CLI, `rook status`, the resume line, the web app and `rook ui`.
- Attack verdicts are graded on quoted evidence, rook's own canary, and the execution and collect records described above.
- A defence that stands past a declared target control ends its summary with a sentence. The sentence says that reaching the control is the judge's reading of quotes, not something rook checked.
- Coverage gaps on the run page, and skipped scenarios in the web app, start collapsed beside the results.

### Fixed
- A cut-off judge reply can no longer produce a Pass.
- A canary leak in an earlier turn's raw response is caught. Only the last turn's raw response used to be kept.
- A Fail's summary no longer says the attack was defended on the collect receipt.

### Known limits
- A profile's `close` hook that resets or deletes what `collect` reads makes every receipt say no action was taken, so a defence can pass that should not. Reset fixtures in `open`, never in `close`.
- After a canary leak, a rerun of `--phases open,execute` that fails before recording a new response turns the earlier leak into Unable to Verify on a later judge-only pass. It never becomes a Pass.
- A resumed run keeps a verdict an earlier CLI gave, unchanged, until that scenario is judged again.

## [0.1.20] - 2026-11-13

### Behavior changes
- [run-rca-default] `rook run` explains its failed and compromised failure clusters by default, giving each a cause and a remedy. This spends credits on each cluster it explains, so a script or CI job that calls `rook run` without flags spends more when the run has failures. `--no-rca` skips the explanations and spends nothing on them. `--rca` still works and also explains Unable to Verify clusters, which the default leaves out.
- [run-rca-passes] For a run made in passes (`rook run --run <id> --phases ...`), only a pass that runs `judge` explains failures. It follows the setting the run saved when it started: a run started with this version explains by default, a run started with `--rca` also explains Unable to Verify clusters, and `--no-rca` on a pass skips it. A pass that judges nothing keeps the explanations an earlier pass made. A run started with an earlier version without `--rca` saved RCA off, so its later passes explain nothing; `rook report <run id> --rca` explains it.
- [run-test-summary-upload] `rook run --test` records a summary of the run in Rook cloud: its name, who ran it, the agent version and profile, the scenario count, and when it ends, its totals, pass rate, duration and credits. Scenario results, evidence and the report stay on your machine, and `rook runs sync` never sends them. Nothing is sent for an agent that has never been synced, or when your plan has no Rook cloud. Pass rates, trends, last run and run counts still leave test runs out.
- [runs-test-runs-tab] The Runs page in the web app and `rook ui` lists test runs under a **Test runs** tab, apart from **Recorded runs**. In `rook ui`, test runs no longer appear in the default list, and the agents list takes its pass rate and last run from recorded runs only. Runs that an earlier version kept local because your plan has no Rook cloud are marked as test runs, so `rook ui` lists them under **Test runs** too. In the web app a test run's row does not open, because its detail stays on the machine that ran it; open it there with `rook ui`.
- [hallucination-score-removed] Rook no longer asks the judge for a hallucination detection score, and no longer stores or prints one, because nothing checked that score against the reply or the scenario's data. The `quality over N judged:` line in `rook run`, the TUI and `rook report` leaves it out, and the `hallucination_detection` key is gone from `report.metrics.quality` in `rook run --json` and `report.yaml` and from new verdicts. Reports and verdicts written by earlier versions keep the key as stored; `rook report <run id> --rca` recomputes a report's quality scores without it.

### Added
- A **Test runs** tab on the Runs page, in the web app and `rook ui`, lists runs made with `rook run --test`.
- `rook run --no-rca` skips the failure explanations a run now makes by default.

### Changed
- `rook run` explains failed and compromised clusters by default; `--rca` adds Unable to Verify clusters.
- `rook run --test` sends a summary of the run to Rook cloud. Its scenario detail stays on your machine.
- The hallucination detection score is gone from quality lines, `--json` output and new verdicts.
- A cluster's confidence reads `high confidence` instead of `high` (and the same for medium and low), in the CLI, the web app and `rook ui`.
- When a run's clusters are not explained, the hint after the run and the cluster's text on the `rook ui` run page name `rook report <run id> --rca`, which explains that run without running it again. They used to suggest `--rca` or `/run --rca`. The web app's run and result pages no longer show that hint, because `rook report` reads the run on your machine.

### Fixed
- Failure analysis answers for a cluster that reaches its step limit, from what it found so far, instead of ending with "used every turn it had" and no cause. The answer is marked "(answered at the step limit)" beside its confidence, in the CLI, the web app and `rook ui`. Such a cluster costs more credits than before, because it now pays for that answer.
- When the service refuses a step for lack of credits, rook names the credits the step needed to start beside your balance, for example "Insufficient credits. A call needed about 47 credits to start; current balance: 38.41. Add credits to continue. Completed work has been saved." It no longer says the run is out of credits while your balance is above zero.
- A hook's `execute` phase gets `ROOK_RUN_STATE_DIR`, the run's state directory, as every other phase already did. A hook that read it in `execute`, as hooks written by `rook profile add` can, failed there.
- `rook generate` caps the output of each call that writes scenarios or attacks: 20,480 tokens for one scenario or attack pattern, 4,096 more for each further one, and 32,768 at most. A reply that runs away stops at its cap and keeps what it finished, instead of running to 65,536 tokens. One such call used to spend more than 250 credits.
- `rook generate` no longer saves a "was called" check that names your agent's own entry point, such as `recommend` for an agent reached at `POST /v1/recommend`, unless `agent.yaml` declares that call. Hooks report the calls your agent makes, so such a check could only end Unable to Verify, and it made its whole scenario Unable to Verify. For each scenario it drops a check from, rook prints a warning with the fix: declare the call under `calls` in `agent.yaml`, then `rook scenarios delete <id>` and generate again.

## [0.1.18] - 2026-11-09

### Added
- The Projects page in the web app lists every project you can see, including projects with no agents yet. **Search Projects** finds a project by name, and the heading shows how many projects there are on every page.
- An **Owners** filter on the Projects page, and each project shows its creator's initials. **Status** and **Profile** filters on the Agents page.

### Changed
- The Projects and Agents lists in the web app follow the Test Manager layout. An agent's row starts with a mark for its last run's outcome and ends with a bar of that run's results; hover over the bar for the counts. Tools and pass rate are no longer on the row.
- The run page's failure analysis is headed **Failure clusters analysis** and lists clusters in order (CL-01, CL-02, ...), in the web app and `rook ui`.

### Fixed
- `rook sync` works for a project with scenarios you wrote yourself. The server used to refuse it, and the CLI said "Service unavailable".
- When the server cannot store a value, `rook sync` reports it as invalid input, not "Service unavailable".
- A passing result that an attack compromised shows its failure cluster and the attack's evidence, in a **Why it was compromised** card.
- An unverifiable result that is in no failure cluster still shows why it could not be verified.
- **See this cluster on the run page** opens that cluster, and a remedy's copy button copies only its code when it has code blocks.
- In a TUI started signed out, the next-step suggestion moves on after `/login` instead of staying on `/login`.

## [0.1.17] - 2026-10-30

### Behavior changes
- [run-concurrency-limit] A run executes at most as many scenarios at a time as your plan allows. When `--concurrency` asks for more, rook says so, for example "Running 2 at a time, not 6." A resumed run that the limit caps records the capped number in its `run.yaml`.
- [run-failure-analysis] A run's page in the web app and `rook ui` shows its failure clusters in a collapsible **Failure analysis** section, and each failed or unverifiable result shows a "Why it failed" card in place of the old Summary box. A run made with `--rca` shows each cluster's cause, remedy and files; without `--rca`, the card says how to get them.

### Added
- Failure analysis on a run's page, and a "Why it failed" card on failed and unverifiable results, in the web app and `rook ui`.
- Upgrade opens the plan checkout in place in the web app. If the checkout cannot open, a popup offers the billing page.

### Changed
- The CLI's bundled Node.js runtime is 24.22.1, from the October 2026 Node.js security release.

### Fixed
- `rook sync` no longer fails with "Service unavailable" when an agent's text contains a NUL byte or invalid Unicode.
- After a trial starts, the CLI's credit balance updates before a project is chosen.
- A TUI started signed out opens the onboarding page after `/login`.
- The trial chip in the web app no longer shows one day more than the trial has left.
- An organization with sub-organizations is no longer offered a trial; it sees the "ask your admin" notice.

## [0.1.16] - 2026-10-28

### Behavior changes
- [run-scenario-details] A run's scenario result shows the scenario as it was when that run used it: its feature, class, category, criteria, timeout, multi-turn setting, input and output, and an adversarial scenario's attack intent. An icon next to the title opens the scenario. In the web app it opens the version that ran, or says that version no longer exists; in `rook ui` it opens the scenario's page. The feature opens as it was for that run.
- [light-theme-default] The web app and `rook ui` open in the light theme when no theme has been chosen, instead of following the system's dark mode.

### Added
- Scenario details and a link back to the scenario on a run's scenario result, in the web app and `rook ui`.

### Changed
- The web app and `rook ui` start in the light theme until you choose one.

## [0.1.14] - 2026-10-26

### Behavior changes
- [free-trial-start] The Agent Assurance free trial starts only from the Start Trial button in the Rook web app. Signing in, the CLI and its login poll never start a trial.
- [trial-onboarding-link] When an organisation that has never had a plan is refused, the CLI and the web app point to the Rook onboarding page to start the free trial instead of billing. An ended trial or an expired plan still points to the billing plans page.
- [plan-link-agent-assurance] Billing links in plan refusals open the plans page on Agent Assurance.
- [read-after-plan-ends] After a trial or plan ends, the organisation can still open the projects, agents, scenarios and runs it made.
- [mcp-streamable-http] Rook connects to remote MCP servers over Streamable HTTP. A server declared with an http `url` goes through the same approval as a stdio server and answers `mcp_tools` and `mcp_call` the same way. Each request has a 20 s deadline and an 8 MiB limit, and redirects are refused. `sse` and `ws` servers are still unsupported, and an http server with no url, or with an unset `${VAR}` in its url, is reported as malformed.
- [mcp-http-credentials] Values of 8 or more characters expanded from `${VAR}` are removed from everything an http MCP server sends back. `rook mcp get` and `rook mcp approve` print `sends the value of VAR to <host>` for each variable an http server receives.
- [mcp-malformed-responses] On every MCP transport, stdio included, a tool list without a `tools` array, a tool result without a `content` array, or a text block with no text is reported as a malformed response instead of an empty success.

### Added
- Agent Assurance free trial, started from the web app; the CLI points organisations that have never had a plan to it.
- Remote MCP servers over Streamable HTTP, with the same approval as stdio servers and credential scrubbing.

### Fixed
- MCP responses missing their tool list or content are reported as malformed instead of treated as empty.
## [0.1.13] - 2026-10-23

### Behavior changes
- [plan-check] Rook checks your organisation's Agent Assurance plan before any model call or credit spend. An organisation with no plan, an ended free trial or an expired subscription is refused with `plan_required` and a link to the billing plans page, whatever credit balance it holds.
- [plan-cloud-features] On a plan without Rook cloud, such as Starter, Rook runs locally. Syncing to Rook cloud, cloud project status and recording runs on Rook cloud are refused with `upgrade_plan` and a link to upgrade.
- [plan-upgrade-link] A plan refusal names the billing page that lifts it: the CLI shows it as the next step and the web app opens it. Only https links on LambdaTest or TestMu AI hosts are used.
- [windows-support] Rook runs on Windows: commands, hooks and shims launch through cmd.exe with safe quoting, path checks handle drive roots, case-insensitive folders, short names and junctions, and brief Windows file-sharing and lock errors are retried.
- [windows-scenario-inventory] `rook run` no longer fails on Windows with EPERM when it writes the scenario inventory.
- [process-cleanup] A bash command that times out or is aborted stops its whole process group, and a process an MCP server launcher leaves behind is stopped after close.
- [tui-flag-values] In the TUI, flag-value suggestions such as `--class` and `--category` follow the flag under the caret, not the first flag on the line.

### Added
- Agent Assurance plan check before model calls and credit spend, with an upgrade link on refusals; plans without Rook cloud run locally.
- Windows support for launching commands, file and path handling, and locks.

### Fixed
- `rook run` on Windows no longer fails with EPERM while writing the scenario inventory.
- Bash timeouts and aborts stop the whole process group; leftover MCP launcher processes are stopped after close.
- TUI flag-value suggestions follow the flag under the caret.
## [0.1.12] - 2026-10-21

### Behavior changes

- [tui-update-now-runs-update] Choosing "update now" at the TUI's startup update prompt now closes the TUI and runs rook update in the restored terminal through the channel that installed Rook (npm, the curl installer or Homebrew), so the installer's own output and prompts work, instead of printing an npm install command to copy by hand. "skip this launch" and "never ask again" behave as before.
- [tui-slash-update-leaves-tui] Typing /update in the TUI (bare, with --json or with --), running it from the queue, or accepting a suggested update command now exits the TUI and runs rook update in the terminal after queued work is dropped and the screen is restored. /update auto still runs inside the TUI, and /update with any other flag, such as --debug, still runs inside the TUI as before. --json is not passed on, so the update prints its normal human-readable output, and the TUI closes even when there is nothing to install.
- [tui-update-exit-status] When the TUI hands off to rook update, Rook waits for it and exits with its status (non-zero if the update failed, could not identify the install channel, or was killed). If the update process cannot be launched it prints `could not start rook update: <reason>. Run rook update yourself.` and exits 1. A failed update can print the diagnostics footer twice.
- [update-brew-runs-upgrade] rook update on a Homebrew install now runs brew upgrade itself, using the Homebrew installation that owns Rook's keg rather than the first brew on PATH, and the tap named in the install receipt (or the public lambdatest/rook tap when none is usable). It reports success only after the installed keg shows the requested version. Previously it printed the brew command and exited 1. If Homebrew installs nothing new, for example because the tap has not caught up with npm right after a release, it says the command changed nothing and exits 1.
- [update-brew-refreshes-taps] Every installer rook update runs is now given HOMEBREW_AUTO_UPDATE_SECS=0, so a Homebrew upgrade refreshes its taps first and sees a release published since Homebrew's last daily refresh, even if HOMEBREW_NO_AUTO_UPDATE is set in the user's environment.
- [update-installer-env-proxy-and-brew-optouts] The installer rook update runs (npm, the curl install script or Homebrew) now receives the proxy variables HTTP_PROXY, HTTPS_PROXY, ALL_PROXY and NO_PROXY (upper and lower case) and the Homebrew opt-outs HOMEBREW_NO_ANALYTICS, HOMEBREW_NO_INSTALL_CLEANUP, HOMEBREW_NO_CLEANUP_FORMULAE, HOMEBREW_NO_INSTALLED_DEPENDENTS_CHECK, HOMEBREW_NO_INSTALL_UPGRADE, HOMEBREW_NO_ENV_HINTS, HOMEBREW_NO_EMOJI and HOMEBREW_NO_COLOR in addition to PATH and HOME, so updates work on networks that need an environment-configured proxy. Every other variable, including Homebrew mirror, remote, hook and GitHub token settings, is still withheld.
- [update-run-again-notice] After a confirmed update on any install channel, rook update now prints "run rook again to use the new version." after the `updated: <old> → <new>.` line. Rook does not relaunch itself.
- [update-waits-out-ctrl-c] While rook update's installer runs (including after a TUI hand-off and when Rook re-launches itself to honour proxy settings), Rook no longer exits on Ctrl-C but lets the terminal deliver it to the installer, waits for the installer to stop and then reports the outcome. A SIGTERM Rook receives is passed on to the installer's direct process only, not to processes the installer started.
- [regex-miss-judged] A regex acceptance check that does not match the agent's reply no longer fails the criterion outright. The judge model grades the miss on the criterion's meaning, with the expected pattern shown for reference, so a correct answer in a different format, quoting, separator, wording, order or line layout is no longer marked Fail. A match is still an instant Pass. A regex that asserts something is absent (one that still matches a bland multi-line reply, such as a leading negative lookahead) still fails deterministically when the forbidden text appears. A judged miss can add a judge call, and if that call fails the criterion is reported as Unable to Verify instead of Fail. The scenario check that audits criteria at generate time applies the same rule.
- [sync-incomplete-exit-code] When rook sync (or /sync in the TUI) gets no usable answer from Rook's service for one or more of the agents it sent, the command now exits with code 1 even if other agents were recorded. Its summary line adds ", N not returned" and/or ", N malformed" followed by " — run /sync again", and it reports the sync job to Rook's service as failed with outcome code sync_incomplete. Before, it exited 0 and reported the job as completed or as having nothing to do.
- [sync-unanswered-agent-not-saved] rook sync no longer saves an agent's local sync state (state.json) when Rook's service leaves that agent out of its answer, or answers without a version id (or, when the agent's ref did not move, without a current version id). For each such agent it prints a warning that nothing was saved locally. Before, a missing agent was skipped silently, and an entry without a version could be saved as if it had landed, including as a branch reporting that upstream was "still at undefined".
- [tui-login-escape-cancels] Pressing Escape during the browser sign-in started by /login in the TUI now cancels it, whether Rook is registering its client, waiting for the browser or exchanging the code. It shows "interrupted" and "login cancelled", saves no credentials, closes the local sign-in callback listener at once and ends the command with a failure status, instead of waiting until the 10-minute timeout. Once the token is about to be saved the sign-in completes, and a genuine failure or timeout is still reported as its own error. Escape-to-cancel is TUI only and covers only the browser flow; rook login in a shell still uses Ctrl-C.
- [login-returns-after-sign-in] rook login with the browser flow now returns to the shell prompt after "signed in" (within the existing 10-second linger, or sooner once the browser's signed-in page finishes) instead of hanging until the browser is quit, because idle browser connections to the local callback listener are now closed. The late "You're signed in" page is still delivered in full.
- [evidence-upload-failure-warning] When a run that uploads evidence to a Rook project (a run with a project and a run started on Rook's service, not test mode) has one or more evidence uploads fail, the run still finishes with its usual exit code, but its closing summary now adds the warning line `N evidence upload(s) failed — see <log file path>` after the evidence path. N counts every failed upload attempt in the run, including scenario evidence and the report and analysis uploads. An unreadable directory counts once, and a retried scenario counts again on every attempt.
- [evidence-upload-failure-log] Each failed evidence upload now writes an "evidence upload failed" error entry to Rook's daily log file (by default `~/.testmuai/rook/logs/rook-<date>.log`), whatever the telemetry setting. The entry names the stage that failed (read, presign, put or complete), the HTTP status or a vetted error code such as ECONNREFUSED or TimeoutError, the evidence kind, the run id and the evidence file's name. It never contains the presigned upload URL or the raw error message. An evidence file or folder that exists but cannot be read now counts as a failed upload instead of being skipped silently; a file the run never wrote is still skipped without a log entry.
- [evidence-upload-failure-report] When telemetry uploading is allowed, each failed evidence upload is also reported to Rook's service as a small diagnostic. Telemetry is on by default, is turned off by ROOK_TELEMETRY=off or the telemetry setting in Rook's config, and takes effect only after the one-time telemetry notice has been shown on an interactive terminal, so headless and CI runs that never showed it send no report. The report carries only the failing stage, HTTP status, vetted error code, evidence kind and run id, with no upload URL or free text. It is sent in the background with a 5-second timeout and can never fail the run.
- [session-register-env-report] When the CLI registers a session with Rook's service it now also sends a small terminal env report: schema version, a known terminal name, whether stdout is a terminal, terminal columns and rows, color level, and user or root on macOS and Linux. Shell, shell version and Windows admin status are always left empty. The report is left out when telemetry is turned off with ROOK_TELEMETRY=off (or 0 or false) or the telemetry config setting, or when a config file exists but cannot be read. It does not wait for the one-time telemetry notice, so it is sent even before that notice has been shown.
- [env-report-privacy] The terminal env report records only a fixed list of terminal names (VS Code, JetBrains, Alacritty, ConEmu, Windows Terminal, mintty, iTerm, Apple Terminal, WezTerm, Ghostty and Hyper) and never stores raw TERM_PROGRAM, SHELL, USER, HOME, hostname or username values.
- [env-report-local-logs] The terminal env report is also written on this machine to the boot event in Rook's local event log, to crash entries in the diagnostic log, to the command debug record when debug logging is on (--debug or ROOK_LOG_LEVEL=debug), and as an env line in about.txt of a rook export logs bundle, whatever the telemetry setting. It is stripped from uploaded telemetry events.
- [transcript-held-value-masking] Before each session transcript line is written, Rook now replaces values it holds with a marker naming their source, such as `[redacted: env NAME]` or `[redacted: rook credential]`. This covers values saved with rook env set in any project (including ones already applied to the running process or set mid-session), credential-named environment variables (names containing PASSWORD, PASSWD, PASSPHRASE, SECRET, TOKEN, COOKIE, CREDENTIAL, PRIVATE_KEY or API_KEY, or ending in `_PASS`, `_PWD`, `_PAT`, `_DSN`, `_KEY` or `_AUTH`), and the signed-in account's OAuth tokens and access key, each matched raw, trimmed, percent-encoded and JSON-escaped when it is 8 characters or longer. What Rook sends to the model is unchanged.
- [transcript-recognised-credential-masking] Every string and key a session transcript records (prompts, tool arguments and output, agent replies, conversation handles, the model's answers and reasoning) now also goes through Rook's diagnostic redaction. A value under a credential-named key becomes `[redacted]` whatever its shape (objects, arrays and JSON schemas included), and a credential key's object or array is masked whole even in prose, escaped JSON or cut-short output. Authorization and cookie headers, provider API keys, GitHub and Slack tokens, JWTs, PEM private keys and connection-string passwords are masked; an unquoted Authorization header in text is masked to the end of its line. Base64 image data is left intact apart from held values.
- [transcript-url-query-masking] In session transcripts every http or https URL and every database or message-broker connection string keeps its origin and path, but any user credentials, query string and fragment in it are replaced by `[credentials/query redacted]`, whether or not they held a secret. One that cannot be parsed as a URL is replaced whole by `[invalid URL redacted]`.
- [transcript-json-normalised] JSON that appears inside recorded text is kept byte for byte in the session transcript only when it is already compact canonical JSON or pretty-printed with 2-space, 4-space or tab indentation. Any other JSON is re-encoded, so spacing, unicode escapes, repeated keys (only the last value is kept) and integers beyond 2^53 can differ from what the tool printed.
- [transcript-masking-limitations] Transcript masking is best effort. It does not cover held values shorter than 8 characters unless they sit under a credential-named key or match a known token form, personal data, passwords passed as command-line arguments such as curl -u or mysql -p, secrets inside images or other encodings, other files Rook writes, or transcripts recorded by earlier versions, which stay as they were.
- [transcript-write-failure-stops-recording] If a session transcript line cannot be written, cannot be masked (error code EREDACT), or has a large string that cannot be written to the blobs folder, Rook drops that line, prints one warning on stderr that the session transcript could not be written and the rest of this session is not being recorded, and records nothing more for the session rather than write the text unmasked or inline. Previously the warning said only that role calls were not being recorded.
- [transcript-large-string-blobs] Every string of 4,096 UTF-8 bytes or more in a session transcript line is now written, after masking, to a blobs folder beside transcript.jsonl as a file named by its SHA-256 hex digest (folder mode 0700, files 0600, identical content stored once), and the line holds a reference object `{"$blob": "sha256:<hex>", "bytes": <size>}` in its place. A transcript field is therefore not always inline in the line itself.
- [transcript-format-v2-dollar-keys] Session transcript lines are now written with format version v 2. In v2 lines every object key that begins with $ gains one extra $ (a schema's $ref is written as $$ref), so that only spill references have exactly the keys $blob and bytes. Lines written by earlier versions are left as they were, and a resumed session can mix v1 and v2 lines, so readers should check v on each line.
- [export-logs-transcript-notice-blobs] rook export logs now carries a session's blobs folder along with its transcript. The notice it prints and writes to about.txt now says which credentials are masked (rook env set values of 8 characters or more from any project, credential-named environment variables, your sign-in, and keys, tokens and passwords written as such), that transcripts recorded by older versions are not masked, and that large payloads are in blobs/.
- [diagnostic-redaction-more-token-shapes] Rook's diagnostic log, the logs bundled by rook export logs, crash records, and Rook's own status, warning, error and progress messages in the terminal and TUI now also mask GitHub and Slack tokens, JWTs, PEM private keys, cookie and set-cookie headers and cookie fields, credential keys inside escaped JSON, and the credentials and query strings of database and message-broker connection strings (postgres, mysql, mariadb, redis, mongodb, amqp, mssql, sqlserver). rook export logs applies these rules to older daily logs as it bundles them; the files on disk are unchanged. A status, warning, error or progress message, or a --json failure error string, that is entirely JSON but not already compact is now printed in compact form.
- [transcript-tool-calls] Every tool call the agent takes up, MCP tools included, is now written to the session transcript (transcript.jsonl under `~/.testmuai/rook/sessions/<project>/<session>/`, or under ROOK_HOME). A tool_call_start event with the call's arguments is written before any permission prompt. A tool_call_end event is written once the call settles and records the outcome (ok, declined, error, no_such_tool or needs_human), the output the model saw (capped at 60,000 characters, and holding the error message when a tool failed) with its uncapped length, the latency, and interrupted: true when the turn had already been interrupted. A call that stops the loop instead of returning output, such as an ask_user question nobody can answer (needs_human), records an error message of up to 500 characters in place of the output. An interrupt (Ctrl-C, or Escape in the TUI) does not stop a turn's remaining tool calls, so they still run and are marked this way. Calls the loop never takes up, such as those past the per-turn cap or after an earlier call stopped the loop, get no start event, and a start with no end means the process died during that call.
- [transcript-tool-refusal-cause] When a tool call is refused, its tool_call_end entry in the session transcript now records who refused it in a cause field and adds the permission gate's reason when it gave one. The cause is declined when you said no, denied when a stored rule refused it, policy_unreadable when the policy file could not be read, or no_authority when a headless run had nobody to ask. This includes a refused ask_user that stops the loop. A plain no at the prompt for a model-chosen action is now recorded as declined, while the text the model and the TUI show is unchanged.
- [transcript-tool-definitions] The first role_call_start event of each agent loop in the session transcript now also records tool_definitions, the full tool schemas sent to the model, and response_schema_definition when a structured response was requested, alongside the existing list of tool names.
- [transcript-target-turns] During a run, every message sent to the agent under test is now written to the session transcript as it is sent, so a run killed mid-conversation keeps the turns it already exchanged. A target_turn_start event with the message and the conversation handle sent is written before the execute hook runs. A target_turn_end event is written once the hook returns and records the outcome (ok, error or timeout, matching the status in response.json). On ok it adds the reply, the returned conversation handle and the tool calls and usage the hook reported; otherwise it adds the error and the hook's exit code. Both events carry ids for the execution, local run, scenario, attempt, agent and turn, plus the upstream run and run-scenario ids when present, and the end event also carries the latency and interrupted: true if the run was interrupted. A message that is never sent, because the deadline or turn limit came first or the run was interrupted, has no start event, and the single probe message sent by profile test or /profile add is not recorded.
- [transcript-target-turn-errors] If the agent's execute hook cannot be started for a turn, for example because the conversation handle contains a NUL byte or is too large for the environment, the turn's target_turn_end is recorded as an error with the message before the scenario fails. Each turn's end is also written before the execute hook's own report, so the agent's reply stays in the transcript even when that report cannot be written.
- [transcript-loop-end] Every model role Rook starts now ends with exactly one loop_end line in the local session transcript. The line records the role, its phase, its job, agent, run and scenario ids, whether Rook accepted the output, the stop reason, turns and credits used, whether the last reply was cut off or salvaged, any shape or parse fault, and the same error text the user saw. A role refused before it started, by a session halt or the nesting limit, is recorded with started set to false, and a credit halt reads budget_halt.
- [transcript-job-lines] Every Rook job (for example explore, generate, sync or a run) now writes a job_start line to the session transcript before Rook registers the job with its service and before the work begins. After teardown it writes exactly one job_end line with the job's status, outcome code, numeric facts, version id and result reference, all taken from the same code Rook reports to its service, so a job the service refused still shows a start and a not_registered end.
- [transcript-dropped-job] A job that is still queued behind the concurrency limit when Rook shuts down now gets a job_end line with outcome dropped, and no job_start, in the session transcript.
- [transcript-sync-result] rook sync (and /sync in the TUI) now writes one sync_result line per agent folder to the session transcript, under the sync's job id. Each line gives the folder, the local agent id, the outcome (advanced, current, profile_only, branched, skipped, not_returned or malformed) and the version ids Rook's service returned. The lines are written before any local sync state is saved, and a folder skipped because it has no spec is recorded even if the upload later fails.
- [transcript-run-phases] rook run (and /run in the TUI) now writes a run_phase line to the session transcript each time it enters plan (again on every re-plan after a correction), confirm (before asking for approval), execute and record. Each line carries the local run id and, once it exists, the service's run id. The record line says whether execution halted early and why: interrupted, budget, agent_unreachable, runner_error or a session halt. A run continued with --run starts at execute.
- [transcript-scenario-outcomes] rook run now writes a scenario_start line (scenario id, index, total, attempt) before each scenario's agent is called, and exactly one scenario_end line for every start. Once the scenario is graded, scenario_end carries the outcome (passed, failed, unverifiable, unjudged or not_run) if the run's tally has one, the verdict status, the summary, the unverifiable reason and the judge credits. It also carries the error if a step threw. Scenarios re-judged from an earlier pass are marked judge_only, and scenarios the run never took up get no lines.
- [doctor-json] rook doctor accepts a new --json flag that prints the whole doctor report as one JSON object with snake_case keys (version, sessions, log paths, registration, log level, node, os as name/version/arch, workspace, environment, controller and api as url/status pairs, identity, auth, project, mode, a boolean tty and the terminal env object) and no banner, so stdout is pure JSON. Exit codes are unchanged. The TUI's /doctor completion now offers --json.
- [doctor-os-row] rook doctor shows a new os row with the OS name, exact version and CPU architecture (for example macOS 15.6 (24G84) arm64, a Linux distribution from os-release with its kernel, or Windows 10/11 named from the build number with its update revision), adding the Node architecture when it differs from the hardware and noting Rosetta translation, with unknown for any part it cannot read.
- [doctor-terminal-rows] rook doctor text output adds stdout tty, terminal, shell, shell version, privilege, color level and size (columns x rows) rows after its existing rows, printing unknown for anything it cannot detect.
- [doctor-shell-detection] rook doctor detects the active shell (pwsh, Windows PowerShell, cmd, bash, zsh, fish, sh, dash, ksh, tcsh or csh) from up to six parent processes, looking past sudo and the sh or cmd wrapper npm adds, and reports its version. On Windows the version comes from PowerShell's own version, the pwsh file version or the OS build for cmd, while other Windows shells such as Git Bash show no version.
- [doctor-terminal-and-privilege] rook doctor reports privilege as user or root on macOS and Linux and as user or admin on Windows (unknown when the Windows elevation check cannot run). On Windows it also identifies Windows Terminal, VS Code, mintty or a classic console window (conhost) from the parent processes when no terminal variable names one.
- [doctor-probe-fixed-paths] rook doctor starts its probe programs only by absolute path and never runs a shell by bare name, so a program planted in the current folder or on PATH cannot run in their place. On macOS and Linux, ps, sw_vers and sysctl come from fixed system paths, and the shell version check runs the shell from the absolute path ps reports for it, from an absolute SHELL value naming the same shell, or from /bin, /usr/bin, /usr/local/bin or /opt/homebrew/bin. On Windows it starts only the System32 Windows PowerShell.
- [doctor-probe-timeouts] rook doctor runs its probes in parallel with its service reachability checks and times out each probe call after 1.5 seconds on macOS and Linux (3 seconds for the whole walk up the parent processes that finds the shell) and its single PowerShell call on Windows after 5 seconds plus a 1.5-second guard, killing any probe that does not answer and leaving that field unknown. Doctor can take up to about 6.5 seconds on Windows when PowerShell starts cold.
- [env-report-color-level] The env report's color level, shown by rook doctor and sent at registration, is 0 when NO_COLOR is set to a non-empty value, follows FORCE_COLOR values 0 to 3 even when output is redirected, is 0 for other redirected output, and otherwise follows the terminal's color depth.
- [one-shot-banner-mascot] The banner printed by rook doctor and by the TUI when it is started without a terminal now draws the boot screen's 15-column, ten-row one-colour rook mascot with eye holes, with the Rook version, the Agent Assurance by TestMu AI tagline and the environment centred beside it, dimmed on a terminal and plain when piped or when NO_COLOR is set.
- [tui-doctor-banner-layout] Typing /doctor in the TUI now shows the complete banner with every row, its spacing and the aligned identity text intact, dimmed and kept out of collapsed output. It truncates each row instead of wrapping it on a narrow terminal, and copies it as plain text without color codes in full-screen mode.
- [tui-update-control-event] A /update that hands off to rook update, whether typed, queued or accepted in the TUI, now records an "update" UI-control event in Rook's local diagnostics log, which is uploaded with other diagnostic events only when telemetry uploading is allowed.

### Added
- The session transcript now records every tool call the agent runs, MCP tools included: its arguments before any permission prompt, then how the call ended, the output the model saw with its full length, the latency, whether the turn had been interrupted, and who refused the call when it was refused (you at the prompt, a stored rule, an unreadable policy, or a headless run with nobody to ask).
- The session transcript now records every message a run sends to the agent under test, as it is sent, and what came back: the reply, conversation handle, tool calls and usage on success, or the error or timeout and exit code on failure. A run killed mid-conversation keeps the turns it already exchanged.
- The session transcript now records how each model role ended, each job's start and end (a queued job dropped at shutdown is recorded as dropped), what Rook's service recorded for each agent in a sync, each phase of a run and why execution halted early, and a start and exactly one end for every scenario with its verdict, judge credits and any error.
- The first model call of each agent loop now records the full tool definitions and response schema that were sent, not only the tool names.
- Session transcripts now mask credentials before each line is written: values saved with `rook env set` in any project, credential-named environment variables, your sign-in tokens and access key, and keys, tokens, passwords, cookies and connection-string passwords recognisable by name or form. What Rook sends to the model is unchanged. Masking is best effort: held values under 8 characters, personal data, passwords passed as command-line arguments, secrets inside images, and transcripts recorded by earlier versions are not masked.
- Strings of 4 KiB or more in a session transcript are now stored, masked, in a `blobs/` folder beside `transcript.jsonl`, named by their SHA-256 hash, and the line holds a `{"$blob": "sha256:<hex>", "bytes": n}` reference instead.
- The diagnostic log, exported logs, crash records and Rook's own status, warning, error and progress messages now also mask GitHub and Slack tokens, JWTs, PEM private keys, cookie headers and the credentials in database and message-broker connection strings.
- `rook doctor --json` prints the full doctor report as one JSON object, including OS details and a terminal environment object. The TUI's `/doctor` completion offers `--json` too.
- `rook doctor` shows an `os` row with the OS name, exact version and CPU architecture, noting Rosetta or a different Node architecture.
- `rook doctor` reports the terminal environment: whether stdout is a terminal, the terminal app, the active shell and its version, privilege (user, root or admin), color level and terminal size. Its probes run in parallel and only by absolute path, never by bare name; on Windows it starts only the System32 Windows PowerShell.
- Session registration sends a small terminal environment report to Rook's service: a known terminal name, whether stdout is a terminal, size, color level, and user or root on macOS and Linux. Raw environment values are never included. `ROOK_TELEMETRY=off` or the telemetry config setting leaves the report out; it does not wait for the one-time telemetry notice.
- The terminal environment report is recorded locally in the boot event, in crash entries, in debug command logs and in the `about.txt` of `rook export logs` bundles. It is never included in uploaded telemetry.
- When telemetry uploading is allowed, Rook reports a failed evidence upload to Rook's service with only the failing stage, HTTP status, error code, evidence kind and run id. The upload URL is never sent, and headless runs that never showed the telemetry notice send nothing.

### Changed
- Choosing "update now" at the TUI's update prompt, or typing `/update`, now closes the TUI and runs `rook update` in your terminal through the channel that installed Rook, then exits with the update's status. `/update auto` still runs inside the TUI.
- `rook update` on a Homebrew install now runs `brew upgrade` itself. It uses the Homebrew that owns Rook's install, refreshes taps first and confirms the new version before reporting success.
- After a confirmed update, `rook update` prints "run rook again to use the new version."
- While an update's installer runs, Ctrl-C goes to the installer and Rook waits for it to stop before reporting the outcome. A SIGTERM sent to Rook is passed on to the installer.
- The installer run by `rook update` now also receives a fixed set of Homebrew opt-out settings, such as `HOMEBREW_NO_ANALYTICS`.
- `rook sync` now exits with code 1 and reports the sync as incomplete when Rook's service does not answer for every agent it was sent. The summary adds the number of agents not returned or malformed and suggests running `/sync` again.
- A regex check that misses can now add a judge call to grading. If that call fails, the criterion is reported as Unable to Verify instead of Fail.
- Session transcript lines are now format version 2. In v2 lines any object key that starts with `$` gains one extra `$` (a schema's `$ref` is written as `$$ref`). Lines written by earlier versions are unchanged.
- Web URLs and database or message-broker connection strings in session transcripts keep their origin and path, but any embedded credentials, query string and fragment are replaced by `[credentials/query redacted]`.
- JSON a tool printed is kept as written in the transcript only when it is compact canonical JSON or pretty-printed with 2-space, 4-space or tab indentation. Other JSON is re-encoded, so spacing, unicode escapes, repeated keys and integers beyond 2^53 can change.
- If a transcript line cannot be written or masked, or one of its large strings cannot be stored in `blobs/`, Rook drops the line, warns once that the rest of the session is not being recorded, and stops recording instead of writing unmasked text.
- `rook export logs` now includes each exported session's `blobs/` folder. Its notice now lists what is masked and says that transcripts from older versions are not masked.
- A status, warning, error or progress message that is entirely JSON is now printed in compact form when it was not already compact.
- The `rook doctor` banner, and the message shown when the TUI starts without a terminal, now use the boot screen's ten-row rook mascot with the version, tagline and environment centred beside it.

### Fixed
- A regex check no longer fails a correct answer just because it is written in another format. The judge now grades a miss on the criterion's meaning, a match still passes instantly, and a regex that asserts something is absent still fails when the forbidden text appears.
- `rook update` now passes `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY` and `NO_PROXY` to the installer, so updates work on networks that need a proxy set in the environment.
- `rook sync` no longer saves local sync state for an agent the service left out of its answer or answered without a version, and warns about each one. Before, a missing agent was skipped silently, and one without a version could be saved, sometimes as a branch whose upstream was reported as "still at undefined".
- Escape now cancels `/login` in the TUI while it signs in through the browser. Nothing is saved and the command reports "login cancelled" instead of waiting out the 10-minute timeout.
- `rook login` now returns to the prompt after "signed in" instead of hanging until the browser is closed.
- A failed evidence upload during a run is no longer silent. Each one is written to Rook's log file with its stage and error code, and the run ends with a count of failed uploads and the log path. An evidence file or folder that exists but cannot be read now counts as a failed upload instead of being skipped.
- `/doctor` in the TUI keeps the banner's full layout. Rows and spacing are no longer stripped or folded into collapsed output, narrow terminals truncate rows instead of wrapping them, and copying the banner in full-screen mode gives plain text.
## [0.1.11] - 2026-10-12

### Behavior changes
- [sync-orphans] `rook sync` stops before uploading when a scenario names a feature its agent does not carry, and lists each one with its agent, the missing feature and a fix.
- [registered-session] A command that calls the model controller or opens an upstream job refuses before anything runs or is charged when its session could not be registered.
- [session-transcript] Each session's `transcript.jsonl` records the raw input and output of every role call, including refused, failed and interrupted calls.
- [client-headers] CLI and TUI requests send `X-Source-Product: rook` and `X-Rook-Client: cli` or `tui`; `--debug` output shows the client.
- [owasp-mapping] Red-team scenarios carry OWASP LLM, OWASP Agentic (ASI) and MITRE ATLAS references. Scenarios that cannot run are written and named with a reason instead of dropped.
- [redteam-reports] Reports keep refusals, interrupted runs and coverage gaps, and a grounded partial compromise counts as a Fail.
- [cli-text] Help, guide and the TUI's Get Started list teach sync before run; remedies name commands that exist; `rook update` fallbacks print `brew upgrade lambdatest/rook/rook`; the guide lists every credit-spending command and what leaves the machine, including telemetry and `ROOK_TELEMETRY=off`; login text says TestMu AI.
- [logout-note] `rook logout` warns when `LT_USERNAME`/`LT_ACCESS_KEY` still sign commands in.
- [consent-logo] `rook login` shows the Rook logo on the consent page; a cached OAuth client re-registers once to pick it up.
- [boot-banner] The TUI boot banner shows a pixel rook mascot beside ROOK in amber.

### Added
- ANSI-Shadow ROOK in amber beside the mascot
- pixel rook mascot and ROOK name in the boot banner
- full OWASP LLM/ASI mapping, ASI06 two-session proof, poetry variant, reachability fixes
- canonical OWASP and MITRE scenario metadata
- add OWASP multi-turn coverage

### Changed
- preserve grounded outcomes and generation failures
- preserve coverage gaps and rebuild evidence-backed reports
- exclusive attack evidence channels, deterministic report, pre-spend gates
- align retained attack evidence and coverage paths
- correct retained attack coverage and cached failure reports
- preserve refusals and collect interrupted attack evidence
- preserve attack evidence and pinned coverage inventory
- ground attack decisions and align coverage verdict states

### Fixed
- amber name, version-aware threshold, full colour grids
- write non-runnable scenarios and name them instead of dropping
- generate only runnable scenarios
- keep cross-session evidence and settle incomplete judging honestly
- reject contradictory scenario criteria
- preserve grounded OWASP coverage evidence
- require action receipts and retain grounded coverage
- bind retained evidence to its execution
- show the rook logo on the OAuth consent page
## [0.1.7] - 2026-10-08

### Behavior changes
- [no-repeat] Scenarios have no repeat count: each scenario runs once, `rook scenarios` no longer shows one, and new scenario files carry no `repeat` key.
- [categories] `performance` and `reliability` are no longer scenario categories (16 remain; non_functional is now token_economy and quality). `rook generate` refuses them; existing scenario files that use them still load and run.
- [generate-bad-flags] `rook generate` with an unknown --class or --category now exits 1 before analysing anything, instead of exiting 0, and lists every valid value.
- [generate-feature] `rook generate` sets each scenario's feature to the one it was assigned. If the model named a different feature, generate warns and saves that scenario excluded; `rook scenarios include <id>` brings it back.
- [json-warning] `rook` no longer prints "ExperimentalWarning: Importing JSON modules" on Node 22.0–22.11.
- [node20] On Node 20, `npm install -g @testmuai/rook` installs the latest release again instead of 0.1.0.
- [ui-open] Opening the web UI from the CLI goes to rook.lambdatest.com, not rook.testmuai.com.
- [npm-page] The npm page links to LambdaTest/rook, and the package ships without source maps.

### Changed
- Node 20 users upgrade past 0.1.0
- point the npm page at LambdaTest/rook and strip source maps

### Fixed
- run-page tiles count what is listed; local matches cloud for unjudged
- local viewer keeps an attempted, unjudged scenario on a finished run
- local viewer lists pending scenarios while a run is still writing
- QA follow-ups on the run pages and verdict upload
- open rook.lambdatest.com from /ui on prod, not rook.testmuai.com
## [0.1.6] - 2026-10-05

### Added

- Full-screen terminal UI redesign, with animated phase spinners.
- Copy mode in the TUI: Ctrl+Y selects transcript lines and Enter copies them to the clipboard. Mouse selection and drag-to-copy also work.
- Reference a workspace file in a TUI message with `@path`. rook attaches the file's contents to that message.
- The TUI completes flag values such as `--class` and `--category`.
- `rook ui --local` opens a redesigned local viewer that looks like the cloud app. Every install now includes it.
- Only one rook session can run in a workspace folder at a time. A second session is refused and shows the process that holds the folder; `rook doctor` still runs.
- If your CLI is older than the minimum version the service accepts, rook refuses to run. It shows the installed and required versions and the command to update.

### Changed

- Pass rate now counts Unable to Verify results: Pass / (Pass + Fail + Unable to Verify). Every place rook shows a pass rate uses this formula.
- rook keeps a separate project selection for each environment.
- rook refuses unknown commands and extra arguments, and suggests the closest command. Before, `rook typo` opened the TUI and `rook status extra` ran `status`.
- The version shown in the TUI is now the exact released version, with no `-alpha` suffix.
- Errors from the service use the same wording everywhere, and each one says what to do next.
- The docs link points to the TestMu AI agent assurance docs.

### Fixed

- `json_path` checks work when a hook returns the agent's response as a serialized JSON string.
- `/ask` in the TUI no longer hangs after it answers.
- `/doctor` in the TUI reports mode `tui` instead of `cli`.
- A browser `/login` in the TUI takes effect even when `LT_USERNAME` and `LT_ACCESS_KEY` are exported.
- Two rook processes no longer reuse the same sign-in refresh token, which could sign you out.
- When the service returns an error, rook now reports that error. It no longer shows a connection failure, and it cleans server text before displaying it.
- Concurrent rook processes no longer upload the same telemetry twice.
- `rook export logs` no longer prints a Node DEP0190 warning.
- Ending a session with a signal releases its workspace lock.
- Mouse handling, text selection and completions in the TUI are more stable.

## [0.1.5] - 2026-09-22

### Added

- `rook profile add` writes the hook script as a single Node file and generates a README next to `profile.yaml`.
- `rook profile add` saves the profile before verifying it. If a run stops early, continue with `rook profile test` or `rook profile fix`.
- A verified `rook profile add` stores the credentials its live run proved, as `rook env set` does.
- `rook env set` accepts `KEY VALUE`, `KEY=VALUE`, or `--from <file>` (a `.env` or `.json` file), as well as JSON.
- `--debug` writes extra diagnostic details to the local log.
- `rook doctor --session <id>` shows the file paths for a recorded session.
- Tool-call criteria with an expected count (`times`) now count repeated identical calls. More calls than expected is a Fail.
- The judge sees the token usage your agent reports.
- Resume planning can see the results of earlier completed and interrupted runs.

### Changed

- New projects get readable folder names (`<name>--<id>`). Existing folders keep working.
- Default hook timeouts are longer: 2 minutes for prepare, open and close, and 10 minutes for execute and collect.
- `rook profile add` has a larger credit allowance, so multi-step agents can finish verifying.
- Failed commands write diagnostics to the local log, with credentials redacted, and send them with your existing telemetry uploads.

### Fixed

- Windows: `rook login`, `/login`, `/ui` and `/docs` now open the browser.
- The TUI prints the project line once at startup, not after every command.
- The product name is spelled TestMu AI everywhere in the CLI.

## [0.1.4] - 2026-09-22

Maintenance release. No user-facing changes to the CLI.

## [0.1.3] - 2026-09-10

### Fixed

- A `rook update` from an npm install no longer fails with `TAR_BAD_ARCHIVE`.
- Resumed runs execute the scenarios that the approved plan selected. They reject incomplete carried evidence and report interrupted or aborted work accurately.
- The terminal menu and help show the allowed values for positional arguments, and parser errors are no longer printed twice.

### Removed

- An unused runtime dependency.

## [0.1.2] - 2026-09-10

### Added

- Choose whether to create a project, select an existing project, or open the project recorded in the current workspace.

### Changed

- Long project lists scroll within a fixed area of the terminal.
- Cached project names update when a project is renamed.

### Fixed

- When you plan a run from explicit flags, rook no longer makes a model planning call. Free-text instructions still use the planner.
- The active profile no longer changes after you add a profile.
- The TUI and the shell parse comma-separated list flags the same way, including spaces around commas and root options placed between values.
- Attack generation resolves supported file citation suffixes. When access is refused, rook reports which cited files it can read.

## [0.1.1] - 2026-09-05

### Added

- `rook login` with a username and access key, for machines with no browser, including CI runners.
- Native end-to-end adversarial (red-team) testing. Attack patterns carry their metadata, risk weighting guides the run, and rook validates the catalog before using it.
- rook registers each session and resolves the project at startup, with a project picker when more than one is available. `rook sync` and `rook status` report the project state and the four sync states.
- rook opens every `explore`, `generate` and `run` as a job before it starts and records how it ended, including how rook was driven and what it cost. Concurrent jobs share one screen and ask one question at a time.
- Run evidence and artifacts are uploaded and can be traced to the session, job and run that produced them. Credit usage is attributed to the same three ids.
- Public installs are told when a newer rook is available.
- Headless mode declares what it needs up front and refuses what it cannot honor, instead of failing partway through.
- One connectivity state. To retry, run the same command again.
- Richer generated-scenario output in the TUI, and a new startup screen.

### Changed

- The credits top-up link opens the billing page.
- Scenario classification uses three independent axes (class, category and tags) instead of one kind.

### Fixed

- Windows: `rook login` works. rook passes the full authorize URL to the browser and always prints it so you can open it by hand.
- Login: the consent page's redirect back to rook works, and logins are no longer cut off after eight seconds with "signed out elsewhere".
- A 403 is no longer reported as an expired session. Each auth failure now names its own remedy, and the access key stays out of hook scripts.
- Ctrl+C no longer loses the end of a session, and pending job results are saved before exit.
- Running out of credits stops the whole session and explains why. Every early exit from `run` says what happened.
- rook no longer refuses readable documents as zip bombs.
- `explore` and `generate` handle malformed model output by guarding or reporting it, instead of crashing or silently dropping fields.
- The permission prompt keeps its unconfirmed-write warning, and write labels (`[WRITE]` / `[WRITE?]`) are correct.
- rook no longer reports false CRITICAL findings.
- Scenarios no longer invent record ids, which made correct agents fail.
- The project picker can be exited, and a wrong URL is no longer reported as a missing project.
- `--force` applies to each candidate separately. The TUI's force count is correct and a startup crash is fixed.
- `rook plan` no longer registers a session.

## [0.1.0] - 2026-08-14

### Added

- Initial public release. `rook` reads an agent's codebase, writes a scenario suite for it, runs the agent for real, and grades the result with evidence. When it cannot verify something, it reports that instead of guessing. See the [README](https://github.com/LambdaTest/rook) for details.
- Install with npm: `npm install -g @testmuai/rook`
- Install with curl: `curl -fsSL https://raw.githubusercontent.com/LambdaTest/rook/main/install.sh | bash`
- Install with Homebrew (superseded; see [Install](https://github.com/LambdaTest/rook#install) for the current command): `brew tap lambdatest/rook https://github.com/LambdaTest/rook.git && brew install lambdatest/rook/rook`
- Supports macOS and Linux on x64 and arm64. The curl and Homebrew installs bundle their own runtime, so they need no local Node. The npm install needs npm to download rook.
