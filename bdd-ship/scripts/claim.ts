/**
 * Claim the sprint this run is on and unpack what its ticket carries.
 *
 * Refuses a closed sprint and one with nothing in it. The sprint's marker names its
 * product and features. `file` and `file64` sections are written to their paths in the
 * checkout; each `delta` is saved under $ARTIFACTS_DIR/delta/<path>, with the default
 * branch's file (if any) under $ARTIFACTS_DIR/base/<path>, for the merge step and
 * delta.py. Labels the sprint `bdd-sprint-active`.
 */

import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { artifactsDir, emit, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { ensureLabels, setLabels } from '../../.bdd/labels.ts';
import { read, thisIssue } from '../../.bdd/tickets.ts';

function put(path: string, content: string | Uint8Array): void {
  mkdirSync(dirname(path), { recursive: true });
  writeFileSync(path, content);
}

function main(): void {
  const sprint = thisIssue();
  const view = viewIssue(sprint);
  if (view.state !== 'open') throw new Error(`sprint issue ${sprint.number} is closed`);
  const marker = /^<!-- bdd:sprint (\d+) (\S+) -->/.exec(view.body);
  if (marker === null) throw new Error(`issue ${sprint.number} is no sprint: its body does not begin with a bdd:sprint marker`);
  const sections = read(sprint);
  if (sections.length === 0) throw new Error(`sprint ${sprint.number} carries nothing`);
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
    product: Number(marker[1]),
    features: marker[2].split('+'),
    foundation: view.labels.includes('bdd-foundation'),
    deltas,
    files,
  });
}

try {
  main();
} catch (error) {
  refuse(`bdd-ship claim: ${error instanceof Error ? error.message : String(error)}`);
}
