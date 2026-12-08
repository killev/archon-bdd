/**
 * bdd-foundation-ship: when the author loop ended without a passed check (a stop, or its rounds spent),
 * its last check's reason goes on the sprint issue (one comment, replaced in place). Reads the
 * check's record ($ARTIFACTS_DIR/author-check.json); a passed loop writes nothing.
 */

import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, refuse } from 'archon:script';
import { upsertComment } from '../pr.ts';
import { redact } from '../redact.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

const MARKER = '<!-- bdd:foundation-stopped -->';

function main(): void {
  const path = join(artifactsDir(), 'author-check.json');
  const check = existsSync(path)
    ? (JSON.parse(readFileSync(path, 'utf8')) as { verdict: string; stage: string; class: string; reason: string; gates: string })
    : null;
  if (check?.verdict === 'pass') {
    emit({ posted: false, verdict: 'pass' });
    return;
  }
  const body = check
    ? [
        MARKER,
        '',
        `The foundation's author loop stopped (${check.verdict === 'stop' ? 'a failure no author round can repair' : 'its rounds are spent'}), at its ${check.stage}${check.class ? ` (${check.class})` : ''}:`,
        '',
        '~~~~',
        check.reason,
        '',
        check.gates.slice(-3000),
        '~~~~',
      ].join('\n')
    : `${MARKER}\n\nThe foundation's author loop stopped before its first check; the run's log says why.`;
  upsertComment({ kind: 'issue', ref: thisIssue() }, MARKER, redact(body));
  emit({ posted: true, verdict: check?.verdict ?? 'none' });
}

try {
  main();
} catch (error) {
  refuse(`author-note: ${error instanceof Error ? error.message : String(error)}`);
}
