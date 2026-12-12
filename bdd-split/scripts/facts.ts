/**
 * Read the product ticket this run is on. Refuses a closed ticket and one with no
 * published requirements. Refuses, saying why on the ticket, when a sprint of it is
 * still open: in the chain bdd-split starts only after `ready` or `merged`, so an open
 * sprint means something broke. Writes the files the ticket carries under
 * $ARTIFACTS_DIR/product/, at their repository paths, for sprint.py.
 *
 * One open sprint is not refused: one this router filed only in part, because a run stopped
 * between its writes (publish.ts writes the ticket and its manifest, then the `part_of` link,
 * then the `depends_on` link, then the outcome `filed`). Such a sprint names this product in
 * its marker and lacks its manifest or the second link, or holds nothing a later stage saved
 * (progress exactly `filed`); without the first link this run does not see it, and publish
 * recovers it by its marker. Its number goes to publish as `partial`, which finishes filing
 * that very ticket instead of filing another.
 *
 * The product plan's shape is checked here too (C2, both ends): the same plan_shape.py the
 * product interview's check runs. A plan that is not whole refuses, saying why on the ticket.
 *
 * An answer a sprint's feature interview handed upward and the feature list has not taken in yet
 * (docs/requirements/plan/upward.yaml, an entry not settled: rc.23, E46) refuses too, saying why on
 * the ticket: the next sprint is not filed on a list the owner changed.
 */

import { spawnSync } from 'node:child_process';
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { artifactsDir, emit, item, packDir, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { upsertComment } from '../../.shared/pr.ts';
import { manifestFull, read, sprintMarker, thisIssue } from '../../.bdd/tickets.ts';

const STOP_MARKER = '<!-- bdd:split-stopped -->';
const SHAPE_MARKER = '<!-- bdd:split-plan-shape -->';
const UPWARD_MARKER = '<!-- bdd:split-upward -->';

function issueNumber(key: string): number | null {
  const number = Number(/^issue-(\d+)$/.exec(key)?.[1]);
  return Number.isInteger(number) && number > 0 ? number : null;
}

/** Whether the open sprint's ticket shows that the filing of it did not finish. */
function partlyFiled(body: string, product: number, dependsOn: boolean): boolean {
  let marker;
  try {
    marker = sprintMarker(body);
  } catch {
    return false; // not a marker this router writes: an open sprint like any other
  }
  if (marker === null || marker.product !== product) return false;
  // Filing writes the ticket's first manifest, then the links, then records `filed`. A ticket
  // that holds nothing but what filing wrote (progress exactly `filed`) may have stopped after
  // its links and before its outcome, so the requirements stage never started: it is filed
  // again in the same way, which writes nothing and records `filed`. Should that stage be
  // running already, the second start queues behind it and its facts refuse a sprint whose
  // requirements are published.
  const manifest = manifestFull(body);
  if (manifest === null || !dependsOn) return true;
  return manifest.complete && manifest.progress.length === 1 && manifest.progress[0] === 'filed';
}

function main(): void {
  const issue = thisIssue();
  const view = viewIssue(issue);
  if (view.state !== 'open') throw new Error(`product issue ${issue.number} is closed`);
  if (manifestFull(view.body)?.complete !== true) {
    throw new Error(`product issue ${issue.number} carries no published requirements (only work saved part way, or none)`);
  }
  const sections = read(issue);
  if (sections.length === 0) throw new Error(`product issue ${issue.number} carries no published requirements`);

  const onItem = item();
  if (onItem === null && view.labels.includes('bdd-in-delivery')) {
    throw new Error(`product issue ${issue.number} has a sprint in delivery (bdd-in-delivery), and this run is on no item to see which`);
  }
  const active = (onItem?.links ?? []).filter(link => !('ended' in link && link.ended));
  const sprints = active.filter(link => link.kind === 'part_of' && link.direction === 'incoming');
  const waitsOn = new Set(
    active.filter(link => link.kind === 'depends_on' && link.direction === 'outgoing').map(link => link.other.key)
  );
  let partial: number | null = null;
  for (const link of sprints) {
    const number = issueNumber(link.other.key);
    if (number === null) continue;
    const sprint = viewIssue({ repo: issue.repo, number });
    if (sprint.state !== 'open') continue;
    if (partial === null && partlyFiled(sprint.body, issue.number, waitsOn.has(link.other.key))) {
      partial = number;
      continue;
    }
    const why = `bdd-split stopped: sprint #${number} of this product is still open. A new sprint is filed only after the open one merges; see that sprint's own comments for why it stopped.`;
    upsertComment({ kind: 'issue', ref: issue }, STOP_MARKER, `${STOP_MARKER}\n\n${why}`);
    throw new Error(why);
  }

  const dir = join(artifactsDir(), 'product');
  for (const section of sections) {
    if (section.kind === 'delta') continue;
    const path = join(dir, section.path);
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, section.content);
  }
  const upward = spawnSync('python3', ['-B', join(packDir(), '.shared/gates/upward.py'), 'open', dir], { encoding: 'utf8' });
  if (upward.status !== 0) {
    const found = (upward.stdout || upward.stderr || `upward.py exited ${upward.status}`).trim();
    const why = `bdd-split stopped: the owner answered, in a sprint's requirements, something that changes the feature list, and the list does not take it in yet:\n\n${found}\n\nStart bdd-requirements on this issue with \`redo=features\`: the product interview reads the owner's words in docs/requirements/product.owner.md, and once the owner approves the list, bdd-split files the next sprint.`;
    upsertComment({ kind: 'issue', ref: issue }, UPWARD_MARKER, `${UPWARD_MARKER}\n\n${why}`);
    throw new Error(why);
  }
  const shape = spawnSync('python3', ['-B', join(packDir(), '.shared/gates/plan_shape.py'), '--strict', dir], { encoding: 'utf8' });
  if (shape.status !== 0) {
    const found = (shape.stdout || shape.stderr || `plan_shape.py exited ${shape.status}`).trim();
    const why = `bdd-split stopped: the product plan this ticket carries is not whole:\n\n${found}\n\nRun bdd-requirements on this issue again (with \`redo\`) to fix the feature list.`;
    upsertComment({ kind: 'issue', ref: issue }, SHAPE_MARKER, `${SHAPE_MARKER}\n\n${why}`);
    throw new Error(why);
  }
  emit({ number: issue.number, url: view.url, title: view.title, product: dir, sprint: join(artifactsDir(), 'sprint'), partial });
}

try {
  main();
} catch (error) {
  refuse(`bdd-split facts: ${error instanceof Error ? error.message : String(error)}`);
}
