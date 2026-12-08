/**
 * Publish the round's report as the pull request's one canonical review comment, and keep it,
 * with the commit it judged, as the review's memory (`bdd-review/published/`): the set the next
 * round continues from. The result is the include's result.
 *
 * A report goes public only about the commit its round pinned: the checkout must still be at it,
 * and the pull request's remote head must be it (../review-head.ts). Without a pull request (a
 * dry run) nothing is published on the forge; the set is still kept.
 *
 * Bound inputs: pr (the pull request record bdd-deliver's archon-pr returned, or empty), head,
 * verdict, summary, report_json, report_md, asks (JSON), elsewhere (JSON), writer_open.
 */

import { copyFileSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, refuse } from 'archon:script';
import { nodeStartCommit } from '../checkout.ts';
import { parseQualifiedPr } from '../identity.ts';
import { upsertComment } from '../pr.ts';
import { PUBLISHED, REVIEW_DIR, REVIEWED_HEAD } from '../bdd-review.ts';
import { REVIEW_MARKER, reviewCommentBody } from '../review-comment.ts';
import { requirePrHead } from '../review-head.ts';
import { removeUnder } from '../safe.ts';

try {
  const head = input('head').trim();
  const verdict = input('verdict');
  const checkout = nodeStartCommit();
  if (checkout !== head) throw new Error(`this round judged ${head}, but the checkout is now at ${checkout}`);
  const reportMd = input('report_md');
  const report = readFileSync(reportMd, 'utf8');
  const prText = input('pr').trim();
  if (prText !== '') {
    const pr = parseQualifiedPr(prText);
    requirePrHead(pr, head);
    const ready = verdict === 'ready';
    const comment = upsertComment({ kind: 'pr', ref: pr }, REVIEW_MARKER, reviewCommentBody(head, ready, ready ? 'complete' : 'open', report));
    console.error(`review-publish: the review is at ${comment.url}`);
  } else {
    console.error('review-publish: no pull request was given; nothing was published on the forge.');
  }
  const root = join(artifactsDir(), REVIEW_DIR);
  const published = join(root, PUBLISHED);
  removeUnder(artifactsDir(), published);
  mkdirSync(published, { recursive: true });
  copyFileSync(input('report_json'), join(published, 'report.json'));
  writeFileSync(join(published, 'report.md'), report);
  // The commit goes last: the next round's pin reads it as the cursor, and a set without it continues nothing.
  writeFileSync(join(published, REVIEWED_HEAD), `${head}\n`);
  emit({
    verdict,
    summary: input('summary'),
    report: join(published, 'report.md'),
    report_json: join(published, 'report.json'),
    head,
    writer_open: Number(input('writer_open')),
    asks: JSON.parse(input('asks')) as unknown,
    elsewhere: JSON.parse(input('elsewhere')) as unknown,
  });
} catch (error) {
  refuse(`review-publish: ${error instanceof Error ? error.message : String(error)}`);
}
