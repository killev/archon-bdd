/**
 * Every commit of this run goes to GitHub at once (the owner's rule): a post-commit (and
 * post-merge) hook of this run's checkout only pushes its branch to the sprint's repository
 * after every commit, whoever makes it: the gates' commits and the delivery's included.
 *
 * The hooks sit in this run's artifacts, named by a worktree-level `core.hooksPath`
 * (`extensions.worktreeConfig`), so no other checkout of the repository sees them. Every hook
 * first runs the repository's own hook of the same name (the repository's `core.hooksPath`,
 * relative to the checkout's top, or `.git/hooks`), so the product's hooks still run, its
 * pre-push included. The push never fails a commit, and forces only over a commit this hook
 * itself published (recorded in the hooks' `pushed` file) that the checkout has since rewritten,
 * with a lease on that commit, as an agent may do despite being told not to: otherwise the
 * delivery's push, which never forces, would refuse. Any other refusal is printed.
 * `unhook` takes the setting away when the run ends. Not installed in a repository's own
 * checkout (a run without a worktree): its config would outlive the run.
 */

import { execFileSync, spawnSync } from 'node:child_process';
import { chmodSync, mkdirSync, symlinkSync, unlinkSync, writeFileSync, existsSync } from 'node:fs';
import { join, resolve } from 'node:path';
import { artifactsDir, emit, refuse } from 'archon:script';
import { remoteFor } from '../../.shared/remote.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

const HOOKS = ['applypatch-msg', 'pre-applypatch', 'post-applypatch', 'pre-commit', 'pre-merge-commit', 'prepare-commit-msg',
  'commit-msg', 'post-commit', 'pre-rebase', 'post-checkout', 'post-merge', 'pre-push', 'pre-auto-gc', 'post-rewrite',
  'reference-transaction', 'post-index-change', 'push-to-checkout', 'sendemail-validate'];

function git(...args: string[]): string {
  return execFileSync('git', args, { encoding: 'utf8' }).trim();
}

