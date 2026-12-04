/**
 * Continue what an earlier run saved into the product ticket (the pack's
 * .shared/docs/README.md, "Saving as it goes"). When the ticket carries saved work and its
 * saved brief is the brief `facts` just wrote, every saved file is written back into the
 * checkout, and the stages saved as done are named, so this run skips them: `learnt`,
 * `features`, `architecture`, and `done`, the features whose requirements are done. A
 * feature saved part way (its catalogue, the owner's answers so far, its draft) is continued
 * by its own run from those files.
 *
 * Inputs: `redo`, stages to do again although saved as done (`learn`, `features`,
 * `architecture` or feature ids, separated by spaces or commas); `reset` = `true`, set the
 * saved work aside and start over.
 *
 * When the brief changed since the work was saved, nothing is decided here: the run stops and
 * says on the ticket how to go on (put the saved brief back to continue, or start over).
 */

import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { dirname, isAbsolute, normalize } from 'node:path';
import { emit, input, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { upsertComment } from '../../.shared/pr.ts';
import { manifestFull, publish, read, sha256, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

const BRIEF = 'docs/requirements/product.brief.md';
const STOP_MARKER = '<!-- bdd:restore-stopped -->';

function fresh(why: string): void {
  emit({ restored: false, why, files: 0, learnt: false, features: false, architecture: false, done: [] });
}

/** A path the ticket may write into the checkout: relative, inside it, never .archon/ or .git/. */
function safe(path: string): string {
  const p = normalize(path);
  if (isAbsolute(p) || p.startsWith('..') || p.startsWith('.archon/') || p.startsWith('.git/')) {
    throw new Error(`the ticket saves ${path}, which is outside the checkout's own files`);
  }
  return p;
}

function main(): void {
  const issue = thisIssue();
  const manifest = manifestFull(retriedRead(() => viewIssue(issue).body));
  if (manifest === null) return fresh('nothing saved');
  if (manifest.complete) throw new Error(`issue ${issue.number} is published in full; facts should have refused it`);
  const brief = readFileSync(BRIEF, 'utf8');

  if (input('reset').trim() === 'true') {
    // Old files a reused checkout may still hold go too, so nothing of the old work is taken as done.
    for (const entry of manifest.entries) {
      if (entry.path !== BRIEF && existsSync(safe(entry.path))) rmSync(safe(entry.path), { force: true });
    }
    publish(issue, [{ path: BRIEF, kind: 'file', content: brief }], { complete: false, progress: [] });
    return fresh('reset: the saved work is set aside and the ticket starts over');
  }

  const saved = manifest.entries.find(entry => entry.kind === 'file' && entry.path === BRIEF);
  if (saved === undefined || saved.sha256 !== sha256(brief)) {
    const why =
      `bdd-requirements stopped: the brief changed since the work was saved in this ticket (${manifest.progress.join(', ') || 'no stage done yet'}). ` +
      'To continue with the saved work, put the earlier brief back (the ticket keeps it as `docs/requirements/product.brief.md`) and start again. ' +
      'To start over with the new brief, start bdd-requirements with the input `reset=true`, or delete the manifest section ("bdd: what this ticket carries") from the issue body.';
    upsertComment({ kind: 'issue', ref: issue }, STOP_MARKER, `${STOP_MARKER}\n\n${why}`);
    throw new Error(why);
  }

  let files = 0;
  for (const section of read(issue)) {
    if (section.kind === 'delta' || section.path === BRIEF) continue;
    const path = safe(section.path);
    mkdirSync(dirname(path), { recursive: true });
    writeFileSync(path, section.content);
    files += 1;
  }
  const redo = new Set(
    input('redo')
      .split(/[\s,]+/)
      .filter(Boolean)
      .map(stage => (['learn', 'features', 'architecture'].includes(stage) || stage.startsWith('feature:') ? stage : `feature:${stage}`))
  );
  const progress = manifest.progress.filter(stage => !redo.has(stage));
  if (progress.length !== manifest.progress.length) {
    // Taken out of the ticket's progress too, so a later run does not skip them either.
    publish(issue, [], { cumulative: true, complete: false, progress });
  }
  const done = progress.filter(stage => stage.startsWith('feature:')).map(stage => stage.slice('feature:'.length));
  emit({
    restored: true,
    why: `continued from the ticket: ${progress.join(', ') || 'no stage done yet'}${redo.size ? `; to do again: ${[...redo].join(', ')}` : ''}`,
    files,
    learnt: progress.includes('learn'),
    features: progress.includes('features'),
    architecture: progress.includes('architecture'),
    done,
  });
}

try {
  main();
} catch (error) {
  refuse(`bdd-requirements restore: ${error instanceof Error ? error.message : String(error)}`);
}
