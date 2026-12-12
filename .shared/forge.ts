/**
 * The pack's one way to the forge: `forge` of `archon:script`, with a transient failure tried
 * again. Every script of the pack but .bdd/labels.ts and .bdd/tickets.ts (their own .bdd/retry.ts)
 * imports `forge` from here (fakes/lint-pack.py holds it to that), so no other call site can skip the
 * rule below.
 *
 * Transient: the failure's kind is `unavailable` or `timeout`, or its HTTP status is 500 or above
 * (S17-2's review comment: `unavailable`, 504, `outcome_unknown`). Never: a status from 400 to 499
 * (a rate limit included), any other kind, a refusal that carries what the forge observed, or a
 * host that gave no answer at all (`HostCommandError`, not a forge failure).
 *
 * Three attempts in all, after waits of 30 s and 60 s (`BDD_FORGE_WAIT_MS`, set by the fakes,
 * shortens each wait to at most that many milliseconds; it never changes the number of
 * attempts). Each retry writes one line to stderr; stdout stays the node's JSON. After the third
 * failure the forge's own error is thrown, as without this module.
 *
 * How each operation is tried again:
 * - a read (READS): the same call again;
 * - a write that sets a state or is keyed by a marker (STATE_WRITES): the same call again, also
 *   after an unknown or unverified outcome: a second call finds what the first left and writes
 *   the same state (the forge reads the marked comment, the label, the body before it writes);
 * - a write that adds something new each time (`pr.create`, `pr.thread.reply`): after a refusal
 *   (nothing was written) the same call again; after an unknown or unverified outcome, the forge
 *   is read back first (READ_BACK), and only a read that shows nothing lets the write go again;
 * - `workitem.create`: again only after a refusal; an unknown outcome fails as before rc.18, and
 *   the resume's same call recovers the issue by its marker;
 * - any other operation, `pr.merge` above all, is never tried again (sprint-merge.ts reconciles
 *   a merge itself). A new operation is classed here before it is retried.
 *
 * GitHub's own forge plugin already retries a read itself (up to three times) and never a write;
 * the retries here come on top of that.
 */

import { createHash } from 'node:crypto';
import { forge as hostForge, ForgeError, type ForgeOperations } from 'archon:script';

type Op = keyof ForgeOperations;
type Request<O extends Op> = ForgeOperations[O]['request'];
type Result<O extends Op> = ForgeOperations[O]['result'];

const ATTEMPTS = 3;
const WAITS_MS = [30_000, 60_000];

const READS: ReadonlySet<Op> = new Set<Op>([
  'resolve',
  'pr.view',
  'workitem.view',
  'workitem.comments',
  'pr.threads',
  'repo.labels.list',
]);

const STATE_WRITES: ReadonlySet<Op> = new Set<Op>([
  'comment.upsert',
  'workitem.comment.upsert',
  'pr.edit-body',
  'workitem.edit-body',
  'workitem.close',
  'pr.ready',
  'pr.draft',
  'pr.thread.resolve',
  'workitem.label.add',
  'workitem.label.remove',
  'repo.label.ensure',
]);

const AFTER_REFUSAL: ReadonlySet<Op> = new Set<Op>(['workitem.create']);

/** What a write that adds something new left, read back from the forge; undefined when nothing. */
const READ_BACK: { readonly [O in Op]?: (request: Request<O>) => Result<O> | undefined } = {
  // The open pull request with this head is the one the lost answer opened.
  'pr.create': request => {
    const view = hostForge('pr.view', {
      selector: { kind: 'head', repo: request.repo, headRepo: request.headRepo, head: request.head },
    });
    if (view === null) return undefined;
    return { target: { repo: view.pr.repo, number: view.pr.number }, outcome: 'applied', changed: true, pr: view.pr };
  },
  // The thread whose last comment is this reply took it.
  'pr.thread.reply': request => {
    const thread = hostForge('pr.threads', { ref: request.ref }).threads.find(t => t.id === request.thread);
    const last = thread?.comments.at(-1);
    if (thread === undefined || last === undefined || last.body.trimEnd() !== request.body.trimEnd()) return undefined;
    return {
      target: request.ref,
      outcome: 'applied',
      changed: true,
      thread: thread.id,
      comment: {
        ref: request.ref,
        id: last.id,
        url: last.url,
        bodyDigest: createHash('sha256').update(last.body).digest('hex'),
      },
    };
  },
};

/** A failure a later attempt may not meet. */
export function transient(error: ForgeError): boolean {
  const { kind, status } = error.failure.error;
  if (status !== undefined && status >= 400 && status < 500) return false;
  const mutation = error.mutation;
  if (
    mutation?.outcome === 'refused' &&
    (mutation.observed !== undefined || mutation.workitem !== undefined || mutation.label !== undefined)
  ) {
    return false;
  }
  return kind === 'unavailable' || kind === 'timeout' || (status !== undefined && status >= 500);
}

function waitMs(attempt: number): number {
  const wait = WAITS_MS[Math.min(attempt, WAITS_MS.length) - 1] ?? 0;
  const cap = Number(process.env.BDD_FORGE_WAIT_MS);
  return process.env.BDD_FORGE_WAIT_MS !== undefined && process.env.BDD_FORGE_WAIT_MS !== '' && Number.isFinite(cap)
    ? Math.min(wait, Math.max(0, cap))
    : wait;
}

function say(op: Op, attempt: number, error: ForgeError, wait: number, what: string): void {
  const { kind, status } = error.failure.error;
  const outcome = error.mutation?.outcome;
  console.error(
    `forge: ${op} failed (attempt ${String(attempt)} of ${String(ATTEMPTS)}: ${kind}` +
      `${status === undefined ? '' : `, status ${String(status)}`}${outcome === undefined ? '' : `, ${outcome}`}); ` +
      `${what} in ${String(Math.round(wait / 1000))} s`
  );
}

/**
 * Run one forge operation through the host, as `forge` of `archon:script` does, trying a
 * transient failure again (above). Throws what that `forge` throws.
 */
export function forge<O extends Op>(op: O, request: Request<O>): Result<O> {
  const readBack = READ_BACK[op] as ((request: Request<O>) => Result<O> | undefined) | undefined;
  const retried = READS.has(op) || STATE_WRITES.has(op) || AFTER_REFUSAL.has(op) || readBack !== undefined;
  let look = false;
  for (let attempt = 1; ; attempt += 1) {
    try {
      if (look && readBack !== undefined) {
        const found = readBack(request);
        if (found !== undefined) {
          console.error(`forge: ${op}: the forge shows the earlier attempt's write; it is not sent again`);
          return found;
        }
      }
      return hostForge(op, request);
    } catch (error) {
      if (!(error instanceof ForgeError)) throw error;
      // A failed read-back (another operation) keeps `look`: the write is not sent blind.
      const reading = error.op !== op;
      if (AFTER_REFUSAL.has(op) && error.mutation?.outcome !== 'refused') throw error;
      if (!retried || !transient(error) || attempt === ATTEMPTS) throw error;
      if (!reading) look = readBack !== undefined && error.mutation?.outcome !== 'refused';
      const wait = waitMs(attempt);
      say(error.op, attempt, error, wait, look ? 'reading back, then trying again' : 'trying again');
      Bun.sleepSync(wait);
    }
  }
}
