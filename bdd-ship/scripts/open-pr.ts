/**
 * Open the sprint's pull request at its first commit (the owner's rule: everything committed is
 * on GitHub at once, and the pull request shows it from the start). Pushes HEAD to the
 * checkout's branch (the post-commit hook of `push_on_commit` already does on every commit; this
 * push proves it landed) and opens a draft pull request from that branch, unless an open one
 * already has it. The delivery continues that pull request: publish-pr reuses an open pull
 * request with the same head, and takes it out of draft when the delivery is ready.
 */

import { execFileSync } from 'node:child_process';
import { existsSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, refuse } from 'archon:script';
import { createPr, findOpenPrByHead, upsertComment } from '../../.shared/pr.ts';
import { runBase } from '../../.shared/remote.ts';
import { pushHead } from '../../.shared/push.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

const PR_MARKER = '<!-- bdd:sprint-pr -->';

function git(...args: string[]): string {
  return execFileSync('git', args, { encoding: 'utf8' }).trim();
}

function main(): void {
  const sprint = thisIssue();
  const branch = git('branch', '--show-current');
  if (branch === '') throw new Error('the checkout is on no branch: there is nothing to open a pull request from');
  pushHead({ repo: sprint.repo, head_repo: null, head: branch });
  const open = findOpenPrByHead(sprint.repo, sprint.repo, branch);
  if (open) {
    if (input('create').trim() === 'false') {
      // After the tests' commit: the push-on-commit hook never pushes a history that rewrites
      // the sprint's requirements and tests (this commit and what precedes it).
      const hooks = join(artifactsDir(), 'hooks');
      if (existsSync(hooks)) writeFileSync(join(hooks, 'floor'), `${git('rev-parse', 'HEAD')}\n`);
    }
    emit({ number: open.pr.number, url: open.pr.url, opened: false });
    return;
  }
  if (input('create').trim() === 'false') {
    throw new Error(`no open pull request has ${branch}: it was closed, or never opened`);
  }
  const base = runBase();
  const title = input('title').trim();
  const body = [
    `Sprint #${sprint.number}: ${title}.`,
    '',
    'Built by the bdd pack, commit by commit on this branch, each pushed as it is made:',
    '',
    '1. `requirements:` the sprint\'s architecture and its features\' requirements, frozen in `docs/frozen.json`.',
    '2. `tests:` the UI tests of the requirements\' examples, failing first.',
    '3. The code, delivered round by round; this pull request is a draft until the delivery is ready.',
    '',
  ].join('\n');
  const bodyPath = join(artifactsDir(), 'sprint-pr-body.md');
  writeFileSync(bodyPath, body);
  const pr = createPr({
    repo: sprint.repo,
    headRepo: sprint.repo,
    head: branch,
    headRevision: git('rev-parse', 'HEAD'),
    base,
    title,
    bodyPath,
    draft: true,
  });
  // The sprint ticket names its pull request; a run that starts the sprint again names its own.
  // Only a pointer for people: a forge failure here (the pull request exists) is reported, not fatal.
  const note = `${PR_MARKER}\n\nThe sprint's pull request: ${pr.url} (opened at its first commit; every commit is pushed as it is made).`;
  for (let attempt = 1; attempt <= 2; attempt += 1) {
    try {
      upsertComment({ kind: 'issue', ref: sprint }, PR_MARKER, note);
      break;
    } catch (error) {
      console.error(`open-pr: naming ${pr.url} on the sprint issue failed (attempt ${attempt}): ${error instanceof Error ? error.message : String(error)}`);
    }
  }
  emit({ number: pr.number, url: pr.url, opened: true });
}

try {
  main();
} catch (error) {
  refuse(`bdd-ship open-pr: ${error instanceof Error ? error.message : String(error)}`);
}
