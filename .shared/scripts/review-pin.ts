/**
 * Pin a review round of bdd-review-foundation or bdd-review-sprint: the commit it judges, the
 * commit it judged last, and everything the reviewer is given, copied into one folder (design
 * 1.1). Nothing an agent reads chooses any of it.
 *
 * The round's folder, `$ARTIFACTS_DIR/bdd-review/round-<n>/`, holds:
 * - `task.md`: the task text of the order's kind (.shared/tasks/), word for word what the writer
 *   was given; and the pack's fixed documents the task text names, under `docs/`;
 * - `order.yaml`: the sprint order (C4), as the ship froze it;
 * - `diff.patch`: on a first review, the change from the commit the writer started from to this
 *   head; on a later one, only the commits since the head judged last. The lock files, the
 *   pack's own records and the order's frozen files (the task itself, read whole in the
 *   checkout) are left out of it;
 * - `validation.txt`: the validation's output at this head;
 * - on a later round, `previous-report.json` (the last published report), and the writer's
 *   answers to its open findings, when the writer gave any.
 *
 * The last published set (`bdd-review/published/`, written by review-publish) is the review's
 * memory: its `reviewed-head` is the cursor. A head that does not descend from it refuses. A
 * head equal to it is a continuation with nothing changed (an engine resume of the round, plan
 * E2): the agents run again only when an amendment reopened ids or the writer answered;
 * otherwise review-collect carries the last report forward.
 *
 * It writes only under the run's artifacts, never beside the pack (plan E4).
 *
 * Bound inputs: kind (foundation | coding), order (path, default docs/order.yaml), since (the
 * commit the writer started from; empty: the order's base), validation (path), answers (path,
 * or empty), reopened (JSON list of ids).
 */

import { copyFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, refuse } from 'archon:script';
import { nodeStartCommit } from '../checkout.ts';
import { git, gitOrThrow } from '../git.ts';
import { PUBLISHED, REVIEW_DIR, REVIEWED_HEAD } from '../bdd-review.ts';

const PRINCIPLES = { foundation: 'foundation.md', coding: 'sprint.md' } as const;
/** The pack's documents each task text names as fixed (.shared/tasks/<kind>.md). */
const FIXED_DOCS = {
  foundation: ['architecture-format.md', 'tests-format.md'],
  coding: ['requirements-format.md', 'architecture-format.md', 'tests-format.md'],
} as const;
/** What the pack writes, never the writer: no reviewer judges it. */
const PACK_RECORDS = ['docs/order.yaml', 'docs/pack/frozen.json', 'docs/pack/deploy.json', 'docs/pack/foundation.json'];
const LOCK_FILES = ['package-lock.json', 'npm-shrinkwrap.json', 'yarn.lock', 'pnpm-lock.yaml', 'bun.lock', 'bun.lockb'];

type Kind = keyof typeof PRINCIPLES;

interface OrderFile {
  readonly path: string;
  readonly sha256?: string;
  readonly unseal?: string;
}

interface Order {
  readonly kind: string;
  readonly base: string;
  readonly files: readonly OrderFile[];
  readonly review: readonly string[];
  readonly operator: readonly string[];
}

const SHARED = join(import.meta.dir, '..');

function readOrder(path: string): Order {
  if (!existsSync(path)) throw new Error(`there is no sprint order at ${path}`);
  const doc = Bun.YAML.parse(readFileSync(path, 'utf8')) as Partial<Order> | null;
  if (!doc || typeof doc !== 'object') throw new Error(`${path} is not a sprint order`);
  const files = Array.isArray(doc.files) ? doc.files : [];
  const list = (value: unknown): string[] => (Array.isArray(value) ? value.map(String) : []);
  if (typeof doc.kind !== 'string' || typeof doc.base !== 'string') throw new Error(`${path} names no kind or no base`);
  return { kind: doc.kind, base: doc.base, files, review: list(doc.review), operator: list(doc.operator) };
}

function reopenedIds(text: string): string[] {
  const value: unknown = JSON.parse(text.trim() || '[]');
  if (!Array.isArray(value) || !value.every(id => typeof id === 'string')) throw new Error('reopened is not a JSON list of ids');
  return value;
}

function descends(head: string, cursor: string): boolean {
  const result = git('merge-base', '--is-ancestor', cursor, head);
  if (result.code === 0) return true;
  if (result.code === 1) return false;
  throw new Error(`could not compare ${head} with ${cursor}: ${result.stderr}`);
}

/** The diff the reviewer reads: from `from` to `head`, without what no one judges. */
function diff(from: string, head: string, order: Order): string {
  const frozen = order.files.filter(file => file.sha256 !== undefined).map(file => file.path);
  const excluded = [...PACK_RECORDS, ...frozen].map(path => `:(exclude,literal)${path}`);
  const locks = LOCK_FILES.map(name => `:(exclude,glob)**/${name}`);
  return gitOrThrow('diff', from, head, '--', '.', ...excluded, ...locks);
}

