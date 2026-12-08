/**
 * The sprint's labels when the run ends, however it ended: a sprint still open has stopped
 * (`bdd-sprint-blocked`), a closed one is done. `kind` (input) is the kind of sprint the calling
 * workflow builds: a ticket of another kind, or no sprint at all (the claim refused it), keeps its
 * labels and gets no comment.
 *
 * A stopped sprint also gets the reason on its ticket (the design: a stop says why on the
 * ticket), in one comment this node keeps up to date: the steps of this run that failed, each
 * with the first lines of its error, read from the engine's node-outcome listing (`outcomes()`,
 * `$NODE_OUTCOMES_FILE`: every node of the run, its state and a failed node's error; Archon's
 * workflow-language reference, "Reading what other nodes did"). A refusal's own words travel this
 * way, such as "take the order"'s way back with `redo` or `reset`, `bdd-deliver`'s technical stops
 * and the bounds of both loops. When the listing cannot be read, or records no failed step (the
 * run was cancelled), the comment says so. The same node, with the same comment, ends both ships.
 */

import { emit, input, outcomes, refuse, runId } from 'archon:script';
import { viewIssue } from '../issue.ts';
import { upsertComment } from '../pr.ts';
import { setLabels } from '../../.bdd/labels.ts';
import { sprintMarker, thisIssue } from '../../.bdd/tickets.ts';

const STOP_MARKER = '<!-- bdd:ship-stopped -->';
const ERROR_LINES = 6;

interface NodeOutcome {
  readonly node_id?: unknown;
  readonly state?: unknown;
  readonly error?: unknown;
  readonly loop_group_path?: unknown;
}

/** The steps of this run that failed, with the first lines of each error; null when unreadable. */
function failedSteps(run: string): { step: string; error: string }[] | null {
  let listing: { run_id?: unknown; nodes?: unknown };
  try {
    listing = outcomes() as unknown as { run_id?: unknown; nodes?: unknown };
  } catch {
    return null;
  }
  if (listing.run_id !== run || !Array.isArray(listing.nodes)) return null;
  return (listing.nodes as NodeOutcome[])
    .filter(n => n.state === 'failed' && typeof n.node_id === 'string')
    .map(n => {
      const frames = Array.isArray(n.loop_group_path) ? (n.loop_group_path as { iteration?: unknown }[]) : [];
      const round = frames.length > 0 && typeof frames[frames.length - 1].iteration === 'number'
        ? ` (round ${String(frames[frames.length - 1].iteration)})`
        : '';
      return {
        step: `${n.node_id as string}${round}`,
        error: (typeof n.error === 'string' ? n.error : 'no error recorded').trim().split('\n').slice(0, ERROR_LINES).join('\n'),
      };
    });
}

function stopComment(kind: string, run: string): string {
  const ship = kind === 'foundation' ? 'bdd-foundation-ship' : 'bdd-sprint-ship';
  const failed = failedSteps(run);
  const head = `${STOP_MARKER}\n\n**${ship} stopped before its merge** (run \`${run}\`).`;
  if (failed === null) {
    return `${head}\n\nThe run's steps could not be read; \`archon workflow get ${run} --verbose\` shows which step stopped it and why.`;
  }
  if (failed.length === 0) {
    return `${head}\n\nNo step of the run failed: it was cancelled or interrupted. Resume it, or start the ship again on this ticket.`;
  }
  const lines = failed.map(f => `- \`${f.step}\`:\n\n  ~~~~text\n${f.error.split('\n').map(l => `  ${l}`).join('\n')}\n  ~~~~`);
  return `${head}\n\n${failed.length === 1 ? 'The step that stopped it' : 'The steps that failed'}:\n\n${lines.join('\n')}\n\nWhat each step says is the way on: resume the run once its cause is fixed, or, where it says so, gather the sprint's requirements again.`;
}

function main(): void {
  const kind = input('kind').trim();
  if (kind !== 'coding' && kind !== 'foundation') throw new Error(`kind must be coding or foundation, not ${JSON.stringify(kind)}`);
  const sprint = thisIssue();
  const view = viewIssue(sprint);
  let marker: ReturnType<typeof sprintMarker> = null;
  try {
    marker = sprintMarker(view.body);
  } catch {
    marker = null;
  }
  if (marker === null || marker.kind !== kind) {
    emit({ open: view.state === 'open', labels: [...view.labels].sort() });
    return;
  }
  const open = view.state === 'open';
  if (open) upsertComment({ kind: 'issue', ref: sprint }, STOP_MARKER, stopComment(kind, runId()));
  const labels = open
    ? setLabels(sprint, ['bdd-sprint-blocked'], ['bdd-sprint-active'])
    : setLabels(sprint, [], ['bdd-sprint-active', 'bdd-sprint-blocked']);
  emit({ open, labels });
}

try {
  main();
} catch (error) {
  refuse(`sprint-labels: ${error instanceof Error ? error.message : String(error)}`);
}
