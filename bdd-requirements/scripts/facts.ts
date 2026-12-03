/**
 * Read the product issue this run is on and write its brief, word for word, to
 * docs/requirements/product.brief.md. Refuses a closed issue, an issue with no brief, and
 * one that already carries published requirements (its manifest).
 */

import { mkdirSync, writeFileSync } from 'node:fs';
import { emit, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { briefOf, manifestOf, thisIssue } from '../../.bdd/tickets.ts';

function main(): void {
  const issue = thisIssue();
  const view = viewIssue(issue);
  if (view.state !== 'open') throw new Error(`issue ${issue.number} is closed`);
  if (manifestOf(view.body) !== null) {
    throw new Error(`issue ${issue.number} already carries published requirements; remove its manifest section to gather them again`);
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