try {
  const kind = input('kind') as Kind;
  if (!(kind in PRINCIPLES)) throw new Error(`kind is foundation or coding, not ${JSON.stringify(kind)}`);
  const orderPath = input('order').trim() || 'docs/order.yaml';
  const order = readOrder(orderPath);
  if (order.kind !== kind) {
    throw new Error(`this reviewer judges ${kind} sprints; the order is a ${order.kind} sprint`);
  }
  const validation = input('validation').trim();
  if (validation === '' || !existsSync(validation)) throw new Error(`no validation output at ${JSON.stringify(validation)}`);
  const answers = input('answers').trim();
  if (answers !== '' && !existsSync(answers)) throw new Error(`the writer's answers are not at ${answers}`);
  const reopened = reopenedIds(input('reopened'));
  const head = nodeStartCommit();

  const root = join(artifactsDir(), REVIEW_DIR);
  const published = join(root, PUBLISHED);
  const cursorFile = join(published, REVIEWED_HEAD);
  const continuation = existsSync(cursorFile);
  let cursor = '';
  let round = 1;
  if (continuation) {
    cursor = readFileSync(cursorFile, 'utf8').trim();
    if (!descends(head, cursor)) {
      throw new Error(`the checkout is at ${head}, which does not descend from ${cursor}, the head judged last`);
    }
    const last = JSON.parse(readFileSync(join(published, 'report.json'), 'utf8')) as { round?: number };
    round = (last.round ?? 0) + 1;
  }
  const unchanged = continuation && cursor === head;
  const rerun = !unchanged || reopened.length > 0 || answers !== '';

  const dir = join(root, `round-${String(round)}`);
  mkdirSync(join(dir, 'docs'), { recursive: true });
  copyFileSync(join(SHARED, 'tasks', `${kind}.md`), join(dir, 'task.md'));
  for (const doc of FIXED_DOCS[kind]) copyFileSync(join(SHARED, 'docs', doc), join(dir, 'docs', doc));
  copyFileSync(orderPath, join(dir, 'order.yaml'));
  copyFileSync(validation, join(dir, 'validation.txt'));
  const since = input('since').trim() || order.base;
  writeFileSync(join(dir, 'diff.patch'), `${diff(continuation ? cursor : since, head, order)}\n`);
  if (continuation) copyFileSync(join(published, 'report.json'), join(dir, 'previous-report.json'));
  if (answers !== '') copyFileSync(answers, join(dir, 'writer-answers.md'));

  const docs = FIXED_DOCS[kind].map(doc => `\`docs/${doc}\``).join(', ');
  const given = [
    '- `task.md`: the task text, word for word what the writer was given.',
    `- ${docs}: the pack's fixed documents the task text names, which the writer was told to read.`,
    '- `order.yaml`: the sprint order. `files` is what this sprint adds or changes and what binds it; `review` lists the ids held by review; `operator` lists the ids a person checks after deployment.',
    continuation
      ? unchanged
        ? `- \`diff.patch\`: empty. The head is the one you judged last (\`${cursor}\`): the code has not changed.`
        : `- \`diff.patch\`: only what changed since the head you judged last (\`${cursor}\`). This is a later round.`
      : `- \`diff.patch\`: the whole change, from \`${since}\` to this head (this is a first review). The lock files, the pack's records and the order's frozen files are left out of the patch; they are in the checkout.`,
    continuation ? '- `previous-report.json`: your report at that head.' : '- There is no earlier report.',
    continuation ? `- The ids an amendment changed since then (reopened): ${reopened.length > 0 ? reopened.join(', ') : 'none'}.` : '',
    answers !== '' ? "- `writer-answers.md`: the writer's answers to the findings your last report left open." : '',
    '- `validation.txt`: the output of the validation at this head.',
    '- The checkout (the current folder): the code at this head. Read anything in it; change nothing.',
  ].filter(line => line !== '').join('\n');

  emit({
    kind,
    head,
    cursor,
    continuation,
    unchanged,
    rerun,
    round,
    dir,
    given,
    review_ids: order.review,
    principles: readFileSync(join(SHARED, 'principles', PRINCIPLES[kind]), 'utf8'),
    report_form: readFileSync(join(SHARED, 'principles', 'report-form.md'), 'utf8'),
    verify_text: readFileSync(join(SHARED, 'principles', 'verify.md'), 'utf8'),
  });
} catch (error) {
  refuse(`review-pin: ${error instanceof Error ? error.message : String(error)}`);
}
