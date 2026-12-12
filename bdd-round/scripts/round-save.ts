/**
 * The round's ticket save (bdd-round, nodes `save_answer` and `save`): the files of a turn into
 * the ticket, before anything is committed (C6). Two ways, chosen by the turn (`mode`):
 *
 * - `checkpoint`, an interview's save (as `.shared/scripts/checkpoint.ts` saves without a stage):
 *   every file new or changed in the checkout (outside .archon/), or only the `paths` given,
 *   published cumulatively, the brief with them; a file the manifest lists that is gone leaves it.
 *   It never fails the run: a forge error is reported and the next save carries the same files.
 *   `save_answer` saves the answer's log this way at once, beside the writer's turn, so a run
 *   cancelled while the writer works keeps the answer in the ticket.
 * - `amend`, an answer's turn in a delivery or the tests (as `.shared/scripts/amend-save.ts`): the
 *   amended order and the files the answer changed (`paths`, required), keeping the manifest's
 *   `complete` and `progress`; it fails the run when it cannot be written.
 *
 * Inputs (with:): mode, paths (space-separated, from the repository root), number (the issue,
 * when the run is on no item).
 */

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { emit, input, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { manifestFull, publish, type Section, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

const BRIEF = 'docs/requirements/product.brief.md';

function section(path: string): Section {
  const bytes = new Uint8Array(readFileSync(path));
  try {
    return { path, kind: 'file', content: new TextDecoder('utf-8', { fatal: true }).decode(bytes) };
  } catch {
    return { path, kind: 'file64', content: bytes };
  }
}

/** The files this run added or changed, as they are now (a file it deleted is not saved). */
function changedFiles(): string[] {
  const out = execFileSync('git', ['ls-files', '-z', '--others', '--modified', '--exclude-standard'], { encoding: 'utf8' });
  return [...new Set(out.split('\0'))].filter(path => path !== '' && existsSync(path) && !path.startsWith('.archon/'));
}

function checkpoint(): void {
  try {
    const issue = thisIssue();
    const before = manifestFull(retriedRead(() => viewIssue(issue).body));
    const given = input('paths').trim();
    const files = (given === '' ? changedFiles() : given.split(/\s+/).filter(path => existsSync(path))).filter(
      path => !path.startsWith('.archon/')
    );
    if (!files.includes(BRIEF) && existsSync(BRIEF)) files.unshift(BRIEF);
    const progress = [...(before?.progress ?? [])];
    const remove = (before?.entries ?? []).map(entry => entry.path).filter(path => path !== BRIEF && !existsSync(path));
    const entries = publish(issue, [...new Set(files)].sort().map(section), { cumulative: true, complete: false, progress, remove });
    emit({ mode: 'checkpoint', saved: files.length, removed: remove.length, entries: entries.length });
  } catch (error) {
    const why = `bdd round-save: ${error instanceof Error ? error.message : String(error)}`;
    console.error(`${why} (not saved this time; the next save carries these files)`);
    emit({ mode: 'checkpoint', saved: 0, removed: 0, entries: 0, error: why });
  }
}

function amend(): void {
  try {
    const paths = [...new Set(input('paths').trim().split(/\s+/).filter(Boolean))].sort();
    if (paths.length === 0) throw new Error('the amendment names no file to save');
    const missing = paths.filter(path => !existsSync(path));
    if (missing.length > 0) throw new Error(`the amendment names files that are not there: ${missing.join(', ')}`);
    const issue = thisIssue();
    const before = manifestFull(retriedRead(() => viewIssue(issue).body));
    if (before === null) throw new Error(`sprint ${String(issue.number)} has no manifest to amend`);
    const entries = publish(issue, paths.map(section), { cumulative: true, complete: before.complete, progress: before.progress });
    emit({ mode: 'amend', saved: paths.length, removed: 0, entries: entries.length });
  } catch (error) {
    refuse(`bdd round-save (amend): ${error instanceof Error ? error.message : String(error)}`);
  }
}

const mode = input('mode').trim();
if (mode === 'checkpoint') checkpoint();
else if (mode === 'amend') amend();
else refuse(`bdd round-save: mode is checkpoint or amend, not ${JSON.stringify(mode)}`);