function shellQuote(value: string): string {
  return `'${value.replace(/'/g, `'\\''`)}'`;
}

function main(): void {
  const sprint = thisIssue();
  const branch = git('branch', '--show-current');
  if (branch === '') throw new Error('the checkout is on no branch: there is nothing to push');
  const gitDir = resolve(git('rev-parse', '--git-dir'));
  const commonDir = resolve(git('rev-parse', '--git-common-dir'));
  if (gitDir === commonDir) {
    emit({ installed: false, why: 'the run works in the repository\'s own checkout: no hook is installed there; the pull request and the delivery push' });
    return;
  }
  // With core.bare or core.worktree in the shared config, turning on worktree config would
  // apply them to every linked checkout (git-worktree, "Configuration file"): no hook then.
  const shared = (key: string): string =>
    (spawnSync('git', ['config', '--file', join(commonDir, 'config'), '--get', key], { encoding: 'utf8' }).stdout ?? '').trim();
  if (shared('core.worktree') !== '' || shared('core.bare') === 'true') {
    emit({ installed: false, why: 'the repository\'s shared config sets core.bare or core.worktree: no worktree-level hook is installed; the pull request and the delivery push' });
    return;
  }
  // The hooks the checkout runs now (any scope, includes followed), kept as the fallback for
  // the repository's own hooks; one the product sets later in its shared config wins.
  const before = (spawnSync('git', ['config', '--get', 'core.hooksPath'], { encoding: 'utf8' }).stdout ?? '').trim();
  const found = before === '' ? '' : resolve(git('rev-parse', '--show-toplevel'), before);
  const previous = found === join(artifactsDir(), 'hooks') ? '' : found;
  const remote = remoteFor(sprint.repo);
  const hooks = join(artifactsDir(), 'hooks');
  mkdirSync(hooks, { recursive: true });
  const run = join(hooks, 'run');
  writeFileSync(
    run,
    `#!/bin/sh
# bdd-ship: every commit of this run goes to GitHub at once; the repository's own hook runs first.
common=$(git rev-parse --git-common-dir)
own=$(git config --file "$common/config" --get core.hooksPath || true)
[ -n "$own" ] || own=${shellQuote(previous)}
[ -n "$own" ] || own="$common/hooks"
case "$own" in /*) ;; *) own="$(git rev-parse --show-toplevel)/$own" ;; esac
# Never these hooks themselves (a shared hooksPath pointing here would recurse).
here=$(cd "$(dirname "$0")" && pwd -P)
[ "$(cd "$own" 2>/dev/null && pwd -P)" != "$here" ] || own="$common/hooks"
name=$(basename "$0")
case "$name" in
  post-commit|post-merge)
    # The commit or merge is made: the repository's own hook runs, and the push follows
    # whatever it returns (git ignores its status here too).
    if [ -x "$own/$name" ]; then "$own/$name" "$@" || true; fi
    remote=${shellQuote(remote)}
    branch=$(git branch --show-current)
    [ -n "$branch" ] || exit 0
    # Every commit this hook publishes (the push moved the remote to it) is recorded beside
    # it: only such commits may ever be pushed over.
    pushed="$here/pushed"
    head=$(git rev-parse HEAD)
    at() { git ls-remote "$remote" "refs/heads/$branch" | awk -v r="refs/heads/$branch" '$2 == r { print $1 }'; }
    before=$(at)
    if git push -q "$remote" "HEAD:refs/heads/$branch" >/dev/null 2>&1; then
      [ "$before" = "$head" ] || git rev-list \${before:+"^$before"} "$head" >> "$pushed"
    else
      there=$(at)
      if [ -n "$there" ] && ! git merge-base --is-ancestor "$there" HEAD 2>/dev/null; then
        floor="$here/floor"
        dropped=$(git rev-list "$there" "^$head" 2>/dev/null)
        own=yes
        for c in $dropped; do grep -qx "$c" "$pushed" 2>/dev/null || own=no; done
        if [ -s "$floor" ] && ! git merge-base --is-ancestor "$(cat "$floor")" "$head" 2>/dev/null; then
          echo "bdd-ship: this history rewrites the sprint's committed requirements or tests ($(cat "$floor")): not pushed, and the delivery's push will refuse too" >&2
        elif [ "$own" = yes ] && [ -n "$dropped" ]; then
          # The remote holds a commit this hook published and the checkout has since rewritten
          # (a reset or an amend after the push): put the remote back on this history, only
          # while it still holds that commit, so the delivery's own push (which never forces)
          # goes through.
          if err=$(git push -q --force-with-lease="refs/heads/$branch:$there" "$remote" "HEAD:refs/heads/$branch" 2>&1); then
            git rev-list "^$there" "$head" >> "$pushed"
            echo "bdd-ship: $branch on $remote held $there, which this run published and then rewrote; pushed this history over it" >&2
          else
            echo "bdd-ship: pushing this rewritten history over $there failed: $err" >&2
          fi
        else
          echo "bdd-ship: $branch on $remote holds commits this run did not publish (up to $there): not pushed, and the delivery's push will refuse too" >&2
        fi
      else
        echo "bdd-ship: pushing $branch to $remote failed; the next commit or the delivery pushes it" >&2
      fi
    fi
    ;;
  *)
    if [ -x "$own/$name" ]; then exec "$own/$name" "$@"; fi
    ;;
esac
exit 0
`
  );
  chmodSync(run, 0o755);
  for (const name of HOOKS) {
    const link = join(hooks, name);
    if (existsSync(link)) unlinkSync(link);
    symlinkSync('run', link);
  }
  git('config', 'extensions.worktreeConfig', 'true');
  git('config', '--worktree', 'core.hooksPath', hooks);
  // The commits already made (none in a fresh run) go now.
  const pushed = spawnSync('git', ['push', '-q', remote, `HEAD:refs/heads/${branch}`], { encoding: 'utf8' });
  emit({ installed: true, why: `every commit of ${branch} is pushed to ${remote} as it is made`, pushed: pushed.status === 0 });
}

try {
  main();
} catch (error) {
  refuse(`bdd-ship push-on-commit: ${error instanceof Error ? error.message : String(error)}`);
}
