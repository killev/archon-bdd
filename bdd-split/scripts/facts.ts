/**
 * Read the product ticket this run is on. Refuses a closed ticket and one with no
 * published requirements. Refuses, saying why on the ticket, when a sprint of it is
 * still open: in the chain bdd-split starts only after `ready` or `merged`, so an open
 * sprint means something broke. Writes the files the ticket carries under
 * $ARTIFACTS_DIR/product/, at their repository paths, for sprint.py.
 */

import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { artifactsDir, emit, item, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { upsertComment } from '../../.shared/pr.ts';
import { manifestFull, read, thisIssue } from '../../.bdd/tickets.ts';

const STOP_MARKER = '<!-- bdd:split-stopped -->';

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
  const sprints = (onItem?.links ?? []).filter(
    link => link.kind === 'part_of' && link.direction === 'incoming' && !('ended' in link && link.ended)
  );
  for (const link of sprints) {
    const number = Number(/^issue-(\d+)$/.exec(link.other.key)?.[1]);
    if (!Number.isInteger(number)) continue;
    if (viewIssue({ repo: issue.repo, number }).state === 'open') {
      const why = `bdd-split stopped: sprint #${number} of this product is still open. A new sprint is filed only after the open one merges; see that sprint's own comments for why it stopped.`;
      upsertComment({ kind: 'issue', ref: issue }, STOP_MARKER, `${STOP_MARKER}\n\n${why}`);
      throw new Error(why);
    }
  }

  const dir = join(artifactsDir(), 'product');
  for (const section of sections) {
    if (section.kind === 'delta') continue;
    const path = join(dir, section.path);
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, section.content);
  }
  emit({ number: issue.number, url: view.url, title: view.title, product: dir, sprint: join(artifactsDir(), 'sprint') });
}

try {
  main();
} catch (error) {
  refuse(`bdd-split facts: ${error instanceof Error ? error.message : String(error)}`);
}
