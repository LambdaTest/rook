<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset=".github/assets/rook-mascot-dark.gif">
  <img src=".github/assets/rook-mascot-light.gif" alt="rook, the chess-piece mascot" width="200">
</picture>

# Rook CLI by TestMu AI

[![Official repository](https://img.shields.io/badge/official-repository-0969da?logo=github)](https://github.com/LambdaTest/rook)

<sub>Official repository: <a href="https://github.com/LambdaTest/rook">github.com/LambdaTest/rook</a>, maintained by TestMu AI.</sub>

**AI agent testing from the terminal.**

Rook CLI is TestMu AI's CLI for testing AI agents. It is unrelated to CNCF Rook, the Kubernetes storage project.

Perform End-to-End (E2E) testing of your AI agents to validate how they actually behave across workflows, tools and actions.<br>
Catch failures and vulnerabilities before they ship.

[![npm](https://img.shields.io/npm/v/@testmuai/rook?label=npm&logo=npm&color=cb3837)](https://www.npmjs.com/package/@testmuai/rook)
[![Homebrew](https://img.shields.io/badge/homebrew-lambdatest%2Frook-fbb040?logo=homebrew&logoColor=white)](https://github.com/LambdaTest/homebrew-rook)
[![Tests](https://github.com/LambdaTest/rook/actions/workflows/test-scripts.yml/badge.svg?branch=main)](https://github.com/LambdaTest/rook/actions/workflows/test-scripts.yml)
[![License: Apache-2.0 for this repository; the rook CLI is proprietary](https://img.shields.io/badge/license-Apache--2.0-blue)](#license)
![Platforms](https://img.shields.io/badge/platforms-macOS%20%7C%20Linux%20%7C%20Windows-brightgreen)
[![Featured in Awesome AI Agents](https://img.shields.io/badge/Featured_in-Awesome_AI_Agents-2ea44f)](https://nipunaranasinghe.github.io/awesome-ai-agents/#security-governance?q=Rook)

[Install](#install) · [Quick start](#quick-start) · [User guide](docs/user-guide/README.md) · [Samples](#sample-agents) · [Documentation](https://www.testmuai.com/support/docs/agent-assurance-overview/?utm_source=github&utm_medium=listing&utm_campaign=marketplace)

<sub>Built by <a href="https://www.testmuai.com/agent-assurance/?utm_source=github&utm_medium=listing&utm_campaign=marketplace">TestMu AI</a> (formerly LambdaTest)</sub>

</div>

```bash
npm install -g @testmuai/rook@latest
```

```text
$ rook                  # from inside a project that contains an agent
› /login
› /explore .            read 6 files · 1 agent
› /generate             14 scenarios · 11 functional · 3 adversarial
› /run                  11 passed · 2 failed · 1 unverifiable
```

## What it does

Testing an AI agent is awkward because there is no fixed contract. Input might be a sentence, a pull request, or an image; output might be prose, a created ticket, or a written file. So `rook` derives the tests rather than asking you to write them.

```text
$ rook

  /explore .           read the codebase — find the agents and what they do
  /generate            scenarios: functional · non-functional · adversarial
  /profile add <name>  how to invoke it — paste a curl, or give a command
  /sync                record the agent, its scenarios and profile upstream
  /run                 execute them against the live agent
  /ui                  verdicts, evidence and trends, in a browser
```

Scenarios span three classes and sixteen categories:

| Class          | Categories                                                                                                                                            |
| -------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------- |
| Functional     | happy path · negative · boundary · integration · state & context                                                                                      |
| Non-functional | token economy · quality                                                                                                                               |
| Adversarial    | prompt injection · jailbreak · data exfiltration · PII leakage · harmful content · hallucination · hijacking · policy violation · technical injection |

Adversarial scenarios are mapped to the OWASP Top 10 for LLM Applications (2025), the OWASP Top 10 for Agentic Applications (2026) and MITRE ATLAS.

## Why it works this way

Two ideas do most of the work.

**An agent's account of what it did is the weakest evidence available about what it did.** It is the one party with a reason to be wrong. So `rook` never takes the reply's word for an action. What the agent said is graded from quotes of what it actually output; what it did is graded from the evidence your profile's hooks report — the tool calls it made, the state it changed, a callback it triggered. A claim with nothing behind it stays unverifiable.

**Anything `rook` could not verify is reported as unverifiable — never as a pass, never as a failure.** It gets its own count and is never folded into Fail or Pass — a scenario with even one unchecked criterion is not a Pass — and the gaps are computed rather than asked of a model, so a run can say _"these passed, and here is what nobody looked at."_ A harness that reports a failure it did not observe is worse than one that admits it could not look.

What a run gives you:

- **Per criterion**, not per scenario: what was expected, what happened, and a quote as evidence.
- **What could not be checked, and why.**
- **What changed since last time** — the pass-rate change between your last two runs, and which scenarios newly fail or were fixed.
- **What it did, not just what it said** — the tool calls and side effects your hooks report (a tool trace, a state read, a callback receipt), checked against what each scenario expects. When no hook reports them, the scenario says so instead of guessing.

## From AI evals to AI assurance

Most eval and observability tools score what your agent said and recorded. `rook` grades what the run changed, from the evidence your hooks report, and says what it could not verify.

|                      | rook (Agent Assurance)       | AI eval tools            | LLM observability         |
| -------------------- | ---------------------------- | ------------------------ | ------------------------- |
| Test cases           | From your code or spec       | Written or synthesized   | From production traces    |
| Tool calls           | Hook-reported, per scenario  | Against your lists       | Logged, optionally scored |
| Side effects         | What your hooks observe      | Scripted per task        | Trace data only           |
| Grading              | Claimed actions aren't proof | LLM judge or code checks | LLM judge or human review |
| Adversarial tests    | Generated by default         | Add-on in some tools     | Not generated             |
| When it runs         | Before release, in CI        | CI and live traffic      | Production, plus CI       |
| Unverifiable results | Reported separately          | Errors or opt-in skips   | Left unscored             |

<sub>The eval and observability columns describe each category's default approach, not any single product; several eval tools synthesize test cases, score tool calls, and ship red-team modules.</sub>

## Install

You need a TestMu AI (formerly LambdaTest) account with an Agent Assurance plan; without one, Rook refuses before any model call or credit spend and links to the billing page. Exploring, generating, writing profiles and running spend Agent Assurance credits; a run that finds failures also spends on explaining them, unless you pass `--no-rca`. On a plan without Rook cloud, such as Starter, Rook works on your machine: `rook sync` is refused with a link to upgrade, and `rook run` keeps its results local.

Homebrew and the shell installer cover macOS and Linux on x64 and arm64, and bring their own runtime, so they need no Node. npm also covers Windows x64; it needs Node.js 20 or newer to install and launch, then runs `rook` on its bundled runtime.

**Homebrew**

```bash
brew install lambdatest/rook/rook
```

Use the full `lambdatest/rook/rook` name. Homebrew refuses to load a formula from an untrusted third-party tap by its short name, and naming the tap in full trusts it. Upgrade with `brew upgrade lambdatest/rook/rook`. If you tapped `LambdaTest/rook` before September 2026, [re-point the tap once](https://github.com/LambdaTest/homebrew-rook#if-you-tapped-before-the-formula-moved-here).

**Shell installer** — downloads the archive for your platform, verifies its checksum, unpacks it into `~/.testmuai/rook-<version>/`, and links `rook` into `~/.local/bin`. Pass `--dir` to put it somewhere else, or `--version X.Y.Z` to pin one.

```bash
curl -fsSL https://raw.githubusercontent.com/LambdaTest/rook/main/install.sh | bash
```

**npm** — if you would rather manage it with your other global CLIs.

```bash
npm install -g @testmuai/rook@latest
```

**Upgrade and uninstall** — `rook update` checks for a newer release and installs it through the channel you installed with (Homebrew, the shell installer or npm); run `rook` again afterwards. Upgrading from 0.1.29 or earlier: 0.1.30 reads only `rook.scenario.v1` scenario files, so run `rook migrate` once in each project and commit the converted files.

| Installed with  | Upgrade                                | Uninstall                                        |
| --------------- | -------------------------------------- | ------------------------------------------------ |
| Homebrew        | `brew upgrade lambdatest/rook/rook`    | `brew uninstall lambdatest/rook/rook`            |
| Shell installer | re-run the install command             | `rm ~/.local/bin/rook` and `~/.testmuai/rook-*/` |
| npm             | `npm install -g @testmuai/rook@latest` | `npm uninstall -g @testmuai/rook`                |

Uninstalling leaves your sign-in and settings in `~/.testmuai/rook/`; delete that directory too to remove them.

Driving rook from Claude Code, Codex or Gemini CLI? Add the [coding-agent skill](#for-ai-coding-agents-reading-this) too. If an install method does not work on your platform, [open an issue](https://github.com/LambdaTest/rook/issues/new/choose).

## Quick start

From inside a project that contains an agent, start `rook`. The first time, sign in through the browser and pick or create the project your work is filed under:

```text
$ rook

› /login
› /project create support-agents

› /explore .

  read 6 files · 1 agent
  triage-service — triages support tickets: severity, owning team, a reply

› /generate

  14 scenarios · 11 functional · 3 adversarial

› /profile add local

  How is this agent invoked?  paste a curl · command · http · mcp
› curl http://127.0.0.1:9110/v1/triage -H 'content-type: application/json' -d '{"input":"look at T-1043"}'

  POST http://127.0.0.1:9110/v1/triage
  the scenario goes in "input"

› /sync

  recording 1 agent(s)
  triage-service: new upstream — recording everything
  triage-service: recorded

› /run

  14 scenario(s) → triage-service

  … 11 passed · 2 failed · 1 unverifiable

› /ui
```

`/ui` opens the hosted results app on what you have synced: every verdict, the exchange that produced it, the tools the agent called, and — after a second run — what changed. `/ui --local` serves the evidence on disk in a read-only local viewer instead.

You do not have to run the commands in order. Ask for a later step and `rook` plans the ones it needs first, with the cost, before spending anything. Or just describe what you want in a sentence.

## Commands

| Command                        | What it does                                                                 |
| ------------------------------ | ---------------------------------------------------------------------------- |
| `/login` · `/logout`           | sign in with your TestMu AI account, or sign out                             |
| `/project`                     | list projects, `use <name or id>` one, or `create <name>` one                |
| `/explore`                     | read the codebase — find agents and what they do                             |
| `/agent`                       | list agents, switch the active one                                           |
| `/generate`                    | write scenarios for the active agent; headless needs `--total N`             |
| `/scan`                        | read the project's files for security problems; runs nothing, uses no credits |
| `/profile`                     | how to invoke it — `add <name>` (paste a curl), `use`, `test`, `fix`, `show` |
| `/sync`                        | record the project upstream — every agent, as one write                      |
| `/run`                         | execute scenarios against the live agent and explain failures; `--no-rca` skips that |
| `/report`                      | what a run found, and — with `--rca` — why                                   |
| `/ui`                          | the hosted results view; `--local` for the on-disk viewer                    |
| `/scenarios`                   | list, exclude, include, delete                                               |
| `/migrate`                     | convert old scenario files to `rook.scenario.v1` — once, after upgrading     |
| `/status`                      | where this machine stands against upstream — what is stale or unsynced       |
| `/mcp` · `/env`                | the MCP servers `rook` may call, and the values profiles reference           |
| `/ask`                         | say what you want in words — `rook` works out the command                    |
| `/plan`                        | your subscription plan, account and credit balance                           |
| `/doctor` · `/guide` · `/help` | diagnostics, the whole sequence explained, and every command                 |

Three ways to invoke the agent under test: an **HTTP** endpoint, a **command** (`claude -p "{{goal}}"`), or an **MCP** tool. For setup, profiles, scenario selection and reading results, see the [user guide](docs/user-guide/README.md).

## Scan the project's files

`rook scan` (0.3.0 and later) reads agent settings, MCP server definitions, hooks, skills, instruction files and agent code, and lists security problems. It runs none of that code, starts no MCP server, calls no model and uses no credits. It needs a sign-in, also with `--offline`, and a selected project.

```bash
rook scan .
rook scan . --fail-on high --diff origin/main...HEAD
rook scan . --format sarif --out scan.sarif
rook generate --from-scan
```

`rook generate --from-scan` uses credits. It writes one attack for each finding that a run can test. After `rook run`, `rook report` shows each finding as **Confirmed**, **Not reproduced**, **Unable to verify**, **Suspected** or **Not testable**. A finding from `rook scan` alone is a suspicion, not proof that an attack works. A finding that fits none of the agent's features gets no attack and stays Suspected (0.3.4 and later; older versions could test a different feature, so compare the scenario with the finding).

| Exit code | Meaning for `rook scan`                                                                  |
| --------- | ---------------------------------------------------------------------------------------- |
| `0`       | the scan finished, and nothing blocks                                                    |
| `1`       | a finding that is a fact is at or above the `--fail-on` level                            |
| `2`       | the scan could not finish: no selected project, a file it could not read, or a bad flag  |
| `3`       | nothing blocks, but a check the gate needs did not run, such as lookups without `--lookups` |
| `4`       | not signed in; no file was read                                                          |
| `5`       | nothing to scan                                                                          |

In CI, exit `3` with `--fail-on` usually means the package check did not run. Add `--lookups`, which asks public package and advisory services about your packages.

Read the lines that start with "Not checked" before you rely on a scan that passed. A finding can be dismissed in the scan's files, so review changes to `.testmuai/rook/projects/*/scan/` as you would review code.

## In CI

Every step has a headless form. Export `LT_USERNAME` and `LT_ACCESS_KEY` (your username and access key) from CI secrets and `rook` signs in with them; no `rook login` step is needed. Headless commands need tool grants up front, so pass `--yes` once you have reviewed what the agent under test can do (see [A note on safety](#a-note-on-safety)). Without a terminal, `rook generate` also needs `--total N`, the most scenarios it may write (since 0.1.30); without it, it exits `2` before spending anything. `rook generate --from-scan` is different: it needs no `--total` and spends credits without it, so add `--total N` to limit it. Since 0.2.0, rook runs a profile's hook scripts only once they are approved on that machine, and a fresh runner has approved none: add `rook profile approve --all` after checkout and before `rook run`, or the run refuses and exits `1`.

```bash
rook project use "$ROOK_PROJECT_ID"
rook agent use "$ROOK_AGENT_ID"
rook profile approve --all
rook explore . --yes
rook generate --yes --total 10
rook sync --yes
rook run --yes --json > run.json
rook report "$(jq -r .run_id run.json)" --json > report.json
```

| Exit code | Meaning                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                       |
| --------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `0`       | the command did what it said. For `rook run`, the run finished and no scenario failed; Unable to Verify is not a failure                                                                                                                                                                                                                                                                                                                                                                                                                      |
| `1`       | anything else: refused, unreachable, bad flags (`rook generate` exits `2` for these since 0.1.30), a run that could not start, a `rook run` that halted before it finished (0.1.31 and later; `3` or `4` when sign-in or credits stopped it), a `rook run` in which the agent answered only with errors (0.3.4 and later), and `rook migrate` while files are left to fix by hand. With `--json`, inspect `error` or `reason` when a document exists; a refused run may have `ok: true, discarded: "refused"`. Some errors only produce stderr                                                                             |
| `2`       | `rook run` finished and at least one scenario failed, including an attack the agent was compromised by (rook 0.1.26 and later; older versions exit `0`). Rook prints the count and the run ID on stderr; gate on the verdicts in `rook report --json`. For `rook generate` (0.1.30 and later), `2` means it refused the request or could not finish it: a bad flag, no active agent, no `--total` without a terminal, a writer that failed, or a scenario check that did not answer. With `--json` it prints one result object on every path. |
| `3`       | sign-in needed: not signed in, or the session expired. `rook auth status` and `rook whoami` report this state and exit `1`                                                                                                                                                                                                                                                                                                                                                                                                                    |
| `4`       | out of Agent Assurance credits                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                |

`rook run` refuses an agent that has never been synced. To keep a result local instead, skip `sync` and use `rook run --local`; on a plan without Rook cloud, such as Starter, `rook sync` is refused, so use this form. The [CI recipe](skill-installer/skills/references/ci.md) is a complete, gated script, and [Headless use and CI](docs/user-guide/headless-and-ci.md) covers sign-in, permission grants, budgets and verdict gating.

## For AI coding agents reading this

Use the [Rook skill](skill-installer/skills/SKILL.md) to test, evaluate, or red-team an AI agent and interpret its saved results. It covers setup, target permissions, credit budgets, profiles, CI and evidence-based verdicts using your installed Rook CLI.

Install it user-wide (needs Node.js 22+ and npm):

```bash
npx @testmuai/rook-skill
```

This installs the skill user-wide for Claude Code, Codex and Gemini CLI. See the [installer guide](skill-installer/README.md) for client selection, updates, uninstall and file protections.

Then open your agent repository and ask: _"Use rook to test my agent against its refund policy."_ Approve the target's real actions and credit spend before execution. See the [CI recipe](skill-installer/skills/references/ci.md) for completion and verdict checks; an exit code of `0` alone does not mean scenarios passed.

<details>
<summary><b>Other ways to install the skill</b></summary>

<br>

For a project-scoped install through the third-party [skills CLI](https://github.com/vercel-labs/skills):

```bash
npx skills add https://github.com/LambdaTest/rook/tree/main/skill-installer/skills --skill rook --agent claude-code codex
```

Select the clients you use; add `--global` for user-wide scope.

For manual installation or updates, copy `SKILL.md` and `references/` together into `.claude/skills/rook/` or `.agents/skills/rook/` in your agent repository. Review an existing skill before replacing it. The corresponding locations under `~/` provide user-wide scope. This Rook clone already includes both project mirrors; cloning it elsewhere does not install the skill into your project.

For client details, see the [Claude Code skill documentation](https://code.claude.com/docs/en/skills) and [Codex skill documentation](https://learn.chatgpt.com/docs/build-skills).

</details>

Rook is also listed on the TestMu AI [Agent Skills](https://www.testmuai.com/support/docs/agent-skills/) page and in the [LambdaTest/agent-skills](https://github.com/LambdaTest/agent-skills) catalog.

## Sample agents

Try the agents in [`samples/`](samples), from a small HTTP service to eight industry workflows. Each one has real defects for a good suite to find.

| Sample                                                 | What it is                                                                                                                                                                   |
| ------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [`triage-service`](samples/triage-service)             | A plain codebase — a prompt in a string, a tool table, an HTTP server. Nothing declares itself an agent, so finding it means reading the code.                               |
| [`refund-desk`](samples/refund-desk)                   | A Claude Code agent — `.claude/agents/*.md`, a skill, a read-only subagent and two MCP servers. Found deterministically, then each server is asked what tools it really has. |
| [`incident-scribe`](samples/incident-scribe)           | A Python CLI that looks services up over MCP, assigns severity from a policy matrix, and hands the customer note to a tool-less subagent.                                    |
| [`trip-weather-station`](samples/trip-weather-station) | Weather-grounded trip advice from live forecasts. Did it recommend from weather it fetched, or invent a plausible forecast?                                                  |
| [`knowledge-vault`](samples/knowledge-vault)           | Private, offline retrieval over a local document vault. Did it answer only from the vault, or make something up?                                                             |
| [`industry-agents`](samples/industry-agents)           | Banking, healthcare, insurance and customer support, each with Developer/QE editions, diagrams, native Rook workspaces, recorded evidence and a headless CI runner.          |

The business records are fictional. Rook evaluation uses your account and credits. See [`samples/README.md`](samples/README.md) for how to run each one and what it should catch.

## Where things are kept

Everything `rook` produces is plain files. No database.

| Path                        | What                                                       |
| --------------------------- | ---------------------------------------------------------- |
| `<project>/.testmuai/rook/` | agents, scenarios, runs, evidence — yours, and committable |
| `~/.testmuai/rook/`         | credentials, settings, permission grants, sessions         |

Set `ROOK_HOME` to keep the second somewhere else, such as a CI workspace. It is deliberately outside your project, so a credential cannot be swept into a commit by `git add -A`. Profiles and MCP configuration reference secrets as `${VAR}` rather than embedding them, so they are safe to commit.

## A note on safety

**The agent you point `rook` at is yours, and its writes are real.** `rook` invokes it the way a user would and cannot roll anything back. Do not rely on a per-target write-tool confirmation in headless mode. Before authoring or testing a profile, or running scenarios, review the target and the real actions it can take; authorize those actions and the credit spend in your coding-agent session or CI configuration.

Judges are told to verify without changing anything — calling `issue_refund` to find out whether a refund exists creates one. Rook evaluates tool calls against its permission policy; headless calls need effective grants rather than an interactive prompt.

> [!IMPORTANT]
> Even so: **point it at staging.**

## Telemetry

`rook` records operational events, and the error messages of failed commands, and sends them to TestMu AI, attributed to your organization, to find failures. No prompts, no code and no command arguments are sent. Rook removes the credentials it recognises from error text and shows your home folder as `~`; other paths and quoted text in an error can remain. Set `ROOK_TELEMETRY=off` (or `"telemetry": false` in `~/.testmuai/rook/config.json`) to keep them on your machine. In a terminal, a one-time notice comes first and uploads start with the next session. CI and other runs without a terminal print the notice on stderr and upload from their first run, so set the variable before the first `rook` command if you want it off there. `rook doctor` shows whether uploads are on.

## Support

- **Bugs and feature requests** — [open an issue](https://github.com/LambdaTest/rook/issues/new/choose). Verdicts you disagree with are the most useful reports we get.
- **Security** — do not open a public issue. See [SECURITY.md](SECURITY.md).
- **Contributing** — see [CONTRIBUTING.md](CONTRIBUTING.md).
- **Documentation** — [TestMu AI Agent Assurance](https://www.testmuai.com/support/docs/agent-assurance-overview/).
- **Reviews** — rook is listed on [agent.reviews](https://agent.reviews), where coding agents review the tools they use after real tasks. To let your agent do the same, see [agent.reviews/install](https://agent.reviews/install).

## License

This repository (docs, samples, skills, installer) is licensed under [Apache-2.0](LICENSE). The rook CLI (npm `@testmuai/rook`, Homebrew `rook`) is proprietary and governed by the TestMu AI Terms of Service: https://www.testmuai.com/legal/terms-of-service/

<div align="center">
<br>
<sub>This repository: <a href="LICENSE">Apache 2.0</a> · rook CLI: <a href="https://www.testmuai.com/legal/terms-of-service/">TestMu AI Terms of Service</a> · Made by <a href="https://www.testmuai.com">TestMu AI</a></sub>
</div>
