/**
 * Publish the sprint's requirements into its ticket, in the form its build takes: what this run
 * changed against the default branch (the architecture the sprint added or changed, the
 * features' requirements, and the product's files), packed by sprint.py for the sprint's kind
 * (new files whole, YAML changes as deltas by id), replacing what the run saved as it went.
 * The foundation carries no feature: only the architecture and the product's files. The
 * manifest is then complete with the stage `requirements`; the outcome, `ready` for a coding
 * sprint and `foundation` for the foundation, picks which build a run-ended binding starts on
 * this sprint (bdd-sprint-ship or bdd-foundation-ship), never both. Run again after it published (a run
 * stopped before its outcome was recorded), it publishes the same and ends the same.
 */

import { execFileSync } from 'node:child_process';
import { cpSync, existsSync, lstatSync, mkdirSync, mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { emit, input, packDir, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { manifestFull, publish, type Section, sprintMarker, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

function changedFiles(): string[] {
  const out = execFileSync('git', ['ls-files', '-z', '--others', '--modified', '--exclude-standard'], { encoding: 'utf8' });
  const paths = [...new Set(out.split('\0'))].filter(path => path !== '' && existsSync(path) && !path.startsWith('.archon/'));
  // Only regular files go into the ticket: a link could carry bytes from outside the checkout.
  const odd = paths.filter(path => !lstatSync(path).isFile());
  if (odd.length > 0) throw new Error(`the run left ${odd.join(', ')}, which is no regular file (a link?); a sprint ticket carries files only`);
  return paths;
}

function main(): void {
  const sprint = thisIssue();
  // A sprint ticket carries files whole or as deltas: it cannot remove a file the default
  // branch has, so a run that deleted one stops here rather than ship a different tree.
  const deleted = execFileSync('git', ['ls-files', '-z', '--deleted'], { encoding: 'utf8' }).split('\0').filter(Boolean);
  if (deleted.length > 0) {
    throw new Error(`the run deleted ${deleted.join(', ')}, which the default branch has; a sprint ticket cannot carry a removal: keep the file (emptied or rewritten) and run again`);
  }
  const features = JSON.parse(input('features')) as string[];
  const kind = input('kind');
  if (kind !== 'foundation' && kind !== 'coding') throw new Error(`unknown sprint kind ${JSON.stringify(kind)}`);
  if (kind === 'foundation' ? features.length !== 0 : features.length === 0) {
    throw new Error(`a ${kind} sprint with ${features.length} features: the foundation carries none, a coding sprint one to three`);
  }
  // The ticket as it is now must be the sprint this run gathered: its outcome picks the build.
  const live = sprintMarker(retriedRead(() => viewIssue(sprint)).body);
  if (live === null || live.kind !== kind || JSON.stringify(live.features) !== JSON.stringify(features)) {
    throw new Error(`sprint ${sprint.number}'s marker no longer names this run's ${kind} sprint (${JSON.stringify(features)}); nothing is published`);
  }
  const work = mkdtempSync(join(tmpdir(), 'bdd-sprint-'));
  const product = join(work, 'product');
  const base = join(work, 'base');
  const out = join(work, 'out');
  mkdirSync(product, { recursive: true });
  mkdirSync(base, { recursive: true });
  // What the run changed, and the feature list sprint.py reads (left out of the sections when
  // the default branch has it as it is).
  const plan = 'docs/requirements/plan/features.yaml';
  for (const path of [...new Set([...changedFiles(), ...(existsSync(plan) ? [plan] : [])])]) {
    mkdirSync(dirname(join(product, path)), { recursive: true });
    cpSync(path, join(product, path));
  }
  // The default branch as this run started from it, for sprint.py to pack against.
  execFileSync('bash', ['-c', `git archive HEAD | tar -x -C "${base}"`]);
  execFileSync('python3', [join(packDir(), '.shared/gates/sprint.py'), 'sections', product, out, '--kind', kind, '--pack', 'product', ...features], {
    cwd: base,
    stdio: ['ignore', 'pipe', 'inherit'],
  });
  const packed = JSON.parse(readFileSync(join(out, 'sections.json'), 'utf8')) as { path: string; kind: Section['kind']; file: string }[];
  const sections: Section[] = packed.map(s => {
    const raw = new Uint8Array(readFileSync(s.file));
    return { path: s.path, kind: s.kind, content: s.kind === 'file64' ? raw : new TextDecoder().decode(raw) };
  });
  if (sections.length === 0) throw new Error(`sprint ${sprint.number}: the run changed nothing to publish`);
  const before = manifestFull(retriedRead(() => viewIssue(sprint).body));
  const progress = [...(before?.progress ?? []).filter(stage => stage !== 'requirements'), 'requirements'];
  const entries = publish(sprint, sections, { complete: true, progress });
  emit({ outcome: kind === 'foundation' ? 'foundation' : 'ready', number: sprint.number, sections: entries.length, features: features.length });
}

try {
  main();
} catch (error) {
  refuse(`bdd-sprint-requirements publish: ${error instanceof Error ? error.message : String(error)}`);
}
