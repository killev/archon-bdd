/**
 * The sprint's labels when the run ends, however it ended: a sprint still open has stopped
 * (`bdd-sprint-blocked`; its comments say why), a closed one is done. `kind` (input) is the kind
 * of sprint the calling workflow builds: a ticket of another kind, or no sprint at all (the claim
 * refused it), keeps its labels.
 */

import { emit, input, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { setLabels } from '../../.bdd/labels.ts';
import { sprintMarker, thisIssue } from '../../.bdd/tickets.ts';

function main(): void {
  const kind = input('kind').trim();
  if (kind !== 'coding' && kind !== 'foundation') throw new Error(`kind must be coding or foundation, not ${JSON.stringify(kind)}`);
  const sprint = thisIssue();
  const view = viewIssue(sprint);
  let marker: ReturnType<typeof sprintMarker> = null;
  try {
    marker = sprintMarker(view.body);
  } catch {
    marker = null;
  }
  if (marker === null || marker.kind !== kind) {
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
  refuse(`sprint-labels: ${error instanceof Error ? error.message : String(error)}`);
}
