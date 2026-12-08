/**
 * How the snapshot ended (bdd-snapshot's last node, run however the nodes before it ended): the
 * evidence at HEAD, or the reason it stopped, on the sprint issue, with what still serves (the
 * kept copy of the previous snapshot, the permanent address), and the run fails: no merge. The
 * candidates of this run are retired by `snapshot.py summary`; the copy serving stays.
 */

import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, packDir, refuse } from 'archon:script';
import { upsertComment } from '../pr.ts';
import { sprintRef } from '../sprint-ref.ts';

const STOP_MARKER = '<!-- bdd:snapshot-stopped -->';

interface Summary {
  readonly passed: boolean;
  readonly reason: string;
  readonly evidence?: Record<string, unknown>;
  readonly attempts?: number;
  readonly serving_local?: { sha: string; url: string } | null;
  readonly serving_remote?: { sha: string; url: string } | null;
  readonly unmerged_on_remote?: boolean;
}

function main(): void {
  const sprint = sprintRef(input('repo'), input('sprint'));
  const repo = `${sprint.repo.host}/${sprint.repo.path}`;
  const pr = input('pr').trim();
  const out = spawnSync('python3', [join(packDir(), '.shared/deploy/snapshot.py'), 'summary', '--repo', repo, '--pr', pr], {
    encoding: 'utf8',
  });
  let s: Summary;
  try {
    s = JSON.parse(out.stdout.trim()) as Summary;
  } catch {
    s = { passed: false, reason: `the snapshot's state could not be read: ${out.stdout}${out.stderr}`.slice(-1500) };
  }
  const marker = join(artifactsDir(), 'snapshot-published.json');
  const published = existsSync(marker) ? (JSON.parse(readFileSync(marker, 'utf8')) as { head?: string }).head : undefined;
  if (s.passed && s.evidence && published !== s.evidence.head) {
    s = { passed: false, reason: `the snapshot of ${String(s.evidence.head)} passed, but its links were not published on the issue and the pull request (resume the run)` };
  }
  if (s.passed && s.evidence) {
    emit({ passed: true, head: s.evidence.head, base: s.evidence.base, deploy: s.evidence.deploy, evidence: JSON.stringify(s.evidence) });
    return;
  }
  const lines = [
    STOP_MARKER,
    '',
    `The snapshot of pull request #${pr} stopped; the pull request is not merged.`,
    '',
    '~~~~',
    s.reason,
    '~~~~',
    '',
    s.serving_local ? `The kept copy of the previous snapshot still serves: ${s.serving_local.url} (\`${s.serving_local.sha}\`).` : 'No kept copy serves on this machine.',
    s.serving_remote ? `The test environment serves \`${s.serving_remote.sha}\` at ${s.serving_remote.url}.` : 'Nothing was deployed to the test environment yet.',
  ];
  if (s.unmerged_on_remote) lines.push('', 'The test environment now serves this pull request\'s head, which is not merged.');
  lines.push('', 'Fix what the reason names, then `archon workflow resume` this run: an attempt left open by an outage or a crash is continued, not counted again.');
  try {
    upsertComment({ kind: 'issue', ref: sprint }, STOP_MARKER, lines.join('\n'));
  } catch (error) {
    console.error(`snapshot-report: the reason could not be posted: ${error instanceof Error ? error.message : String(error)}`);
  }
  refuse(`the snapshot stopped: ${s.reason}`);
}

try {
  main();
} catch (error) {
  refuse(`snapshot-report: ${error instanceof Error ? error.message : String(error)}`);
}
