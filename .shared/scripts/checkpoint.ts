/**
 * Save the run's work into the product ticket as it goes (the pack's .shared/docs/README.md,
 * "Saving as it goes"): every file new or changed in the checkout (outside .archon/), or only
 * the `paths` given, published cumulatively, so a run stopped at any point is continued by
 * the next one instead of starting over. With `stage`, that stage is added to the manifest's
 * progress: the next run skips it. The product brief always goes with it, so the next run can
 * tell whether the brief changed. A file the manifest lists that is gone from the checkout was
 * deleted by the run and leaves the manifest. Refuses a ticket already published in full.
 *
 * A save without a stage never fails the run: a forge error is reported and the next save
 * carries the same files. A save with a stage fails the run when it cannot be written, so a
 * stage is never taken as done when it was not saved.
 *
 * Inputs (with:): stage (optional), paths (optional, space-separated), number (the product
 * issue, when the run is on no item).
 */

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { emit, input, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { manifestFull, publish, type Section, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

const BRIEF = 'docs/requirements/product.brief.md';

/** The files this run added or changed, as they are now (a file it deleted is not saved). */
function changedFiles(): string[] {
  const out = execFileSync('git', ['ls-files', '-z', '--others', '--modified', '--exclude-standard'], { encoding: 'utf8' });
  return [...new Set(out.split('\0'))].filter(path => path !== '' && existsSync(path) && !path.startsWith('.archon/'));
}

function section(path: string): Section {
  const bytes = new Uint8Array(readFileSync(path));
  try {
    return { path, kind: 'file', content: new TextDecoder('utf-8', { fatal: true }).decode(bytes) };
  } catch {
    return { path, kind: 'file64', content: bytes };
  }
}

function main(): void {
  const issue = thisIssue();
  const before = manifestFull(retriedRead(() => viewIssue(issue).body));
  if (before !== null && before.complete) {
    throw new Error(`issue ${issue.number} is published in full already; nothing is saved into it`);
  }
  const given = input('paths').trim();
  const files = (given === '' ? changedFiles() : given.split(/\s+/).filter(path => existsSync(path))).filter(
    path => !path.startsWith('.archon/')
  );
  if (!files.includes(BRIEF) && existsSync(BRIEF)) files.unshift(BRIEF);
  const stage = input('stage').trim();
  const progress = [...(before?.progress ?? [])];
  if (stage !== '' && !progress.includes(stage)) progress.push(stage);
  const remove = (before?.entries ?? []).map(entry => entry.path).filter(path => path !== BRIEF && !existsSync(path));
  const entries = publish(issue, [...new Set(files)].sort().map(section), { cumulative: true, complete: false, progress, remove });
  emit({ saved: files.length, removed: remove.length, entries: entries.length, progress });
}

try {
  main();
} catch (error) {
  const why = `bdd checkpoint: ${error instanceof Error ? error.message : String(error)}`;
  if (input('stage').trim() === '') {
    console.error(`${why} (not saved this time; the next save carries these files)`);
    emit({ saved: 0, removed: 0, entries: 0, progress: [], error: why });
  } else {
    refuse(why);
  }
}
