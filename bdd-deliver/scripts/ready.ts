/**
 * Mark the sprint's pull request ready (design, section 5): only when the review's verdict is
 * ready, no review thread is open, and the validation ran at this very head, which is also the
 * pull request's head. Otherwise it says not ready and touches nothing. With a ready verdict and
 * no open thread, heads that differ refuse (something was pushed after the review).
 *
 * Bound inputs: pr (the record archon-pr returned), validated (the head the validation ran at),
 * foundation_verdict and sprint_verdict (the reviewer of the order's kind ran; the other is
 * null), open (the review threads still unresolved).
 */

import { emit, input, refuse } from 'archon:script';
import { nodeStartCommit } from '../../.shared/checkout.ts';
import { type PrRecord } from '../../.shared/identity.ts';
import { nullableJson } from '../../.shared/inputs.ts';
import { setPrDraft, viewPr } from '../../.shared/pr.ts';

function main(): void {
  const pr = nullableJson(input('pr')) as PrRecord | null;
  if (pr === null) throw new Error('no pull request to mark ready');
  const head = nodeStartCommit();
  const verdict = [input('foundation_verdict'), input('sprint_verdict')].map(v => v.trim()).find(v => v !== '' && v !== 'null') ?? '';
  const open = Number(input('open').trim() === 'null' ? 'NaN' : input('open'));
  if (verdict !== 'ready' || open !== 0) {
    emit({ ready: false, head, url: pr.url });
    return;
  }
  const validated = input('validated').trim();
  if (validated !== head) throw new Error(`the validation ran at ${validated || 'no head'}, the checkout is at ${head}`);
  const view = viewPr(pr).pr;
  if (view.head_revision !== head) {
    throw new Error(`the pull request's head is ${String(view.head_revision)}, the reviewed head is ${head}: something was pushed after the review`);
  }
  const after = setPrDraft(pr, false);
  if (after.is_draft) throw new Error(`${pr.url} still reads as a draft after it was marked ready`);
  emit({ ready: true, head, url: pr.url });
}

try {
  main();
} catch (error) {
  refuse(`bdd-deliver ready: ${error instanceof Error ? error.message : String(error)}`);
}
