/**
 * The snapshot's links, on the sprint issue and on its pull request (one comment each, replaced
 * in place: run again, it writes the same): the checked commit, the kept copy on this machine and
 * its Tailscale address, the test environment's permanent address and deployment, and the
 * evidence the merge requires. `evidence` (input) is the evidence node's record.
 */

import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, refuse } from 'archon:script';
import { upsertComment } from '../pr.ts';
import { sprintRef } from '../sprint-ref.ts';

const MARKER = '<!-- bdd:snapshot -->';

interface Evidence {
  readonly head: string;
  readonly base: string;
  readonly pr: number;
  readonly deploy: boolean;
  readonly validation: string;
  readonly attempts: number;
  readonly local: { url: string | null; project: string | null; revision: string | null } | null;
  readonly remote: { url: string | null; deployment: string | null; revision: string | null } | null;
  readonly tailscale: string | null;
}

function main(): void {
  const ev = JSON.parse(input('evidence')) as Evidence;
  if (!/^[0-9a-f]{40}$/.test(ev.head ?? '')) throw new Error('the evidence names no commit');
  const sprint = sprintRef(input('repo'), input('sprint'));
  const lines = [MARKER, '', `**Snapshot of \`${ev.head}\`** (pull request #${ev.pr}, on base \`${ev.base.slice(0, 12)}\`).`, ''];
  if (ev.deploy && ev.local && ev.remote) {
    lines.push(
      `- The test environment: ${ev.remote.url} (deployment \`${ev.remote.deployment}\`), answering \`${ev.remote.revision}\`.`,
      `- The kept copy on this machine: ${ev.tailscale ?? '(no Tailscale mapping)'} (local ${ev.local.url}, Docker project \`${ev.local.project}\`), answering \`${ev.local.revision}\`.`,
      `- Attempts: ${ev.attempts} (the deploy and its repairs). Validation: ${ev.validation}.`,
      '',
      'Both serve this commit before the merge. Should the merge stop after this, the test environment serves a commit that is not merged until the next snapshot.'
    );
  } else {
    lines.push('- No deploy target in the architecture: no deployment and no kept copy (the launch check of the validation still runs).');
  }
  const body = lines.join('\n');
  const issue = upsertComment({ kind: 'issue', ref: sprint }, MARKER, body);
  const pr = upsertComment({ kind: 'pr', ref: { repo: sprint.repo, number: ev.pr } }, MARKER, body);
  // The report reads this: the evidence counts for the merge only once its links are posted.
  writeFileSync(join(artifactsDir(), 'snapshot-published.json'), JSON.stringify({ head: ev.head, pr: ev.pr }));
  emit({ issue: issue.url, pr: pr.url, head: ev.head });
}

try {
  main();
} catch (error) {
  refuse(`snapshot-publish: ${error instanceof Error ? error.message : String(error)}`);
}
