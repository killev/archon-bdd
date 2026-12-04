/**
 * Continue what an earlier run saved into this run's ticket, the product's or a sprint's (the
 * pack's .shared/docs/README.md, "Saving as it goes"). When the ticket carries saved work and
 * its saved brief is the brief in the checkout (or either is absent), every saved file is
 * written back into the checkout, and the stages saved as done are named, so this run skips
 * them: `learnt`, `features`, `architecture`, and `done`, the features whose requirements are
 * done. A feature or an architecture saved part way (its catalogue, the answers so far, its
 * drafts) is continued from those files. Runs go one after another, so what a ticket saved is
 * newer than the default branch and is written over it.
 *
 * Inputs: `redo`, stages to do again although saved as done (`learn`, `features`,
 * `architecture` or feature ids, separated by spaces or commas); `reset` = `true`, set the
 * saved work aside and start over.
 *
 * When the brief changed since the work was saved, nothing is decided here: the run stops and
 * says on the ticket how to go on (put the saved brief back to continue, or start over).
 */

import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, isAbsolute, join, normalize } from 'node:path';
import { emit, input, packDir, refuse } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { upsertComment } from '../pr.ts';
import { manifestFull, publish, read, sha256, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

const BRIEF = 'docs/requirements/product.brief.md';

/** A delta (a sprint ticket's YAML, as bdd-split packed it) applied to the file, by delta.py's rules. */
const MERGE = `
import os, sys, yaml
sys.dont_write_bytecode = True
delta_path, target, pack = sys.argv[1:4]
sys.path.insert(0, os.path.join(pack, ".shared/gates"))
from delta import drop, merge
delta = yaml.safe_load(open(delta_path)) or {}
remove = set(map(str, delta.pop("remove", []))) if isinstance(delta, dict) else set()
yaml.safe_dump(drop(merge(yaml.safe_load(open(target)), delta), remove), open(target, "w"), allow_unicode=True, sort_keys=False)
`;

function applyDelta(path: string, content: string): void {
  if (!existsSync(path)) {
    writeFileSync(path, content);
    return;
  }
  const tmp = join(mkdtempSync(join(tmpdir(), 'bdd-delta-')), 'delta.yaml');
  writeFileSync(tmp, content);
  execFileSync('python3', ['-B', '-c', MERGE, tmp, path, packDir()], { stdio: ['ignore', 'pipe', 'inherit'] });
}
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
  let manifest = manifestFull(retriedRead(() => viewIssue(issue).body));
  if (manifest === null) return fresh('nothing saved');
  const brief = existsSync(BRIEF) ? readFileSync(BRIEF, 'utf8') : null;
  let note = '';

  if (input('reset').trim() === 'true') {
    // The work saved as it went (written into slots) is set aside; what was published whole
    // before (a sprint ticket's product files, as bdd-split filed them) stays. Old files a
    // reused checkout may still hold go too, so nothing of the old work is taken as done.
    const saved = manifest.entries.filter(entry => entry.slot !== undefined && entry.path !== BRIEF).map(entry => entry.path);
    // A path the default branch tracks goes back to its file there (a delta filed whole for it
    // is applied onto that below); any other is removed.
    for (const path of saved) {
      const p = safe(path);
      if (spawnSync('git', ['ls-files', '--error-unmatch', '--', p], { stdio: 'ignore' }).status === 0) {
        execFileSync('git', ['checkout', 'HEAD', '--', p], { stdio: 'ignore' });
      } else if (existsSync(p)) {
        rmSync(p, { force: true });
      }
    }
    publish(issue, brief === null ? [] : [{ path: BRIEF, kind: 'file', content: brief }], {
      cumulative: true,
      complete: false,
      progress: [],
      removeSaved: saved,
    });
    manifest = manifestFull(retriedRead(() => viewIssue(issue).body));
    if (manifest === null) return fresh('reset: the saved work is set aside and the ticket starts over');
    note = 'reset: the saved work is set aside and the ticket starts over; ';
  }

  const saved = manifest.entries.find(entry => entry.kind === 'file' && entry.path === BRIEF);
  if (saved !== undefined && brief !== null && saved.sha256 !== sha256(brief)) {
    const why =
      `bdd stopped: the brief changed since the work was saved in this ticket (${manifest.progress.join(', ') || 'no stage done yet'}). ` +
      'To continue with the saved work, put the earlier brief back (the ticket keeps it as `docs/requirements/product.brief.md`) and start again. ' +
      'To start over with the new brief, start the run again with the input `reset=true`, or delete the manifest section ("bdd: what this ticket carries") from the issue body.';
    upsertComment({ kind: 'issue', ref: issue }, STOP_MARKER, `${STOP_MARKER}\n\n${why}`);
    throw new Error(why);
  }

  let files = 0;
  for (const section of read(issue)) {
    if (section.path === BRIEF && brief !== null) continue;
    const path = safe(section.path);
    mkdirSync(dirname(path), { recursive: true });
    if (section.kind === 'delta') applyDelta(path, section.content as string);
    else writeFileSync(path, section.content);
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
    restored: note === '',
    why: `${note}continued from the ticket: ${progress.join(', ') || 'no stage done yet'}${redo.size ? `; to do again: ${[...redo].join(', ')}` : ''}`,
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
  refuse(`bdd restore: ${error instanceof Error ? error.message : String(error)}`);
}
