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
 * same.
 */

import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { emit, input, packDir, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { manifestFull, publish, type Section, sprintMarker, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

const ORDER = 'docs/order.yaml';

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
  const out = join(mkdtempSync(join(tmpdir(), 'bdd-order-')), 'order.yaml');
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
