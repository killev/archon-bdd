/**
 * What the writer handed back this round, read by script (plan R2, R3): its answers to the last
 * report's findings, its conflicts (two frozen texts that cannot both hold: they go to a person)
 * and its machine failures (the run stops), from the JSON file its input named; and whether it
 * changed anything (the head moved since the round's writer started).
 *
 * A missing file reads as three empty lists. A file that is not the agreed shape refuses: the
 * round cannot tell an answer from noise.
 *
 * Every finding for the writer the last report left open gets an answer for the reviewer: one the
 * writer did not answer is written as declined with no evidence given, so the reviewer judges it
 * and the dispute count of plan R2 runs, instead of the finding being raised again unanswered
 * until the rounds run out. `answered` stays what the writer itself answered.
 *
 * Bound inputs: writer (the file's path), dir (the round's folder; `answers.md` is written there
 * for the reviewer), before (the checkout when the writer started: `$brief.execution.checkoutStart`),
 * report_json (the last published report; empty when there is none).
 */

import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { emit, input, refuse } from 'archon:script';
import { nodeStartCommit, observedCommit } from '../../.shared/checkout.ts';

interface WriterAnswer {
  readonly finding: string;
  readonly answer: 'fixed' | 'declined';
  readonly evidence: string;
}

interface Conflict {
  readonly ids: readonly string[];
  readonly why: string;
}

const isText = (v: unknown): v is string => typeof v === 'string' && v.trim() !== '';

function read(path: string): { answers: WriterAnswer[]; conflicts: Conflict[]; machine: string[] } {
  if (!existsSync(path)) return { answers: [], conflicts: [], machine: [] };
  const doc = JSON.parse(readFileSync(path, 'utf8')) as Record<string, unknown>;
  const answers = Array.isArray(doc.answers) ? doc.answers : [];
  const conflicts = Array.isArray(doc.conflicts) ? doc.conflicts : [];
  const machine = Array.isArray(doc.machine) ? doc.machine : [];
  for (const a of answers as Record<string, unknown>[]) {
    if (!isText(a?.finding) || (a.answer !== 'fixed' && a.answer !== 'declined') || !isText(a.evidence)) {
      throw new Error(`${path}: an answer is { finding, answer: fixed|declined, evidence }, not ${JSON.stringify(a)}`);
    }
  }
  for (const c of conflicts as Record<string, unknown>[]) {
    if (!Array.isArray(c?.ids) || c.ids.length === 0 || !c.ids.every(isText) || !isText(c.why)) {
      throw new Error(`${path}: a conflict is { ids: [...], why }, not ${JSON.stringify(c)}`);
    }
  }
  if (!machine.every(isText)) throw new Error(`${path}: machine is a list of sentences`);
  return { answers: answers as WriterAnswer[], conflicts: conflicts as Conflict[], machine: machine as string[] };
}

try {
  const { answers, conflicts, machine } = read(input('writer'));
  const before = observedCommit('the writer start', JSON.parse(input('before')));
  const changed = nodeStartCommit() !== before;
  const reportJson = input('report_json').trim();
  const open =
    reportJson !== '' && existsSync(reportJson)
      ? ((JSON.parse(readFileSync(reportJson, 'utf8')) as { findings?: { id: string; for: string }[] }).findings ?? [])
          .filter(f => f.for === 'writer')
          .map(f => f.id)
      : [];
  const answeredIds = new Set(answers.map(a => a.finding));
  const unanswered: WriterAnswer[] = open
    .filter(id => !answeredIds.has(id))
    .map(id => ({ finding: id, answer: 'declined', evidence: 'No evidence given: the writer did not answer this finding.' }));
  const all = [...answers, ...unanswered];
  let answersPath = '';
  if (all.length > 0) {
    answersPath = join(input('dir'), 'answers.md');
    const lines = all.map(a => `- **${a.finding}**: ${a.answer}. ${a.evidence.trim()}`);
    writeFileSync(answersPath, `# The writer's answers to the last report\n\n${lines.join('\n')}\n`);
  }
  emit({
    changed,
    answered: answers.length > 0,
    unanswered: unanswered.map(a => a.finding).join(','),
    answers: answersPath,
    conflicts: JSON.stringify(conflicts),
    machine: JSON.stringify(machine),
  });
} catch (error) {
  refuse(`bdd-deliver writer: ${error instanceof Error ? error.message : String(error)}`);
}
