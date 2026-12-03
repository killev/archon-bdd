/**
 * The sprint's labels when the run ends, however it ended: a sprint still open has
 * stopped (`bdd-sprint-blocked`; its comments say why), a closed one is done.
 */

import { emit, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { setLabels } from '../../.bdd/labels.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

function main(): void {
  const sprint = thisIssue();
  const open = viewIssue(sprint).state === 'open';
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
