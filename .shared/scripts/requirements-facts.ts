/**
 * Read the sprint ticket this run is on: its marker names the product, the sprint's kind and
 * its features (`<!-- bdd:sprint <product> @foundation -->` for the foundation, which carries
 * no feature; `<!-- bdd:sprint <product> <feature>+<feature> -->` for a coding sprint, as
 * bdd-split filed it; .bdd/tickets.ts reads both). Refuses a closed sprint, an issue that is no
 * sprint, and a sprint whose requirements are published already (progress `requirements`).
 * Each requirements workflow reads only its own kind (input `expect`): bdd-foundation-requirements
 * the foundation, bdd-sprint-requirements a coding sprint; the other kind is refused (C3).
 */

import { emit, input, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { manifestFull, sprintMarker, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

function main(): void {
  const sprint = thisIssue();
  const view = retriedRead(() => viewIssue(sprint));
  if (view.state !== 'open') throw new Error(`sprint issue ${sprint.number} is closed`);
  const marker = sprintMarker(view.body);
  if (marker === null) throw new Error(`issue ${sprint.number} is no sprint: its body does not begin with a bdd:sprint marker`);
  const expect = input('expect');
  if (marker.kind !== expect) throw new Error(`sprint ${sprint.number} is a ${marker.kind} sprint; this workflow gathers the requirements of a ${expect} sprint only`);
  const manifest = manifestFull(view.body);
  if (manifest?.complete === true && manifest.progress.includes('requirements')) {
    // A run stopped after publishing and before its outcome was recorded goes on by resuming
    // that run (`archon workflow resume`): its publish runs again, writes the same and ends the
    // same. A new run cannot tell whether the build already started, so it starts none.
    throw new Error(`sprint ${sprint.number} already carries its published requirements; if the run that published them stopped before it ended, resume that run`);
  }
  emit({
    number: sprint.number,
    product: marker.product,
    kind: marker.kind,
    features: marker.features,
  });
}

try {
  main();
} catch (error) {
  refuse(`requirements facts: ${error instanceof Error ? error.message : String(error)}`);
}
