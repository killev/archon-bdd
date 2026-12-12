/**
 * Publish everything this run wrote into the product issue: every file new or changed in
 * the checkout (outside .archon/, the project's own Archon settings) as a `file` section, a binary one as `file64`,
 * a summary comment with the features, and the manifest, now complete. Cumulative: what the
 * run saved as it went and did not change is not written again. Read back and compared by
 * tickets.publish. The product ticket is the transport of what is not delivered yet;
 * docs/ on the default branch stays the truth of what is.
 *
 * The owner approved the list: every answer a sprint handed upward
 * (docs/requirements/plan/upward.yaml; rc.23, E46) is settled by it, and bdd-split files the next
 * sprint again.
 */

import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { emit, input, packDir, refuse } from 'archon:script';
import { viewIssue } from '../../.shared/issue.ts';
import { upsertComment } from '../../.shared/pr.ts';
import { UPWARD_MARKER, type UpwardEntry, upwardComment } from '../../.shared/upward.ts';
import { manifestFull, publish, type Section, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

const SUMMARY_MARKER = '<!-- bdd:summary -->';
const UPWARD = 'docs/requirements/plan/upward.yaml';

/** The files this run added or changed, as they are now (a file it deleted is not published). */
function changedFiles(): string[] {
  const out = execFileSync('git', ['ls-files', '-z', '--others', '--modified', '--exclude-standard'], { encoding: 'utf8' });
  return [...new Set(out.split('\0'))]
    .filter(path => path !== '' && existsSync(path))
    .filter(path => !path.startsWith('.archon/'))
    .sort();
}

function section(path: string): Section {
  const bytes = new Uint8Array(readFileSync(path));
  try {
    return { path, kind: 'file', content: new TextDecoder('utf-8', { fatal: true }).decode(bytes) };
  } catch {
    return { path, kind: 'file64', content: bytes };
  }
}

function main(): void {
  const issue = thisIssue();
  const features = JSON.parse(input('features')) as { id: string; title: string; depends_on: string[] }[];
  if (existsSync(UPWARD)) {
    const settled = JSON.parse(
      execFileSync('python3', ['-B', join(packDir(), '.shared/gates/upward.py'), 'settle', UPWARD], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] })
    ) as UpwardEntry[];
    // The one comment on these answers says they are taken in, so nobody starts this again for them.
    if (settled.length > 0) {
      upsertComment(
        { kind: 'issue', ref: issue },
        UPWARD_MARKER,
        upwardComment(
          "## bdd: the owner's answers change the feature list",
          'The feature list took in the owner\'s answers (the table). bdd-split files the next sprint.',
          settled
        )
      );
    }
  }
  const files = changedFiles();
  if (!files.includes('docs/requirements/product.brief.md')) files.unshift('docs/requirements/product.brief.md');
  // Files the run deleted after saving them leave the manifest.
  const before = manifestFull(retriedRead(() => viewIssue(issue).body));
  const remove = (before?.entries ?? []).map(entry => entry.path).filter(path => !existsSync(path));
  const rows = features.map(f => `| \`${f.id}\` | ${f.title} | ${f.depends_on.map(d => `\`${d}\``).join(', ') || '—'} |`);
  // The summary first: the manifest marked complete is the last write, so a stop before it
  // leaves work saved part way, which the next run continues, never a ticket half published.
  upsertComment(
    { kind: 'issue', ref: issue },
    SUMMARY_MARKER,
    [
      SUMMARY_MARKER,
      '## bdd: the product is split into features',
      `${features.length} feature(s), and the rules every feature holds (docs/requirements/plan/rules.md); ${files.length} file(s) below. bdd-split files the sprints one after another, and each sprint gathers its architecture and its features' requirements before it is built.`,
      '| Feature | What | Depends on |\n|---|---|---|\n' + rows.join('\n'),
    ].join('\n\n')
  );
  const entries = publish(issue, files.map(section), { cumulative: true, complete: true, remove });
  emit({ outcome: 'ready', number: issue.number, files: entries.length, features: features.length });
}

try {
  main();
} catch (error) {
  refuse(`bdd-requirements publish: ${error instanceof Error ? error.message : String(error)}`);
}
