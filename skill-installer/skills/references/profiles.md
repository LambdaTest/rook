# Profiles: how rook reaches the agent

A profile is a script rook wrote plus the environment-variable names it
needs. The `execute` hook receives the goal on stdin and returns one JSON
object with a nonempty `agent_reply`. Values live in `rook env`, referenced
as `${VAR}`, so a profile is safe to commit.

Three kinds of target:

| Kind    | Give rook                      | Example                                                                                                    |
| ------- | ------------------------------ | ---------------------------------------------------------------------------------------------------------- |
| HTTP    | a curl                         | `curl http://127.0.0.1:9110/v1/triage -H 'content-type: application/json' -d '{"input":"look at T-1043"}'` |
| command | a command line with `{{goal}}` | `./bin/refund-agent "{{goal}}"`                                                                            |
| MCP     | a tool on a declared server    | see `mcp.md`                                                                                               |

## Authoring headlessly

```bash
profile_src=$(mktemp)
printf '%s\n' "curl http://127.0.0.1:9110/v1/triage -H 'content-type: application/json' -d '{\"input\":\"{{goal}}\"}'" > "$profile_src"
rook profile add triage-http --from "$profile_src"
rm -f "$profile_src"
rook profile add refund-cli --command './bin/refund-agent "{{goal}}"'
rook profile test --goal "Say hello and nothing else."
rook profile use <id>
rook profile show <id>
```

`profile add` writes the script, runs it against the agent to verify it, and
corrects it. It may make several real target calls and costs Agent Assurance credits. It
may emit text despite `--json`. Headless, each target call it makes needs a
grant: the refusal names the `--allow` rule, which you pass only once the user
approves that call. With neither `--from` nor `--command`, it reads the
material from stdin. If authoring stops after saving a profile but before
verification, the CLI keeps it as **unverified**. Inspect the saved script and
generated profile README, then use `rook profile test <id>` or
`rook profile fix <id>` as appropriate; do not treat the draft as ready to run.

`profile test` calls the agent once with `--goal` and says what came back.
Run it before the first `rook run` and after any change to the agent's URL,
auth, or command. The call is real: read `agent.yaml` for `write: true` calls
before it, as before a run, and give it a goal that asks for nothing but a
reply. Since 0.1.30 a profile records `capabilities.multi_turn: true` or
`false` once rook has seen whether it threads turns; `false` makes multi-turn
scenarios unrunnable until `rook profile test` checks again. A new run that
needs to know first sends the agent one hello, a real call, so the `write: true`
check above applies.

`profile fix [id] --what "<what is wrong>"` diagnoses and repairs; without
`--what` it runs the profile and finds out.

A reset between scenarios belongs in the `open` hook. Rook also calls `open`
before a fresh-session probe, with `ROOK_OPEN_REASON=fresh_session_probe`; the
reset must skip then, or it erases what the probe looks for. A profile with a
top-level `reset:` is refused. A profile's `concurrency` applies when the run
has no `--concurrency` (at most 8); a profile whose `open` resets shared state
should declare `concurrency: 1`.

## Secrets

```bash
rook env set --from .env                               # every variable in the file
rook env set BASE_URL https://staging.example.com      # non-secret values only
rook env list                                          # masked
rook env rm API_KEY
```

Never paste a value into a profile, a scenario, a transcript, or a commit.
Reference it as `${API_KEY}`. Never put a secret value on a command line you
run: it lands in the transcript and the shell history. Import secrets with
`rook env set --from <file>` from a `.env` or `.json` file the user already
has, or ask the user to run `rook env set KEY value` in their own terminal.
Since 0.1.29 `env set` stores every name it is given or none: a name starts
with a letter or `_` and holds only letters, digits, `_`, `-` and `.`. JSON
must stay inside single quotes, and a `--from` line that is not `NAME=value`
refuses the whole import with its line number. Names are stored in upper
case, so a hook must read the upper-case name. Report a refusal to the user;
do not retry with values on the command line.
A verified `profile add` can store values it
actually used during verification; check `rook env list` and set any remaining
variables with `rook env set`. The shell's value takes precedence over a stored
value. `rook env show` prints the full secret: do not run it for the user, and use
`rook env list` to see what is set.
