/**
 * The product issue's labels, derived from what the issue carries, whatever happened
 * before: published requirements (a manifest) make it a product ticket owed a sprint, and
 * the request label `bdd-requirements` is taken off so a later add starts a new gathering.
 * Without a complete manifest nothing changes (work saved part way is not published), and
 * the request label stays for a person to see.
 */

import { emit, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { ensureLabels, setLabels } from '../../.bdd/labels.ts';
import { manifestFull, thisIssue } from '../../.bdd/tickets.ts';

function main(): void {
  const issue = thisIssue();
  const published = manifestFull(viewIssue(issue).body)?.complete === true;
  if (published) ensureLabels(issue.repo);
  const labels = published ? setLabels(issue, ['bdd-product', 'bdd-ready-for-split'], ['bdd-requirements']) : [];
  emit({ published, labels });
}

try {
  main();
} catch (error) {
  refuse(`bdd-requirements labels: ${error instanceof Error ? error.message : String(error)}`);
}
