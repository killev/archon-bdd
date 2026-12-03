/**
 * Forge calls that survive a moment of GitHub trouble (a 5xx, a timeout, the rate limit, an
 * answer lost on its way back). A read is simply tried again. A write the forge refused wrote
 * nothing and is tried again. A write whose outcome the host does not know, or could not
 * verify, may have landed: `landed` reads whether its effect is there, and only an answer of
 * "not there" lets it be written again; a read that fails ends it, never a blind write. Three
 * tries, with a growing pause (a minute after the rate limit); any other failure is thrown at
 * once.
 */

import { ForgeError } from 'archon:script';

const TRIES = 3;

/** A refusal a later try may not meet. */
function passing(error: ForgeError): boolean {
  const status = error.failure.error.status ?? 0;
  return ['unavailable', 'rate_limited', 'timeout'].includes(error.kind) || (error.kind === 'forge_error' && status >= 500);
}

function pause(error: ForgeError, attempt: number): void {
  Bun.sleepSync(error.kind === 'rate_limited' ? 60_000 : 2000 * attempt * attempt);
}

export function retriedRead<T>(read: () => T): T {
  for (let attempt = 1; ; attempt += 1) {
    try {
      return read();
    } catch (error) {
      if (!(error instanceof ForgeError) || !passing(error) || attempt === TRIES) throw error;
      pause(error, attempt);
    }
  }
}

export function retriedWrite(write: () => void, landed: () => boolean): void {
  for (let attempt = 1; ; attempt += 1) {
    try {
      write();
      return;
    } catch (error) {
      if (!(error instanceof ForgeError)) throw error;
      const outcome = error.mutation?.outcome;
      if (outcome !== undefined && outcome !== 'refused') {
        // It may have landed: look first; a failed look throws.
        pause(error, attempt);
        if (retriedRead(landed)) return;
        if (attempt === TRIES) throw error;
        continue;
      }
      if (!passing(error) || attempt === TRIES) throw error;
      pause(error, attempt);
    }
  }
}
