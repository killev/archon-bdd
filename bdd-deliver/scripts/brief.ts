/**
 * The writer's input for this round (plan, "the writer's input, two texts"): on the first round
 * the task text of the order's kind and the order; on a later round the same, with what the last
 * round left (the last published report, or the failing validation's output, which a round
 * carries through a round with no review), and the ids an answer changed. The two texts are
 * `bdd-deliver/texts/first.md` and `again.md`; the task text is `.shared/tasks/<kind>.md`, word for
 * word what the reviewer of the kind is given.
 *
 * Bound inputs: round, kind, dir (the round's folder), order (path), repo (<host>/<owner>/<name>),
 * report (the last published report, Markdown; empty when none), validation (the last failing
 * validation's output; empty when the last round's passed), reopened (JSON list of ids an answer
 * changed this round), logged (JSON list of the answer logs this round wrote into).
 */

import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, packDir, refuse } from 'archon:script';

const HERE = import.meta.dir;
const TASKS = join(HERE, '..', '..', '.shared', 'tasks');
const TEXTS = join(HERE, '..', 'texts');
/** The pack's documents each task text names as fixed (as review-pin gives the reviewer). */
const FIXED_DOCS: Record<string, readonly string[]> = {
  foundation: ['architecture-format.md'],
  coding: ['requirements-format.md', 'architecture-format.md', 'tests-format.md'],
};

const list = (raw: string): string[] => {
  const value: unknown = JSON.parse(raw.trim() || '[]');
  if (!Array.isArray(value)) throw new Error(`not a JSON list: ${raw}`);
  return value.map(String);
};

function left(report: string, validation: string, reopened: string[], logged: string[]): string {
  const parts: string[] = [];
  if (validation !== '') {
    parts.push(`- The pack's validation failed at the last head; its output is \`${validation}\`. A round whose validation fails has no review, so it is the first thing to fix.`);
  }
  if (report !== '') {
    parts.push(`- The last review's report is \`${report}\`: its open findings for the writer are yours to fix or decline. Its notes and its list of what is checked elsewhere are not work for you.`);
  }
  if (reopened.length > 0) {
    parts.push(`- A person answered a question this delivery asked; the answer is in ${logged.map(l => `\`${l}\``).join(', ')}, word for word, and has been applied to the order's files. It changed ${reopened.join(', ')}: build to their text as it now stands.`);
  } else if (logged.length > 0) {
    parts.push(`- A person answered a question this delivery asked; the answer is in ${logged.map(l => `\`${l}\``).join(', ')}, word for word. It changed no id of the order; where it settles a finding, it is settled.`);
  }
  return parts.length > 0 ? parts.join('\n') : '- Nothing: the last round left no finding and no failing validation.';
}

try {
  const round = Number(input('round'));
  const kind = input('kind');
  const docsOf = FIXED_DOCS[kind];
  if (docsOf === undefined) throw new Error(`kind is foundation or coding, not ${JSON.stringify(kind)}`);
  const dir = input('dir');
  const pack = packDir();
  const values: Record<string, string> = {
    task: readFileSync(join(TASKS, `${kind}.md`), 'utf8').trim(),
    order: input('order').trim() || 'docs/order.yaml',
    pack,
    docs: docsOf.map(doc => `\`${pack}/.shared/docs/${doc}\``).join(', '),
    engineering: `${pack}/.shared/docs/engineering.md`,
    repo: input('repo').trim(),
    writer: join(dir, 'writer.json'),
    threads: join(artifactsDir(), 'threads.json'),
    round: String(round),
    left: left(input('report').trim(), input('validation').trim(), list(input('reopened')), list(input('logged'))),
  };
  if (values.repo === '') throw new Error('no repository to commit to (the input repo)');
  const template = readFileSync(join(TEXTS, round === 1 ? 'first.md' : 'again.md'), 'utf8');
  const work = template.replace(/\{\{(\w+)\}\}/g, (whole, name: string) => {
    const value = values[name];
    if (value === undefined) throw new Error(`the writer's text names {{${name}}}, which brief does not fill`);
    return value;
  });
  writeFileSync(join(dir, 'work.md'), work);
  emit({ work, writer: values.writer });
} catch (error) {
  refuse(`bdd-deliver brief: ${error instanceof Error ? error.message : String(error)}`);
}
