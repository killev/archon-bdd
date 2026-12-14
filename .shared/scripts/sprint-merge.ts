/**
 * Merge the sprint's pull request, only when it is safe at exactly its head. Shared by both build
 * workflows (`kind`: coding or foundation; `pr`: the pull request open_pr opened, which the whole
 * run carries):
 * - the pull request is open and ready (not a draft), and its head is this checkout's HEAD;
 * - the base branch has not moved past the branch (a moved base stops the sprint: the review,
 *   the validation and the snapshot would be of another tree);
 * - the snapshot's evidence is for exactly this head and this base (bdd-snapshot);
 * - the full validation passes here for the claimed kind (the pack's validate.sh, the frozen set
 *   included), against the base the branch was cut from;
 * - right before the merge, the test environment is read again: its address (the permanent one,
 *   when the product has `promote`) answers this head; the pull request and the base are read
 *   again too;
 * then it merges with a merge commit (the history gate reads the branch's order), on the forge's
 * condition that the head is still this one. A pull request already merged at this head (the
 * forge's answer was lost, then the run resumed) is not merged again: the forge's refusal names
 * the merge commit it landed, and the bookkeeping goes on from there. Then the merge is recorded on
 * the sprint's item (the forge's merge commit), the sprint is closed, the labels set and the
 * product's reservation released. A stop names its reason on the sprint issue, and whether the
 * test environment already serves this unmerged head.
 */

import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, ForgeError, input, packDir, recordMerge, refuse } from 'archon:script';
import { forge } from '../forge.ts';
import { closeIssue } from '../issue.ts';
import { upsertComment, viewPr } from '../pr.ts';
import { redact } from '../redact.ts';
import { fetchBranch } from '../remote.ts';
import { setLabels } from '../../.bdd/labels.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

const STOP_MARKER = '<!-- bdd:ship-stopped -->';

function git(...args: string[]): string {
  return execFileSync('git', ['-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false', ...args], { encoding: 'utf8' }).trim();
}

function snapshot(op: string, args: string[]): { code: number; doc: Record<string, unknown> } {
  const out = spawnSync('python3', [join(packDir(), '.shared/deploy/snapshot.py'), op, ...args], { encoding: 'utf8' });
  let doc: Record<string, unknown> = {};
  try {
    doc = JSON.parse(out.stdout.trim()) as Record<string, unknown>;
  } catch {
    doc = { reason: `${out.stdout}${out.stderr}`.slice(-1500) };
  }
  return { code: out.status ?? 1, doc };
}

