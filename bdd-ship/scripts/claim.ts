/**
 * Claim the sprint this run is on and unpack what its ticket carries.
 *
 * Refuses a closed sprint, one with nothing in it, and the foundation (a sprint with no
 * feature: bdd-foundation builds it, never bdd-ship). The sprint's marker names its product
 * and features. `file` and `file64` sections are written to their paths in the
 * checkout; each `delta` is saved under $ARTIFACTS_DIR/delta/<path>, with the default
 * branch's file (if any) under $ARTIFACTS_DIR/base/<path>, for the merge step and
 * delta.py. Labels the sprint `bdd-sprint-active`.
 */

import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { artifactsDir, emit, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { ensureLabels, setLabels } from '../../.bdd/labels.ts';
import { checkoutPath, manifestFull, read, sprintMarker, thisIssue } from '../../.bdd/tickets.ts';

function put(path: string, content: string | Uint8Array): void {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, content);
}

function main(): void {
  const sprint = thisIssue();
  const view = viewIssue(sprint);
  if (view.state !== 'open') throw new Error(`sprint issue ${sprint.number} is closed`);
  const marker = sprintMarker(view.body);
  if (marker === null) throw new Error(`issue ${sprint.number} is no sprint: its body does not begin with a bdd:sprint marker`);
  if (marker.kind !== 'coding') {
    throw new Error(`sprint ${sprint.number} is the ${marker.kind} sprint, which bdd-foundation builds, not bdd-ship`);
  }
  // Its requirements must be published (bdd-sprint-requirements: progress `requirements`); a
  // sprint ticket from before that stage (no progress at all) carried them when it was filed.
  const manifest = manifestFull(view.body);
  const legacy = manifest?.complete === true && manifest.progress.length === 0;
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
    deltas,
    files,
  });
}

try {
  main();
} catch (error) {
  refuse(`bdd-ship claim: ${error instanceof Error ? error.message : String(error)}`);
}
