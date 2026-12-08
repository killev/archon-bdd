/**
 * The amendment's save in bdd-deliver and bdd-tests (C6: save before commit): the amended order and the files the answer
 * changed, into the sprint ticket, so a new run takes the order as amended. Unlike the
 * interviews' checkpoint, the ticket keeps its manifest's `complete` and `progress` as they were:
 * a ship takes a sprint only from a complete ticket (sprint-claim.ts), and an amendment changes
 * what the ticket holds, not whether its requirements are published.
 *
 * Safe to run twice: a section whose content the manifest already holds is not written again.
 *
 * Bound input: paths (space-separated, from the repository root).
 */

import { existsSync, readFileSync } from 'node:fs';
import { emit, input, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { manifestFull, publish, type Section, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

function section(path: string): Section {
  const bytes = new Uint8Array(readFileSync(path));
  try {
    return { path, kind: 'file', content: new TextDecoder('utf-8', { fatal: true }).decode(bytes) };
  } catch {
    return { path, kind: 'file64', content: bytes };
  }
}

try {
  const paths = [...new Set(input('paths').trim().split(/\s+/).filter(Boolean))].sort();
  if (paths.length === 0) throw new Error('the amendment names no file to save');
  const missing = paths.filter(path => !existsSync(path));
  if (missing.length > 0) throw new Error(`the amendment names files that are not there: ${missing.join(', ')}`);
  const issue = thisIssue();
  const before = manifestFull(retriedRead(() => viewIssue(issue).body));
  if (before === null) throw new Error(`sprint ${String(issue.number)} has no manifest to amend`);
  const entries = publish(issue, paths.map(section), {
    cumulative: true,
    complete: before.complete,
    progress: before.progress,
  });
  emit({ saved: paths.length, entries: entries.length, complete: before.complete });
} catch (error) {
  refuse(`amend-save: ${error instanceof Error ? error.message : String(error)}`);
}
