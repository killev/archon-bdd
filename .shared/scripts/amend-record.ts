/**
 * The first step of an amendment (C6, plan R7 and R9), in bdd-deliver and in bdd-tests (`stage`,
 * default `deliver`): the person's answer, word for word, into the
 * log of each role that was asked (the architect's `docs/architecture/architecture.owner.md`; the
 * owner's `docs/requirements/<feature>.owner.md` for each feature the question was about), with the
 * questions it answers. Every answer is logged, even one that changes nothing else.
 *
 * Safe to run twice (plan E1): a hidden marker names this run and the round that asked, so a round
 * run again logs nothing twice. When the amendment of that answer is already committed (its key is
 * in the history), it says so and the steps after it are skipped.
 *
 * The key names the run, the stage and the round that asked; the amendment's commit carries it as
 * `bdd-<stage>-amendment: <key>`, so the two loops of one ship never take each other's commit for
 * their own.
 *
 * Bound inputs: stage (deliver or tests), answer (the wait's text), questions (what the wait showed), asks (JSON
 * [{role, ids, question}]), kind, features (comma-separated, the order's), round (this round; the
 * answer is to the question the round before it asked).
 */

import { execFileSync } from 'node:child_process';
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname } from 'node:path';
import { emit, input, refuse, runId } from 'archon:script';

const ARCH_LOG = 'docs/architecture/architecture.owner.md';
const ownerLog = (feature: string): string => `docs/requirements/${feature}.owner.md`;

interface Asked {
  readonly role: 'architect' | 'owner';
  readonly ids: readonly string[];
}

function logsFor(asks: readonly Asked[], kind: string, features: readonly string[]): string[] {
  const logs = new Set<string>();
  for (const ask of asks) {
    if (ask.role === 'architect' || kind === 'foundation') {
      logs.add(ARCH_LOG);
      continue;
    }
    const named = ask.ids.filter(id => id.includes('/')).map(id => id.split('/')[0]);
    for (const feature of named.length > 0 ? named : features) logs.add(ownerLog(feature));
  }
  if (logs.size === 0) logs.add(kind === 'foundation' || features.length === 0 ? ARCH_LOG : ownerLog(features[0]));
  return [...logs].sort();
}

try {
  const answer = input('answer');
  if (answer.trim() === '') throw new Error('the last round asked a person and the answer is empty');
  const round = Number(input('round'));
  if (!Number.isInteger(round) || round < 2) throw new Error(`an amendment starts a round after the first, not round ${input('round')}`);
  const stage = input('stage').trim();
  if (stage !== 'deliver' && stage !== 'tests') throw new Error(`stage is deliver or tests, not ${JSON.stringify(stage)}`);
  const key = stage === 'deliver' ? `${runId()}:round-${String(round - 1)}` : `${runId()}:${stage}:round-${String(round - 1)}`;
  const kind = input('kind');
  const features = input('features').split(',').map(f => f.trim()).filter(Boolean);
  const asks = JSON.parse(input('asks').trim() || '[]') as Asked[];
  const committed =
    execFileSync('git', ['log', '-F', `--grep=bdd-${stage}-amendment: ${key}`, '--format=%H', '-1'], { encoding: 'utf8' }).trim() !== '';
  const marker = `<!-- bdd-${stage} ${key} -->`;
  const logged: string[] = [];
  for (const path of logsFor(asks, kind, features)) {
    const text = existsSync(path) ? readFileSync(path, 'utf8') : '';
    if (text.includes(marker)) {
      logged.push(path);
      continue;
    }
    if (text === '') {
      mkdirSync(dirname(path), { recursive: true });
      writeFileSync(path, '# The answers\n\nWord for word, as given, written by the workflow and never by an agent.\n');
    }
    const n = (readFileSync(path, 'utf8').match(/^## Round \d+\s*$/gm) ?? []).length + 1;
    appendFileSync(path, `\n## Round ${String(n)}\n\n${marker}\n\n### Asked\n\n${input('questions')}\n\n### Answered\n\n${answer}\n`);
    logged.push(path);
  }
  emit({ key, committed, logged });
} catch (error) {
  refuse(`amend-record: ${error instanceof Error ? error.message : String(error)}`);
}
