/**
 * The bdd package's labels (the pack's .shared/docs/README.md, "Labels"): created when a repository
 * lacks them, then added and removed one at a time, so labels other writers set survive.
 */

import { forge } from 'archon:script';
import type { QualifiedPr } from '../.shared/identity.ts';
import { viewIssue } from '../.shared/issue.ts';
import { retriedRead, retriedWrite } from './retry.ts';

export const BDD_LABELS: Record<string, { color: string; description: string }> = {
  'bdd-requirements': { color: '5319e7', description: 'Starts bdd-requirements on this issue: it holds the brief' },
  'bdd-product': { color: '0e8a16', description: 'A product ticket' },
  'bdd-ready-for-split': { color: 'fbca04', description: 'A sprint is owed' },
  'bdd-in-delivery': { color: '1d76db', description: 'A sprint is open' },
  'bdd-sprint': { color: 'c5def5', description: 'A sprint ticket' },
  'bdd-sprint-active': { color: '0052cc', description: 'bdd-sprint-ship is working on this sprint' },
  'bdd-sprint-blocked': { color: 'd93f0b', description: 'The sprint stopped; its comment says why' },
  'bdd-foundation': { color: 'bfd4f2', description: 'The foundation sprint: no feature; bdd-foundation-ship builds it' },
};

export function ensureLabels(repo: QualifiedPr['repo']): void {
  const names = (): Set<string> => new Set(forge('repo.labels.list', { repo }).labels.map(label => label.name));
  const present = retriedRead(names);
  for (const [name, spec] of Object.entries(BDD_LABELS)) {
    if (!present.has(name)) retriedWrite(() => void forge('repo.label.ensure', { repo, name, ...spec }), () => names().has(name));
  }
}

/** Add `add` and remove `remove` on the issue; labels not named are left as they are. */
export function setLabels(issue: QualifiedPr, add: readonly string[], remove: readonly string[]): string[] {
  const labels = (): Set<string> => new Set(viewIssue(issue).labels);
  const current = retriedRead(labels);
  const subject = { kind: 'issue', ref: issue } as const;
  for (const name of add.filter(label => !current.has(label))) {
    retriedWrite(() => void forge('workitem.label.add', { subject, name }), () => labels().has(name));
  }
  for (const name of remove.filter(label => current.has(label))) {
    retriedWrite(() => void forge('workitem.label.remove', { subject, name }), () => !labels().has(name));
  }
  return [...new Set([...current, ...add])].filter(label => !remove.includes(label)).sort();
}
