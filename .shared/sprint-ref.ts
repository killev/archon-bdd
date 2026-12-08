/**
 * The sprint a composed block works on, from the block's own inputs (an included workflow reads
 * only the inputs it declares: not its caller's `number`, `repo_host` or `repo_path`): `repo`
 * (host/owner/name, the claim's) and `sprint` (the sprint issue's number).
 */

import type { QualifiedPr } from './identity.ts';

export function sprintRef(repo: string, sprint: string): QualifiedPr {
  const m = /^([A-Za-z0-9.-]+)\/([A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+)$/.exec(repo.trim());
  if (m === null) throw new Error(`repo must be host/owner/name, not ${JSON.stringify(repo)}`);
  const number = Number(sprint);
  if (!Number.isInteger(number) || number <= 0) throw new Error(`sprint must be the sprint issue's number, not ${JSON.stringify(sprint)}`);
  return { repo: { host: m[1].toLowerCase(), path: m[2] }, number };
}