function main(): void {
  const kind = input('kind').trim();
  if (kind !== 'coding' && kind !== 'foundation') throw new Error(`kind must be coding or foundation, not ${JSON.stringify(kind)}`);
  const sprint = thisIssue();
  const repo = `${sprint.repo.host}/${sprint.repo.path}`;
  const product = { repo: sprint.repo, number: Number(input('product')) };
  const number = Number(input('pr'));
  if (!Number.isInteger(number) || number <= 0) throw new Error('the run carries no pull request number (open_pr)');
  // The delivery names the pull request it ended with; it must be the one the run opened.
  const recorded = join(artifactsDir(), 'pr');
  if (existsSync(recorded)) {
    const delivered = Number(readFileSync(recorded, 'utf8').trim());
    if (delivered !== number) throw new Error(`the delivery ended on pull request #${delivered}, not the sprint's #${number}`);
  }
  const head = git('rev-parse', 'HEAD');
  const ref = { repo: sprint.repo, number };
  let pr = viewPr(ref).pr;
  const stop = (why: string): never => {
    const ev = snapshot('shown', ['--repo', repo, '--pr', String(number)]).doc.evidence as { head?: string; deploy?: boolean } | null;
    const served = ev?.deploy === true && ev.head === head;
    const note = served
      ? `\n\nThe test environment serves this pull request's head \`${head}\`, which is not merged.`
      : '';
    upsertComment({ kind: 'issue', ref: sprint }, STOP_MARKER, `${STOP_MARKER}\n\nThe sprint stopped before merging #${number}: ${why}${note}`);
    throw new Error(why);
  };

  let landed: string | null = null;
  let at = new Date().toISOString();
  if (pr.state === 'merged') {
    // A merge whose answer was lost: the forge already merged it. It refuses a second merge and
    // says which commit it landed; only a merge at this head counts.
    if (pr.head_revision !== head) stop(`the pull request was merged at ${pr.head_revision}, not at this checkout's ${head}`);
    ({ landed, at } = reconcile(number, head, stop));
  } else {
    if (pr.state !== 'open') stop(`the pull request is ${pr.state}`);
    if (pr.is_draft) stop('the pull request is still a draft: the delivery did not end ready');
    if (pr.head_revision !== head) stop(`the pull request's head ${pr.head_revision} is not this checkout's ${head}`);
    const resume = 'bring the branch up to date with it, then `archon workflow resume` this run';
    const tip = (): string => fetchBranch(sprint.repo, pr.base);
    const behind = (): boolean => spawnSync('git', ['merge-base', '--is-ancestor', tip(), 'HEAD']).status !== 0;
    if (behind()) stop(`${pr.base} moved after the branch was cut; ${resume}`);
    const base = git('merge-base', tip(), 'HEAD');
    const evidence = snapshot('recheck', ['--repo', repo, '--pr', String(number), '--base', base]);
    if (evidence.code !== 0) stop(`no snapshot evidence for this head and base: ${String(evidence.doc.reason)}`);
    // validate.sh's mode for the claimed kind: a coding sprint's full validation is `all`.
    const mode = kind === 'foundation' ? 'foundation' : 'all';
    // An explicit buffer: a full validation's output (npm, the launch check) can pass Node's 1 MiB
    // default, which would read as a failed validation (rc2-review, item 4).
    const validation = spawnSync('bash', [join(packDir(), '.shared/gates/validate.sh'), mode, '--base', base], { encoding: 'utf8', maxBuffer: 64 * 1024 * 1024 });
    if (validation.status !== 0) {
      stop(`the full validation fails at ${head}:\n\n~~~~\n${redact((validation.stdout + validation.stderr).slice(-6000))}\n~~~~`);
    }
    // Read again right before the merge: the base, the pull request, the test environment.
    if (behind() || git('merge-base', tip(), 'HEAD') !== base) stop(`${pr.base} moved while the validation ran; ${resume}`);
    const baseBranch = pr.base;
    pr = viewPr(ref).pr;
    if (pr.base !== baseBranch) stop(`the pull request was retargeted from ${baseBranch} to ${pr.base} while the validation ran`);
    if (pr.state !== 'open' || pr.is_draft || pr.head_revision !== head) {
      stop(`the pull request changed while the validation ran (now ${pr.state} at ${pr.head_revision})`);
    }
    const again = snapshot('recheck', ['--repo', repo, '--pr', String(number), '--base', base]);
    if (again.code !== 0) stop(`the test environment no longer serves this head: ${String(again.doc.reason)}`);
    try {
      const merged = forge('pr.merge', { ref, method: 'merge', conditions: { head } });
      landed = merged.landed.commit;
      at = merged.merged_at ?? at;
    } catch (error) {
      if (error instanceof ForgeError && error.mutation?.outcome === 'refused' && error.mutation.observed?.state === 'merged') {
        ({ landed, at } = reconcile(number, head, stop));
      } else {
        // No answer, or an unknown outcome: the forge may have merged it. A resume of this run
        // reads the pull request again and finishes from the forge's own record.
        throw error;
      }
    }
  }
  if (!landed) stop('the forge reported no merge commit');
  recordMerge({ change: pr.url, at, commit: landed });
  closeIssue(sprint, 'completed');
  setLabels(sprint, [], ['bdd-sprint-active', 'bdd-sprint-blocked']);
  setLabels(product, ['bdd-ready-for-split'], ['bdd-in-delivery']);
  const released = snapshot('release', ['--repo', repo, '--pr', String(number)]);
  if (released.code !== 0) console.error(`sprint-merge: the reservation was not released: ${String(released.doc.reason)}`);
  emit({ outcome: 'merged', number: sprint.number, pr: number, url: pr.url, commit: landed });
}

/** The merge commit of a pull request the forge already merged at `head`, from its refusal. */
function reconcile(number: number, head: string, stop: (why: string) => never): { landed: string | null; at: string } {
  const sprint = thisIssue();
  try {
    forge('pr.merge', { ref: { repo: sprint.repo, number }, method: 'merge', conditions: { head } });
  } catch (error) {
    if (error instanceof ForgeError && error.mutation?.outcome === 'refused' && error.mutation.observed?.state === 'merged') {
      if (error.mutation.observed.head_revision !== head) stop(`the pull request was merged at ${error.mutation.observed.head_revision}, not at ${head}`);
      const commit = error.mutation.merge?.landed?.commit ?? null;
      const at = error.mutation.merge?.merged_at ?? new Date().toISOString();
      return { landed: commit, at };
    }
    throw error;
  }
  return stop('the pull request read as merged, yet the forge merged it again');
}

try {
  main();
} catch (error) {
  refuse(`sprint-merge: ${error instanceof Error ? error.message : String(error)}`);
}
