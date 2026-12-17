// Copies the reviewed Rook pack in rook/ into a project selected in this folder:
// the agent, its features, two scenarios, and a ready profile, so `rook run`
// can start without `rook explore`, `rook generate` or `rook profile add`.
//
//   rook project create triage-demo     # or: rook project use <name>
//   npm run rook:seed -- <project-id>   # the id can be left out when there is one project here
import { cpSync, existsSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const pack = join(root, 'rook');
const projects = join(root, '.testmuai', 'rook', 'projects');
const AGENT = 'support-triage-agent';
const PROFILE = 'triage-local';

const fail = (message) => {
  console.error(message);
  process.exit(2);
};

const folders = existsSync(projects) ? readdirSync(projects) : [];
const asked = process.argv.slice(2).find((a) => !a.startsWith('--'));
if (asked !== undefined && !/^[A-Za-z0-9-]+$/.test(asked)) fail(`not a project id: ${asked}`);
const matches = asked
  ? folders.filter((name) => name === asked || name.endsWith(`--${asked}`))
  : folders;
if (matches.length !== 1) {
  fail(
    asked
      ? `No project ${asked} in this folder. Run rook project create <name> or rook project use <name> here first.`
      : 'Name the project: npm run rook:seed -- <project-id>. Create or select one here first: rook project create <name>.',
  );
}

const project = join(projects, matches[0]);
const target = join(project, 'agents', AGENT);
if (existsSync(join(target, 'agent.yaml')) && !process.argv.includes('--force')) {
  fail(`${AGENT} already exists in this project; pass --force to replace its files with the pack's.`);
}
cpSync(pack, target, { recursive: true });
writeFileSync(join(project, 'active'), `${AGENT}\n`);
writeFileSync(join(target, 'profiles', 'active'), `${PROFILE}\n`);
console.log(`Seeded ${AGENT}: 2 scenarios and the ${PROFILE} profile.
Next: npm start (in another terminal), then
  rook profile test ${PROFILE} --goal "Please look at T-1043."
  rook run --local`);
