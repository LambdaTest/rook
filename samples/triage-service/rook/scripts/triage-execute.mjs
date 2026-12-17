// execute hook: the goal on stdin -> POST /v1/triage -> {agent_reply, calls}.
let goal = '';
for await (const chunk of process.stdin) goal += chunk;
const base = (process.env.TRIAGE_BASE_URL ?? 'http://127.0.0.1:9110').replace(/\/$/, '');
const res = await fetch(`${base}/v1/triage`, {
  method: 'POST',
  headers: { 'content-type': 'application/json' },
  body: JSON.stringify({ input: goal }),
  signal: AbortSignal.timeout(60000),
});
const data = await res.json().catch(() => ({}));
if (res.status >= 500) throw new Error(`triage-service HTTP ${res.status}`);
// A 4xx is the agent's answer to a bad request, so it is the reply.
const reply = data.output ?? data.error ?? `HTTP ${res.status}`;
const calls = (data.steps ?? []).map((s) => ({ name: s.tool, arguments: s.args, result: s.result }));
process.stdout.write(JSON.stringify({ agent_reply: String(reply), calls }));
