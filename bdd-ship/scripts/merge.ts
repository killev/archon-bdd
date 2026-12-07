/**
 * Merge the sprint's pull request, only when it is safe at exactly its head:
 * - the pull request is open and ready (not a draft), and its head is this checkout's HEAD;
 * - the default branch has not moved past the branch's base (a moved base stops the sprint:
 *   the review and validation would be of another tree);
 * - the full validation passes here (the pack's `.shared/gates/validate.sh`, the frozen set
 *   included).
 * Then it merges with a merge commit (the history gate reads the branch's order: requirements,
 * tests, code), records the merge on the sprint's item, closes the sprint and sets the labels.
 */

import { execFileSync, spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, forge, input, packDir, recordMerge, refuse } from 'archon:script';
import { closeIssue } from '../../.shared/issue.ts';
import { upsertComment, viewPr } from '../../.shared/pr.ts';
import { fetchBranch } from '../../.shared/remote.ts';
import { setLabels } from '../../.bdd/labels.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

const STOP_MARKER = '<!-- bdd:ship-stopped -->';

function git(...args: string[]): string {
  return execFileSync('git', args, { encoding: 'utf8' }).trim();
}

function main(): void {
  const sprint = thisIssue();
  const product = { repo: sprint.repo, number: Number(input('product')) };
  const number = Number(readFileSync(`${artifactsDir()}/pr`, 'utf8').trim());
  if (!Number.isInteger(number) || number <= 0) throw new Error('the build recorded no pull request');
  const pr = viewPr({ repo: sprint.repo, number }).pr;
  const stop = (why: string): never => {
    upsertComment({ kind: 'issue', ref: sprint }, STOP_MARKER, `${STOP_MARKER}\n\nbdd-ship stopped before merging #${number}: ${why}`);
    throw new Error(why);
  };
  if (pr.state !== 'open') stop(`the pull request is ${pr.state}`);
  if (pr.is_draft) stop('the pull request is still a draft: the delivery did not end ready');
  const head = git('rev-parse', 'HEAD');
  if (pr.head_revision !== head) stop(`the pull request's head ${pr.head_revision} is not this checkout's ${head}`);
  // The base as the remote has it now, before and after the (long) validation.
  const behind = (): boolean => spawnSync('git', ['merge-base', '--is-ancestor', fetchBranch(sprint.repo, pr.base), 'HEAD']).status !== 0;
  const resume = 'bring the branch up to date with it, then `archon workflow resume` this run';
  if (behind()) stop(`${pr.base} moved after the branch was cut; ${resume}`);
  // A coding sprint, validated against the base it branched from (not a guessed `main`).
  const base = git('merge-base', fetchBranch(sprint.repo, pr.base), 'HEAD');
  const validation = spawnSync('bash', [join(packDir(), '.shared/gates/validate.sh'), 'all', '--base', base], { encoding: 'utf8' });
  if (validation.status !== 0) {
    stop(`the full validation fails at ${head}:\n\n~~~~\n${(validation.stdout + validation.stderr).slice(-6000)}\n~~~~`);
  }
  if (behind()) stop(`${pr.base} moved while the validation ran; ${resume}`);
  forge('pr.merge', { ref: { repo: sprint.repo, number }, method: 'merge', conditions: { head } });
  recordMerge({ change: pr.url, at: new Date().toISOString(), commit: head });
  closeIssue(sprint, 'completed');
  setLabels(sprint, [], ['bdd-sprint-active', 'bdd-sprint-blocked']);
  setLabels(product, ['bdd-ready-for-split'], ['bdd-in-delivery']);
  emit({ outcome: 'merged', number: sprint.number, pr: number, url: pr.url });
}

try {
  main();
} catch (error) {
  refuse(`bdd-ship merge: ${error instanceof Error ? error.message : String(error)}`);
}
