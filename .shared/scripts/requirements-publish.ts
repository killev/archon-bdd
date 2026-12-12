/**
 * Publish the sprint order (C4) into the sprint ticket: what a requirements workflow hands its
 * ship. `.shared/gates/order.py write` writes the order from what this run changed against the
 * default branch: the files, whole, each with its sha256 (the architecture the sprint added or
 * changed, the features' requirements, the product's files the default branch lacks), the sealed
 * files the sprint's data needs changed, and the ids this sprint adds or changes that a reviewer
 * judges (`review`) or a person checks after deployment (`operator`). Every one of those files
 * goes into the ticket whole, beside the order at docs/order.yaml, replacing what the run saved
 * as it went. The manifest is then complete with the stage `requirements`, and the outcome is
 * `ready`: a run-ended binding starts the ship of this workflow's kind. Run again after it
 * published (a run stopped before its outcome was recorded), it publishes the same and ends the
 * same. A run started by hand to gather a published sprint again (`redo`, `reset`) publishes the
 * order with the revision after the one the ticket carries, when anything in it changed.
 *
 * After the order is written and before the sprint is published, what a feature interview handed
 * upward (docs/requirements/<feature>.upward.json: an answer of the owner that changes the product,
 * not only the feature; rc.23, E46) goes to the product ticket, by .shared/gates/upward.py: each
 * new entry as a round of the product owner's log (docs/requirements/product.owner.md, the owner's
 * words as the answer), as an entry of docs/requirements/plan/upward.yaml that is not settled, and
 * in one marked comment for people. bdd-split files no sprint while an entry is not settled;
 * bdd-requirements with `redo=features`, once the sprint has merged, takes the entries into the
 * feature list, and its publish settles them.
 */

import { execFileSync } from 'node:child_process';
import { existsSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { emit, input, packDir, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { manifestFull, publish, read, type Section, sprintMarker, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';
import { upsertComment } from '../pr.ts';
import type { QualifiedPr } from '../identity.ts';
import { UPWARD_MARKER, type UpwardEntry, upwardComment } from '../upward.ts';

const ORDER = 'docs/order.yaml';
const OWNER_LOG = 'docs/requirements/product.owner.md';
const UPWARD = 'docs/requirements/plan/upward.yaml';

/** The features' upward entries into the product ticket: its owner's log, its upward.yaml, a comment. */
function handUpward(sprint: number, product: QualifiedPr, features: readonly string[]): number {
  if (!features.some(f => existsSync(`docs/requirements/${f}.upward.json`))) return 0;
  const carried = read(product);
  const dir = mkdtempSync(join(tmpdir(), 'bdd-upward-'));
  const args = ['-B', join(packDir(), '.shared/gates/upward.py'), 'hand', '--sprint', String(sprint)];
  for (const [path, flag] of [[UPWARD, '--upward'], [OWNER_LOG, '--log']] as const) {
    const section = carried.find(s => s.path === path && s.kind === 'file');
    if (section === undefined) continue;
    const file = join(dir, flag.slice(2));
    writeFileSync(file, section.content);
    args.push(flag, file);
  }
  const out = JSON.parse(execFileSync('python3', [...args, ...features], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] })) as {
    new: number;
    upward: string;
    log: string;
    open: UpwardEntry[];
  };
  if (out.new > 0) {
    const before = manifestFull(retriedRead(() => viewIssue(product).body));
    publish(
      product,
      [
        { path: OWNER_LOG, kind: 'file', content: out.log },
        { path: UPWARD, kind: 'file', content: out.upward },
      ],
      { cumulative: true, complete: before?.complete ?? true }
    );
  }
  // Written again when nothing is new, so a run stopped between the two writes finishes the second.
  if (out.open.length === 0) return out.new;
  const comment = upwardComment(
    "## bdd: the owner's answers change the feature list",
    "While a sprint's requirements were gathered, the owner answered something that changes the product, not only the feature it was asked in. The owner's words are in docs/requirements/product.owner.md. bdd-split files no further sprint until the feature list takes them in: once the sprint in work has merged, start bdd-requirements on this issue with the input `redo=features`.",
    out.open
  );
  upsertComment({ kind: 'issue', ref: product }, UPWARD_MARKER, comment);
  return out.new;
}

interface OrderFile {
  readonly path: string;
  readonly sha256?: string;
  readonly unseal?: string;
}

function section(path: string, bytes: Uint8Array): Section {
  try {
    return { path, kind: 'file', content: new TextDecoder('utf-8', { fatal: true }).decode(bytes) };
  } catch {
    return { path, kind: 'file64', content: bytes };
  }
}

function main(): void {
  const sprint = thisIssue();
  const features = JSON.parse(input('features')) as string[];
  const kind = input('kind');
  if (kind !== 'foundation' && kind !== 'coding') throw new Error(`unknown sprint kind ${JSON.stringify(kind)}`);
  // The ticket as it is now must be the sprint this run gathered.
  const live = sprintMarker(retriedRead(() => viewIssue(sprint)).body);
  if (live === null || live.kind !== kind || JSON.stringify(live.features) !== JSON.stringify(features)) {
    throw new Error(`sprint ${sprint.number}'s marker no longer names this run's ${kind} sprint (${JSON.stringify(features)}); nothing is published`);
  }
  const dir = mkdtempSync(join(tmpdir(), 'bdd-order-'));
  const out = join(dir, 'order.yaml');
  // The order the ticket already carries, if any: its revision is raised when this order differs.
  const carried = read(sprint).find(section => section.path === ORDER && section.kind === 'file');
  const previous = join(dir, 'previous.yaml');
  if (carried !== undefined) writeFileSync(previous, carried.content);
  execFileSync(
    'python3',
    [
      '-B',
      join(packDir(), '.shared/gates/order.py'),
      'write',
      '--sprint', String(sprint.number),
      '--product', String(live.product),
      '--kind', kind,
      ...features.flatMap(id => ['--feature', id]),
      '--out', out,
      ...(carried !== undefined ? ['--previous', previous] : []),
    ],
    { stdio: ['ignore', 'pipe', 'inherit'] }
  );
  const orderText = readFileSync(out, 'utf8');
  const files = JSON.parse(
    execFileSync('python3', ['-c', 'import json, sys, yaml; print(json.dumps(yaml.safe_load(open(sys.argv[1]))["files"]))', out], { encoding: 'utf8' })
  ) as OrderFile[];
  // Each file whole, as the order hashes it; a sealed file the ship unseals is not carried (the
  // ship changes the default branch's own).
  const sections: Section[] = files
    .filter(file => file.sha256 !== undefined)
    .map(file => section(file.path, new Uint8Array(readFileSync(file.path))));
  sections.push({ path: ORDER, kind: 'file', content: orderText });
  // The answers handed upward first: a stop between the two writes leaves the sprint unpublished, so
  // the next run publishes it, and hands nothing twice (an answer is known by its quote).
  handUpward(sprint.number, { repo: sprint.repo, number: live.product }, features);
  const before = manifestFull(retriedRead(() => viewIssue(sprint).body));
  const progress = [...(before?.progress ?? []).filter(stage => stage !== 'requirements'), 'requirements'];
  const entries = publish(sprint, sections, { complete: true, progress });
  emit({ outcome: 'ready', number: sprint.number, sections: entries.length, features: features.length });
}

try {
  main();
} catch (error) {
  refuse(`requirements publish: ${error instanceof Error ? error.message : String(error)}`);
}
