/**
 * Claim the sprint this run is on and unpack what its ticket carries. Shared by both build
 * workflows: `kind` (input) is the kind of sprint the calling workflow builds, `coding`
 * (bdd-sprint-ship) or `foundation` (bdd-foundation-ship); a ticket of the other kind is refused before
 * anything is written.
 *
 * Refuses a closed sprint, one with nothing in it, one whose requirements are not published yet,
 * and a run whose environment holds the deploy token (the token lives only in
 * ~/.bdd-pack/deploy.env, read as data by the pack's provider operations). The sprint's marker
 * names its product and features. `file` and `file64` sections are written to their paths in the
 * checkout (an existing tracked file is overwritten: the change shows in the branch's diff and is
 * reviewed there); each `delta` is saved under $ARTIFACTS_DIR/delta/<path>, with the default
 * branch's file (if any) under $ARTIFACTS_DIR/base/<path>, for the merge step and delta.py.
 * Labels the sprint `bdd-sprint-active`. Emits the sprint, its repository (where every commit is
 * pushed), its kind and the base it was claimed at (the checkout's HEAD, the commit the sprint
 * branches from).
 */

import { execFileSync } from 'node:child_process';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { artifactsDir, emit, input, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { ensureLabels, setLabels } from '../../.bdd/labels.ts';
import { checkoutPath, manifestFull, read, sprintMarker, thisIssue } from '../../.bdd/tickets.ts';

const BUILDER = { coding: 'bdd-sprint-ship', foundation: 'bdd-foundation-ship' } as const;

/** The deploy token's name, never read here but to refuse a run that has it in its environment. */
const TOKEN_NAME = ['VERCEL', 'TOKEN'].join('_');

function put(path: string, content: string | Uint8Array): void {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, content);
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
  // Its requirements must be published (bdd-sprint-requirements: progress `requirements`); a
  // coding sprint ticket from before that stage (no progress at all) carried them when it was filed.
  const manifest = manifestFull(view.body);
  const legacy = kind === 'coding' && manifest?.complete === true && manifest.progress.length === 0;
  if (!legacy && !(manifest?.complete === true && manifest.progress.includes('requirements'))) {
    throw new Error(`sprint ${sprint.number} carries no published requirements yet (bdd-sprint-requirements gathers them)`);
  }
  const sections = read(sprint);
  if (sections.length === 0) throw new Error(`sprint ${sprint.number} carries nothing`);
  // Every path is checked before any is written: a ticket with one bad path writes nothing.
  for (const section of sections) checkoutPath(section.path); // a delta reads its base from the checkout too
  // No path may be a folder of another (one write would fail halfway), in any letter case.
  const lower = sections.map(section => section.path.toLowerCase());
  for (const a of lower) {
    if (lower.filter(b => b === a).length > 1 && sections.filter(s => s.path.toLowerCase() === a && s.kind !== 'delta').length > 1)
      throw new Error(`the ticket names ${a} twice`);
    const clash = lower.find(b => b.startsWith(`${a}/`));
    if (clash) throw new Error(`the ticket names ${a} as a file and ${clash} below it`);
  }
  const base = execFileSync('git', ['-c', 'core.hooksPath=/dev/null', 'rev-parse', 'HEAD'], { encoding: 'utf8' }).trim();
  if (!/^[0-9a-f]{40}$/.test(base)) throw new Error(`the checkout's HEAD is not a commit: ${base}`);
  const art = artifactsDir();
  const deltas: string[] = [];
  const files: string[] = [];
  for (const section of sections) {
    if (section.kind === 'delta') {
      put(join(art, 'delta', section.path), section.content);
      if (existsSync(section.path)) put(join(art, 'base', section.path), readFileSync(section.path));
      deltas.push(section.path);
    } else {
      put(section.path, section.content);
      files.push(section.path);
    }
  }
  ensureLabels(sprint.repo);
  setLabels(sprint, ['bdd-sprint-active'], ['bdd-sprint-blocked']);
  emit({
    number: sprint.number,
    url: view.url,
    title: view.title,
    repo: `${sprint.repo.host}/${sprint.repo.path}`, // where every commit of the sprint is pushed
    product: marker.product,
    features: marker.features,
    kind: marker.kind,
    base,
    deltas,
    files,
  });
}

try {
  main();
} catch (error) {
  refuse(`sprint-claim: ${error instanceof Error ? error.message : String(error)}`);
}
