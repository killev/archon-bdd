/**
 * A product's sprints that are still open, found from the product's item: the sprints linked to it
 * as `part_of` (incoming, not ended) whose issue is open, and the items it `depends_on` (outgoing).
 * bdd-split reads them to file no sprint beside an open one; bdd-requirements, to settle no answer
 * handed upward before the sprint in work has merged (rc.23, E46).
 */

import { item } from 'archon:script';
import { viewIssue } from './issue.ts';
import type { QualifiedPr } from './identity.ts';

export interface OpenSprint {
  readonly number: number;
  readonly key: string;
  readonly body: string;
}

function issueNumber(key: string): number | null {
  const number = Number(/^issue-(\d+)$/.exec(key)?.[1]);
  return Number.isInteger(number) && number > 0 ? number : null;
}

export function openSprints(product: QualifiedPr, labels: readonly string[]): { open: OpenSprint[]; waitsOn: Set<string> } {
  const onItem = item();
  if (onItem === null && labels.includes('bdd-in-delivery')) {
    throw new Error(`product issue ${product.number} has a sprint in delivery (bdd-in-delivery), and this run is on no item to see which`);
  }
  const active = (onItem?.links ?? []).filter(link => !('ended' in link && link.ended));
  const waitsOn = new Set(
    active.filter(link => link.kind === 'depends_on' && link.direction === 'outgoing').map(link => link.other.key)
  );
  const open: OpenSprint[] = [];
  for (const link of active.filter(l => l.kind === 'part_of' && l.direction === 'incoming')) {
    const number = issueNumber(link.other.key);
    if (number === null) continue;
    const sprint = viewIssue({ repo: product.repo, number });
    if (sprint.state === 'open') open.push({ number, key: link.other.key, body: sprint.body });
  }
  return { open, waitsOn };
}
