/**
 * bdd-deliver's result for its ship (design, sub-workflow boundaries): `{ready, reason, pr_url,
 * summary}`. The rounds loop ends only on a delivered round; every other ending (a technical stop,
 * the bound) fails the run, so a completed delivery is ready.
 *
 * Bound input: rounds (the loop's final round output).
 */

import { emit, input, refuse } from 'archon:script';

try {
  const rounds = JSON.parse(input('rounds')) as { done?: boolean; reason?: string; pr_url?: string; summary?: string };
  if (rounds.done !== true) throw new Error(`the rounds ended without a delivered round: ${JSON.stringify(rounds)}`);
  emit({ outcome: 'delivered', ready: true, reason: rounds.reason ?? 'delivered', pr_url: rounds.pr_url ?? '', summary: rounds.summary ?? '' });
} catch (error) {
  refuse(`bdd-deliver report: ${error instanceof Error ? error.message : String(error)}`);
}
