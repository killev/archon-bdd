/**
 * Go on only when triage judged the sprint a contract the current code can take (READY).
 * Any other verdict stops the sprint before anything is written: the verdict, with its
 * questions or reason, goes on the sprint issue for the product owner or the architect.
 */

import { emit, input, refuse } from 'archon:script';
import { upsertComment } from '../../.shared/pr.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

const MARKER = '<!-- bdd:ship-stopped -->';

try {
  const decision = JSON.parse(input('decision')) as {
    contract: string;
    questions?: string[];
    blocked_reason?: string;
    blocked_by?: string[];
    closure?: { kind?: string; url?: string };
  };
  if (decision.contract === 'READY') {
    // The requirements and the tests are already written: the work goes straight to delivery.
    emit({ fits: true, route: 'deliver' });
  } else {
    const detail = [
      ...(decision.questions ?? []).map(q => `- ${q}`),
      decision.blocked_reason ?? '',
      ...(decision.blocked_by ?? []).map(url => `- ${url}`),
      decision.closure ? `${decision.closure.kind ?? 'closed'}: ${decision.closure.url ?? ''}` : '',
    ]
      .filter(line => line !== '')
      .join('\n');
    const why = `bdd-sprint-ship stopped before writing anything: triage judged this sprint ${decision.contract}.${detail ? `\n\n${detail}` : ''}`;
    upsertComment({ kind: 'issue', ref: thisIssue() }, MARKER, `${MARKER}\n\n${why}`);
    refuse(why);
  }
} catch (error) {
  refuse(`bdd-sprint-ship fit: ${error instanceof Error ? error.message : String(error)}`);
}
