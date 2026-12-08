/**
 * A clarification, by script, in two steps around the agent that applies it.
 *
 *   record.ts log     the person's answer, word for word, into its log (the architect's,
 *                     or each named feature's owner log), once per round: a hidden marker
 *                     names this run, its stage (`stage`: tests or build) and round, so a
 *                     round run again adds nothing twice.
 *   record.ts commit  after the agent applied it: one `requirements:` line in
 *                     tests/changes.md naming every changed file of the requirements, the
 *                     forms checked (requirements and the tests' form), the frozen set
 *                     recorded again, and one commit.
 *   record.ts answer  only hands on the answer it is given ("" on a round no question
 *                     started), for the nodes after it to read instead of the wait.
 * The step is the `mode` input. Log and commit do nothing on a round no answer started.
 */

import { execFileSync, spawnSync } from 'node:child_process';
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { emit, input, packDir, refuse, runId } from 'archon:script';
import { thisIssue } from '../../.bdd/tickets.ts';

/** A gate of the bdd pack, by its path in this run. */
const gate = (name: string): string => join(packDir(), '.shared/gates', name);

function git(...args: string[]): string {
  return execFileSync('git', args, { encoding: 'utf8' }).trim();
}

function round(): number {
  return JSON.parse(process.env.ARCHON_NODE_EXECUTION ?? '{}').invocation.loopPath.at(-1).iteration - 1;
}

function logPath(role: string, feature: string): string {
  return role === 'architect' ? 'docs/architecture/architecture.owner.md' : `docs/requirements/${feature}.owner.md`;
}

// The answer goes into the log of each feature it is about (`feature`: one id, or several
// joined by commas), or the architect's. The stage (the tests or the build) is in the
// marker, so the two loops' rounds of one run never meet.
function log(answer: string): void {
  const role = input('role');
  const stage = input('stage') || 'build';
  const features = role === 'architect' ? [''] : input('feature').split(',').map(f => f.trim()).filter(Boolean);
  const logged: string[] = [];
  for (const feature of features) {
    const path = logPath(role, feature);
    const marker = `<!-- bdd-sprint-ship ${runId()} ${stage} round ${round()} -->`;
    const text = existsSync(path) ? readFileSync(path, 'utf8') : '';
    if (text.includes(marker)) continue;
    if (text === '') {
      mkdirSync(dirname(path), { recursive: true });
      writeFileSync(path, '# The answers\n\nWord for word, as given, written by the workflow and never by an agent.\n');
    }
    const n = (readFileSync(path, 'utf8').match(/^## Round \d+\s*$/gm) ?? []).length + 1;
    appendFileSync(path, `\n## Round ${n}\n\n${marker}\n\n### Asked\n\n${input('asked')}\n\n### Answered\n\n${answer}\n`);
    logged.push(path);
  }
  if (features.length === 0) throw new Error('the answer names no feature to log it for');
  emit({ logged, answer });
}

function commit(): void {
  // The frozen set's named files (the lint configuration, the files app.yaml names,
  // docs/foundation.json and docs/deploy.json): a change to one is the requirements' too.
  const read = spawnSync('python3', [gate('frozen.py'), 'paths'], { encoding: 'utf8' });
  if (read.status !== 0) throw new Error(`frozen.py paths fails: ${read.stdout}${read.stderr}`);
  const lint = JSON.parse(read.stdout) as string[];
  // Not trimmed: a porcelain line starts with its status columns, a space among them.
  // -z: names as they are (no quoting of spaces), a rename's new name then its old one.
  const entries = execFileSync('git', ['status', '--porcelain', '-z', '--untracked-files=all'], { encoding: 'utf8' }).split('\0');
  const names: string[] = [];
  for (let i = 0; i < entries.length; i++) {
    const line = entries[i];
    if (line.length <= 3) continue;
    names.push(line.slice(3));
    if (line[0] === 'R' || line[0] === 'C') names.push(entries[++i]);
  }
  const changed = names
    .filter(path => path.startsWith('docs/') || path === '.alint.yml' || lint.includes(path))
    .filter(path => path !== 'docs/frozen.json');
  if (changed.length > 0) {
    mkdirSync('tests', { recursive: true });
    appendFileSync(
      'tests/changes.md',
      `requirements: the ${input('role')}'s answer in round ${round()} of this sprint changed ${changed.join(', ')}\n`
    );
  }
  for (const [what, cmd] of [
    ['the requirements and architecture forms', ['bash', gate('validate.sh'), 'requirements']],
    ['the tests\' form', ['python3', gate('tests.py'), 'static']],
  ] as const) {
    const run = spawnSync(cmd[0], cmd.slice(1), { encoding: 'utf8' });
    if (run.status !== 0) throw new Error(`after the answer, ${what} fail:\n${(run.stdout + run.stderr).slice(-4000)}`);
  }
  execFileSync('python3', [gate('frozen.py'), 'record']);
  // Committed and pushed at once (publish.py), with no hooks, to the sprint's repository; only the
  // paths the answer may change (refused when anything else is staged); run again, it commits
  // nothing twice.
  const sprint = thisIssue();
  const paths = [...changed, 'docs/frozen.json', ...(changed.length > 0 ? ['tests/changes.md'] : [])];
  execFileSync('python3', [gate('publish.py'), '--repo', `${sprint.repo.host}/${sprint.repo.path}`, 'commit',
    '-m', `clarification: the ${input('role')}'s answer`, '-m', input('asked'), '--', ...paths], { stdio: ['ignore', 'inherit', 'inherit'] });
  emit({ committed: git('rev-parse', '--short', 'HEAD'), changed, answer: input('answer') });
}

try {
  const answer = input('answer');
  if (input('mode') === 'answer') {
    emit({ answer });
  } else if (answer.trim() === '') {
    emit({ nothing: true, answer: '' });
  } else if (input('mode') === 'commit') {
    commit();
  } else {
    log(answer);
  }
} catch (error) {
  refuse(`bdd-sprint-ship record: ${error instanceof Error ? error.message : String(error)}`);
}
