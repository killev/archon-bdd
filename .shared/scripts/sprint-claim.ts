/**
 * A ship's first step, "take the order": claim the sprint this run is on and unpack the sprint
 * order (C4) its ticket carries, checked whole before anything is committed. Shared by both ships:
 * `kind` (input) is the kind of sprint the calling ship builds, `coding` (bdd-sprint-ship) or
 * `foundation` (bdd-foundation-ship); a ticket of the other kind is refused before anything is
 * written.
 *
 * Refuses a closed sprint, one whose requirements are not published yet (the manifest complete
 * with the stage `requirements`), and a run whose environment holds the deploy token (the token
 * lives only in ~/.bdd-pack/deploy.env, read as data by the pack's provider operations). The
 * sprint's marker names its product and features. Every section is a whole file (`file`,
 * `file64`), written to its path in the checkout (an existing tracked file is overwritten: the
 * change shows in the branch's diff and is reviewed there); a ticket from before the order (a
 * `delta`) is refused. Then `.shared/gates/order.py take` checks docs/order.yaml: this sprint's
 * own (sprint, product, kind, features), every hashed file as the order hashed it, every `unseal`
 * entry a sealed file, and the base rule: the default branch may have moved since the order was
 * gathered, but not under any file of the order. Labels the sprint `bdd-sprint-active`.
 *
 * Emits the sprint, its repository (where every commit is pushed), its kind, the base it was
 * claimed at (the checkout's HEAD, the commit the sprint branches from), the order's path and
 * revision, the files the order unseals, and the heading of the mutation step (a feature sprint
 * only).
 */

import { execFileSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { emit, input, packDir, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { ensureLabels, setLabels } from '../../.bdd/labels.ts';
import { checkoutPath, manifestFull, read, sprintMarker, thisIssue } from '../../.bdd/tickets.ts';

const BUILDER = { coding: 'bdd-sprint-ship', foundation: 'bdd-foundation-ship' } as const;
const ORDER = 'docs/order.yaml';

/** The deploy token's name, never read here but to refuse a run that has it in its environment. */
const TOKEN_NAME = ['VERCEL', 'TOKEN'].join('_');

function put(path: string, content: string | Uint8Array): void {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, content);
}

interface Taken {
  readonly base: string;
  readonly head: string;
  readonly revision: number;
  readonly unseal: string[];
}

function main(): void {
  const kind = input('kind').trim();
  if (kind !== 'coding' && kind !== 'foundation') throw new Error(`kind must be coding or foundation, not ${JSON.stringify(kind)}`);
  if ((process.env[TOKEN_NAME] ?? '') !== '') {
    throw new Error('this run has VERCEL_TOKEN in its environment: the token lives only in ~/.bdd-pack/deploy.env; restart the server without it');
  }
  const sprint = thisIssue();
  const view = viewIssue(sprint);
  if (view.state !== 'open') throw new Error(`sprint issue ${sprint.number} is closed`);
  const marker = sprintMarker(view.body);
  if (marker === null) throw new Error(`issue ${sprint.number} is no sprint: its body does not begin with a bdd:sprint marker`);
  if (marker.kind !== kind) {
    throw new Error(`sprint ${sprint.number} is the ${marker.kind} sprint, which ${BUILDER[marker.kind]} builds, not ${BUILDER[kind]}`);
  }
  // Its requirements must be published: the requirements workflow's publish completes the
  // manifest with the stage `requirements`; an amendment keeps it complete.
  const manifest = manifestFull(view.body);
  if (!(manifest?.complete === true && manifest.progress.includes('requirements'))) {
    throw new Error(`sprint ${sprint.number} carries no published order yet (its requirements workflow publishes it)`);
  }
  const sections = read(sprint);
  if (sections.length === 0) throw new Error(`sprint ${sprint.number} carries nothing`);
  const deltas = sections.filter(section => section.kind === 'delta').map(section => section.path);
  if (deltas.length > 0) {
    throw new Error(`sprint ${sprint.number} carries deltas (${deltas.join(', ')}), from before the sprint order: gather its requirements again`);
  }
  if (!sections.some(section => section.path === ORDER)) throw new Error(`sprint ${sprint.number} carries no ${ORDER}`);
  // Every path is checked before any is written: a ticket with one bad path writes nothing.
  for (const section of sections) checkoutPath(section.path);
  // No path may be a folder of another (one write would fail halfway), in any letter case.
  const lower = sections.map(section => section.path.toLowerCase());
  for (const a of lower) {
    if (lower.filter(b => b === a).length > 1) throw new Error(`the ticket names ${a} twice`);
    const clash = lower.find(b => b.startsWith(`${a}/`));
    if (clash) throw new Error(`the ticket names ${a} as a file and ${clash} below it`);
  }
  for (const section of sections) put(section.path, section.content);
  const taken = JSON.parse(
    execFileSync(
      'python3',
      [
        '-B',
        join(packDir(), '.shared/gates/order.py'),
        'take',
        '--sprint', String(sprint.number),
        '--product', String(marker.product),
        '--kind', kind,
        ...marker.features.flatMap(id => ['--feature', id]),
      ],
      { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }
    )
  ) as Taken;
  if (!/^[0-9a-f]{40}$/.test(taken.head)) throw new Error(`the checkout's HEAD is not a commit: ${taken.head}`);
  ensureLabels(sprint.repo);
  setLabels(sprint, ['bdd-sprint-active'], ['bdd-sprint-blocked']);
  emit({
    number: sprint.number,
    url: view.url,
    title: view.title,
    repo: `${sprint.repo.host}/${sprint.repo.path}`, // where every commit of the sprint is pushed
    product: marker.product,
    features: marker.features,
    feature_list: marker.features.join(','),
    kind: marker.kind,
    base: taken.head,
    order: ORDER,
    revision: taken.revision,
    unseal: taken.unseal,
    mutate: kind === 'coding' ? `Sprint #${String(sprint.number)}` : '',
  });
}

try {
  main();
} catch (error) {
  // order.py's refusal is on its stderr: carry it, not only the exit status.
  const stderr = (error as { stderr?: Buffer | string }).stderr;
  const detail = stderr ? `\n${stderr.toString().trim()}` : '';
  refuse(`take the order: ${error instanceof Error ? error.message : String(error)}${detail}`);
}
