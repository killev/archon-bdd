/**
 * The sprint's labels when the run ends, however it ended: a sprint still open has
 * stopped (`bdd-sprint-blocked`; its comments say why), a closed one is done. A ticket that is
 * no coding sprint (the claim refused it) keeps its labels.
 */

import { emit, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { setLabels } from '../../.bdd/labels.ts';
import { sprintMarker, thisIssue } from '../../.bdd/tickets.ts';

function main(): void {
  const sprint = thisIssue();
  const view = viewIssue(sprint);
  // A run on a ticket the claim refused as no coding sprint (the foundation is bdd-foundation's)
  // leaves its labels alone.
  let marker: ReturnType<typeof sprintMarker> = null;
  try {
    marker = sprintMarker(view.body);
  } catch {
    marker = null;
  }
  if (marker === null || marker.kind !== 'coding') {
    emit({ open: view.state === 'open', labels: [...view.labels].sort() });
    return;
  }
  const open = view.state === 'open';
  const labels = open
    ? setLabels(sprint, ['bdd-sprint-blocked'], ['bdd-sprint-active'])
    : setLabels(sprint, [], ['bdd-sprint-active', 'bdd-sprint-blocked']);
  emit({ open, labels });
}

try {
  main();
} catch (error) {
  refuse(`bdd-ship labels: ${error instanceof Error ? error.message : String(error)}`);
}
