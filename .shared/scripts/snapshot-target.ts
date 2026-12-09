/**
 * The snapshot's target (bdd-snapshot, its first node; run again on every resume): exactly the
 * sprint's pull request (`pr`, from the build workflow's open_pr) at this checkout's HEAD.
 * - the pull request is open, ready (not a draft), from this repository, and its head is HEAD;
 * - the checkout is clean (no tracked change, no untracked file but ignored ones) and published:
 *   the remote branch holds HEAD (publish.py verify);
 * - the base: the pull request's base branch as the remote has it now is an ancestor of HEAD
 *   (it did not move past the branch), and the base the snapshot is of is their merge base;
 * - whether app.yaml (version 2) names a deploy target: without one there is no kept copy and no
 *   deployment (the launch check of the validation still runs), and the evidence says so.
 * Refuses a run whose environment holds the deploy token.
 */

import { execFileSync, spawnSync } from 'node:child_process';
import { join } from 'node:path';
import { emit, input, packDir, refuse } from 'archon:script';
import { viewPr } from '../pr.ts';
import { fetchBranch } from '../remote.ts';
import { sameRepo } from '../identity.ts';
import { sprintRef } from '../sprint-ref.ts';

/** The deploy token's name, never read here but to refuse a run that has it in its environment. */
const TOKEN_NAME = ['VERCEL', 'TOKEN'].join('_');

function git(...args: string[]): string {
  return execFileSync('git', ['-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false', ...args], { encoding: 'utf8' }).trim();
}

/** How long the forge may lag behind a push that has landed (exec smoke 6: right after the seal's
 *  push GitHub still reported the round's head), and how often it is read again meanwhile. */
const LAG_MS = Number(process.env.BDD_FORGE_LAG_MS ?? '90000');
const LAG_STEP_MS = Math.min(5_000, Math.max(100, LAG_MS / 3));

/** The pull request as the forge reports it, read again while its head lags behind a HEAD the
 *  remote branch already holds: the push landed, the forge's pull request record has not caught up.
 *  A head the remote does not hold is not waited for: that is a refusal, below. */
function settledPr(sprint: ReturnType<typeof sprintRef>, number: number, head: string): ReturnType<typeof viewPr>['pr'] {
  let pr = viewPr({ repo: sprint.repo, number }).pr;
  const deadline = Date.now() + LAG_MS;
  while (pr.state === 'open' && pr.head_revision !== head && Date.now() < deadline) {
    const remote = spawnSync('git', ['ls-remote', 'origin', `refs/heads/${pr.head}`], { encoding: 'utf8' });
    if (remote.status !== 0 || (remote.stdout.split(/\s+/)[0] ?? '') !== head) break;
    console.error(`snapshot-target: the remote holds ${head}, pull request #${String(number)} still reads ${String(pr.head_revision)}; reading it again`);
    Bun.sleepSync(LAG_STEP_MS);
    pr = viewPr({ repo: sprint.repo, number }).pr;
  }
  return pr;
}

function deployTarget(): boolean {
  const out = spawnSync('python3', [join(packDir(), '.shared/gates/frozen.py'), 'deploy-files'], { encoding: 'utf8' });
  if (out.status !== 0) throw new Error(`the deploy files cannot be read: ${out.stdout}${out.stderr}`);
  return (JSON.parse(out.stdout.trim() || '[]') as string[]).length > 0;
}

function main(): void {
  if ((process.env[TOKEN_NAME] ?? '') !== '') throw new Error('this run has VERCEL_TOKEN in its environment');
  const sprint = sprintRef(input('repo'), input('sprint'));
  const number = Number(input('pr'));
  if (!Number.isInteger(number) || number <= 0) throw new Error(`pr must be the sprint's pull request number, not ${input('pr')}`);
  const kind = input('kind').trim();
  if (kind !== 'coding' && kind !== 'foundation') throw new Error(`kind must be coding or foundation, not ${kind}`);
  const head = git('rev-parse', 'HEAD');
  const pr = settledPr(sprint, number, head);
  const repo = `${sprint.repo.host}/${sprint.repo.path}`;
  if (pr.state === 'merged' && pr.head_revision === head) {
    // A resume after the merge's answer was lost: the forge merged this head. The snapshot's own
    // evidence stands (the same answer as before the merge, so nothing after this is redone), and
    // the merge node finishes from the forge's record.
    const shown = spawnSync('python3', [join(packDir(), '.shared/deploy/snapshot.py'), 'shown', '--repo', repo, '--pr', String(number)], { encoding: 'utf8' });
    const ev = (JSON.parse(shown.stdout.trim() || '{}') as { evidence?: { head?: string; base?: string; deploy?: boolean } | null }).evidence;
    if (!ev || ev.head !== head || typeof ev.base !== 'string') throw new Error(`pull request #${number} is merged at ${head} with no snapshot evidence for it`);
    emit({ head, base: ev.base, base_branch: pr.base, pr: number, url: pr.url, repo, kind, deploy: ev.deploy === true });
    return;
  }
  if (pr.state !== 'open') throw new Error(`pull request #${number} is ${pr.state}`);
  if (pr.is_draft) throw new Error(`pull request #${number} is still a draft: the delivery did not end ready`);
  if (pr.head_repo === null || !sameRepo(pr.head_repo, sprint.repo)) throw new Error(`pull request #${number} is not from this repository`);
  if (pr.head_revision !== head) throw new Error(`pull request #${number}'s head ${pr.head_revision} is not this checkout's HEAD ${head}`);
  const dirty = git('status', '--porcelain=v1', '--untracked-files=all');
  if (dirty !== '') throw new Error(`the checkout is not clean at ${head}:\n${dirty.split('\n').slice(0, 20).join('\n')}`);
  const verify = spawnSync('python3', [join(packDir(), '.shared/gates/publish.py'), '--repo', repo, 'verify'], { encoding: 'utf8' });
  if (verify.status !== 0) throw new Error(`HEAD is not published as it is: ${(verify.stdout + verify.stderr).trim()}`);
  const tip = fetchBranch(sprint.repo, pr.base);
  if (spawnSync('git', ['merge-base', '--is-ancestor', tip, 'HEAD']).status !== 0) {
    throw new Error(`${pr.base} moved past the branch (${tip}): bring the branch up to date, then resume`);
  }
  const base = git('merge-base', tip, 'HEAD');
  const deploy = deployTarget();
  emit({ head, base, base_branch: pr.base, pr: number, url: pr.url, repo, kind, deploy });
}

try {
  main();
} catch (error) {
  refuse(`snapshot-target: ${error instanceof Error ? error.message : String(error)}`);
}
