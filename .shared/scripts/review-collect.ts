/**
 * Read the round's report (bdd-review-foundation: `review`; bdd-review-sprint: `use` and `break`,
 * joined with their ids kept apart), refuse what the design refuses, and say whether the verify
 * step has anything to repeat.
 *
 * - A reviewer that says the machine is broken (`stopped`) ends the run with that reason: a
 *   technical stop, never a question (principle 6 of the feature reviewer; a dead browser).
 * - A `not met` line that names no finding of the report is refused (design 1.1), and so is a
 *   report in which an id of the order's `review` list has no line: an id left out would
 *   otherwise read as nothing shown to fail.
 * - A round the pin judged unchanged, with nothing reopened and no answer (no agent ran), carries
 *   the last published report forward as this round's.
 *
 * Bound inputs: kind, dir (the round's folder), rerun ("true" | "false"), review_ids (the
 * order's `review` list, JSON), and the replies:
 * review (foundation), use and break (coding); a skipped one is empty.
 */

import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { emit, input, refuse } from 'archon:script';
import { joinReports, parseReport, type Report, unbackedNotMet } from '../bdd-review.ts';

try {
  const kind = input('kind');
  const dir = input('dir');
  const previousFile = join(dir, 'previous-report.json');
  const previous = existsSync(previousFile) ? (JSON.parse(readFileSync(previousFile, 'utf8')) as Report) : null;
  let report: Report;
  if (input('rerun') !== 'true') {
    if (!previous) throw new Error('no agent ran and there is no earlier report to carry forward');
    report = { ...previous, answers: [], stopped: '' };
  } else if (kind === 'foundation') {
    report = joinReports([{ prefix: '', report: parseReport(input('review'), 'review') }], new Set());
  } else if (kind === 'coding') {
    const previousIds = new Set((previous?.findings ?? []).map(f => f.id));
    const parts = [
      { prefix: 'U', raw: input('use'), label: 'use' },
      { prefix: 'B', raw: input('break'), label: 'break' },
    ].filter(p => p.raw.trim() !== '');
    if (parts.length === 0) throw new Error('neither use nor break replied');
    report = joinReports(parts.map(p => ({ prefix: p.prefix, report: parseReport(p.raw, p.label) })), previousIds);
  } else {
    throw new Error(`kind is foundation or coding, not ${JSON.stringify(kind)}`);
  }
  if (report.stopped !== '') throw new Error(`the machine is broken, not the product: ${report.stopped}`);
  if (input('rerun') === 'true') {
    const asked = JSON.parse(input('review_ids') || '[]') as string[];
    const lines = new Set(report.review_ids.map(line => line.id));
    const missing = asked.filter(id => !lines.has(id));
    if (missing.length > 0) throw new Error(`the report gives no line for ${missing.join(', ')} of the order's review list`);
  }
  const unbacked = unbackedNotMet(report);
  if (unbacked.length > 0) {
    throw new Error(`the report marks ${unbacked.join(', ')} not met and names no finding that shows it`);
  }
  const joined = join(dir, 'joined.json');
  writeFileSync(joined, `${JSON.stringify(report, null, 2)}\n`);
  const forWriter = report.findings.filter(f => f.for === 'writer');
  emit({
    joined,
    writer_open: forWriter.length > 0,
    writer_findings: JSON.stringify(forWriter.map(({ id, where, shows, expected }) => ({ id, where, shows, expected })), null, 2),
  });
} catch (error) {
  refuse(`review-collect: ${error instanceof Error ? error.message : String(error)}`);
}
