/**
 * The sprint ticket's state for people, however the run ended: when its requirements are
 * published, `bdd-sprint-blocked` comes off; when the run stopped before that, the sprint is
 * labelled `bdd-sprint-blocked` and a comment says how to go on (start the stage again on the
 * sprint: it continues from what it saved).
 */

import { emit, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { upsertComment } from '../../.shared/pr.ts';
import { ensureLabels, setLabels } from '../../.bdd/labels.ts';
import { manifestFull, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

const STOP_MARKER = '<!-- bdd:sprint-requirements-stopped -->';

function main(): void {
  const sprint = thisIssue();
  const manifest = manifestFull(retriedRead(() => viewIssue(sprint).body));
  const published = manifest?.complete === true && manifest.progress.includes('requirements');
  ensureLabels(sprint.repo);
  if (published) {
    setLabels(sprint, [], ['bdd-sprint-blocked']);
  } else {
    setLabels(sprint, ['bdd-sprint-blocked'], []);
    upsertComment(
      { kind: 'issue', ref: sprint },
      STOP_MARKER,
      `${STOP_MARKER}\n\nbdd-sprint-requirements stopped before this sprint's requirements were published (saved so far: ${(manifest?.progress ?? []).join(', ') || 'nothing yet'}). Start it again on this issue; it continues from what it saved.`
    );
  }
  emit({ published });
}

try {
  main();
} catch (error) {
  refuse(`bdd-sprint-requirements labels: ${error instanceof Error ? error.message : String(error)}`);
}
