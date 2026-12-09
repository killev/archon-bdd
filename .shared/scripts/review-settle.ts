/**
 * Settle the round: apply the verify step's votes, carry the disputes, decide who is asked, and
 * compute the verdict from the findings alone (design 1.1): any for the writer, correct; else
 * any for a person, ask; else ready. Writes the round's `report.json` and `report.md`.
 *
 * A writer finding the verify step could not repeat, or found outside the task, becomes a note.
 * One the verify step gave no vote stands: a missing verifier never drops a finding. A finding
 * the writer answered and the reviewer kept for DISPUTE_ROUNDS rounds goes to a person as a
 * disagreement, both sides quoted (plan R2). Who is asked follows from the ids a finding quotes:
 * a decision, the architect; only rules of features, the owner.
 *
 * Bound inputs: kind, dir, round, head, joined (path), verify (the verify step's reply; empty
 * when it was skipped).
 */

import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { emit, input, refuse } from 'archon:script';
import { renderMarkdown, type Report, type Settled, settle, type Vote } from '../bdd-review.ts';

function votesOf(raw: string): Vote[] | null {
  if (raw.trim() === '') return null;
  const value = JSON.parse(raw) as { votes?: unknown };
  if (!Array.isArray(value.votes)) throw new Error('the verify step replied without votes');
  return value.votes.filter((v): v is Vote =>
    typeof v === 'object' && v !== null && typeof (v as Vote).id === 'string' &&
    typeof (v as Vote).repeated === 'boolean' && typeof (v as Vote).in_task === 'boolean');
}

try {
  const kind = input('kind') as 'foundation' | 'coding';
  const dir = input('dir');
  const report = JSON.parse(readFileSync(input('joined'), 'utf8')) as Report;
  const previousFile = join(dir, 'previous-report.json');
  const previous = existsSync(previousFile) ? (JSON.parse(readFileSync(previousFile, 'utf8')) as Settled) : null;
  const settled = settle({
    report,
    votes: votesOf(input('verify')),
    previous,
    kind,
    round: Number(input('round')),
    head: input('head'),
  });
  const json = join(dir, 'report.json');
  const md = join(dir, 'report.md');
  writeFileSync(json, `${JSON.stringify(settled, null, 2)}\n`);
  writeFileSync(md, renderMarkdown(settled, kind));
  const writer = settled.findings.filter(f => f.for === 'writer').length;
  const summary =
    settled.verdict === 'ready'
      ? `Ready: nothing shown to fail is left (round ${String(settled.round)}).`
      : settled.verdict === 'correct'
        ? `${String(writer)} finding(s) for the writer (round ${String(settled.round)}).`
        : `${String(settled.asks.length)} question(s) for a person (round ${String(settled.round)}).`;
  emit({
    verdict: settled.verdict,
    summary,
    report_json: json,
    report_md: md,
    writer_open: writer,
    asks: settled.asks,
    elsewhere: settled.elsewhere,
  });
} catch (error) {
  refuse(`review-settle: ${error instanceof Error ? error.message : String(error)}`);
}
