/**
 * Read the sprint ticket this run is on: its marker names the product and the sprint's
 * features (`<!-- bdd:sprint <product> <feature>+<feature> -->`, as bdd-split filed it); the
 * label `bdd-foundation` marks the foundation sprint. Refuses a closed sprint, an issue that is
 * no sprint, and a sprint whose requirements are published already (progress `requirements`).
 */

import { emit, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { manifestFull, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

function main(): void {
  const sprint = thisIssue();
  const view = retriedRead(() => viewIssue(sprint));
  if (view.state !== 'open') throw new Error(`sprint issue ${sprint.number} is closed`);
  const marker = /^<!-- bdd:sprint (\d+) (\S+) -->/.exec(view.body);
  if (marker === null) throw new Error(`issue ${sprint.number} is no sprint: its body does not begin with a bdd:sprint marker`);
  const manifest = manifestFull(view.body);
  if (manifest?.complete === true && manifest.progress.includes('requirements')) {
    throw new Error(`sprint ${sprint.number} already carries its published requirements`);
  }
  emit({
    number: sprint.number,
    product: Number(marker[1]),
    features: marker[2].split('+'),
    foundation: view.labels.includes('bdd-foundation'),
  });
}

try {
  main();
} catch (error) {
  refuse(`bdd-sprint-requirements facts: ${error instanceof Error ? error.message : String(error)}`);
}
