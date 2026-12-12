/**
 * Read the product issue this run is on and write its brief, word for word, to
 * docs/requirements/product.brief.md. Refuses a closed issue, an issue with no brief, and
 * one that already carries published requirements (a complete manifest). Work an earlier
 * run saved part way (a manifest with `complete: false`) is for `restore` to continue.
 *
 * One published ticket is taken: one whose docs/requirements/plan/upward.yaml holds an entry not
 * settled (an answer a sprint's feature interview handed upward; rc.23, E46), in a run started
 * with `redo=features`, and only once no sprint of the product is open: a feature the sprint in work
 * delivers keeps its scope (plan_shape.py), so the list is changed after its merge. The product
 * interview then takes the owner's words into the feature list, and the publish settles the entries.
 */

import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { emit, input, packDir, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { openSprints } from '../../.shared/open-sprints.ts';
import { briefOf, manifestFull, read, thisIssue } from '../../.bdd/tickets.ts';

const UPWARD = 'docs/requirements/plan/upward.yaml';

/** The entries of the ticket's upward.yaml that are not settled, one line each (by upward.py). */
function unsettled(issue: ReturnType<typeof thisIssue>): string[] {
  const section = read(issue).find(s => s.path === UPWARD && s.kind === 'file');
  if (section === undefined) return [];
  const product = mkdtempSync(join(tmpdir(), 'bdd-upward-'));
  mkdirSync(join(product, 'docs/requirements/plan'), { recursive: true });
  writeFileSync(join(product, UPWARD), section.content);
  const r = spawnSync('python3', ['-B', join(packDir(), '.shared/gates/upward.py'), 'open', product], { encoding: 'utf8' });
  if (r.status === 0) return [];
  if (r.status !== 1) throw new Error(`upward.py open: ${(r.stderr || r.stdout).trim()}`);
  return r.stdout.trim().split('\n');
}

function main(): void {
  const issue = thisIssue();
  const view = viewIssue(issue);
  if (view.state !== 'open') throw new Error(`issue ${issue.number} is closed`);
  if (manifestFull(view.body)?.complete === true) {
    const open = unsettled(issue);
    const redo = input('redo').split(/[\s,]+/).includes('features');
    if (open.length === 0) {
      throw new Error(`issue ${issue.number} already carries published requirements; remove its manifest section to gather them again`);
    }
    if (!redo) {
      throw new Error(
        `issue ${issue.number} carries published requirements and an answer of the owner, given in a sprint, that the feature list has not taken in yet (${open.join('; ')}): start this workflow again with the input redo=features`
      );
    }
    const sprint = openSprints(issue, view.labels).open[0];
    if (sprint !== undefined) {
      throw new Error(`issue ${issue.number}: sprint ${sprint.number} is still open; start this again with redo=features once it has merged`);
    }
  }
  const brief = briefOf(view.body);
  if (brief === '') throw new Error(`issue ${issue.number} has no brief in its body`);
  mkdirSync('docs/requirements', { recursive: true });
  writeFileSync('docs/requirements/product.brief.md', `${brief}\n`);
  emit({ number: issue.number, url: view.url, title: view.title });
}

try {
  main();
} catch (error) {
  refuse(`bdd-requirements facts: ${error instanceof Error ? error.message : String(error)}`);
}
