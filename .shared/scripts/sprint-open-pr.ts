/**
 * Open the sprint's pull request at its first commit (the owner's rule: everything committed is
 * on GitHub at once, and the pull request shows it from the start). Pushes HEAD to the
 * checkout's branch (every commit node already pushed through publish.py; this proves it landed)
 * and opens a draft pull request from that branch, unless an open one already has it. The
 * delivery continues that pull request: publish-pr reuses an open pull request with the same
 * head, and takes it out of draft when the delivery is ready. `kind` (input) words the body for
 * a coding sprint or the foundation; `create: false` only proves the pull request is still open.
 */

import { execFileSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, refuse } from 'archon:script';
import { createPr, findOpenPrByHead, upsertComment } from '../pr.ts';
import { runBase } from '../remote.ts';
import { pushHead } from '../push.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

const PR_MARKER = '<!-- bdd:sprint-pr -->';

function git(...args: string[]): string {
  return execFileSync('git', ['-c', 'core.hooksPath=/dev/null', ...args], { encoding: 'utf8' }).trim();
}

const STEPS = {
  coding: [
    '1. `requirements:` the sprint\'s architecture and its features\' requirements, frozen in `docs/pack/frozen.json`.',
    '2. `tests:` the UI tests of the requirements\' examples, failing first.',
    '3. The code, delivered round by round, each round validated and, with a deploy target, rehearsed on the',
    '   test environment; this pull request is a draft until the delivery is ready.',
    '4. Before the merge, the snapshot: this commit deployed to the test environment.',
  ],
  foundation: [
    '1. `architecture:` the product\'s architecture, frozen in `docs/pack/frozen.json`, and `docs/pack/foundation.json`.',
    '2. `foundation:` the running skeleton: every service in Docker, the framework installed, the deploy scripts and files,',
    '   checked by the launch check and rehearsed on the test environment.',
    '3. The delivery\'s review and full validation, round by round; this pull request is a draft until it is ready.',
    '4. `seal:` the lifecycle and deploy scripts and the deploy files frozen; then the snapshot, then the merge.',
  ],
} as const;

function main(): void {
  const kind = input('kind').trim();
  if (kind !== 'coding' && kind !== 'foundation') throw new Error(`kind must be coding or foundation, not ${JSON.stringify(kind)}`);
  const sprint = thisIssue();
  const branch = git('branch', '--show-current');
  if (branch === '') throw new Error('the checkout is on no branch: there is nothing to open a pull request from');
  pushHead({ repo: sprint.repo, head_repo: null, head: branch });
  const open = findOpenPrByHead(sprint.repo, sprint.repo, branch);
  if (open) {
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
    ...STEPS[kind],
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
      console.error(`sprint-open-pr: naming ${pr.url} on the sprint issue failed (attempt ${attempt}): ${error instanceof Error ? error.message : String(error)}`);
    }
  }
  emit({ number: pr.number, url: pr.url, opened: true });
}

try {
  main();
} catch (error) {
  refuse(`sprint-open-pr: ${error instanceof Error ? error.message : String(error)}`);
}
