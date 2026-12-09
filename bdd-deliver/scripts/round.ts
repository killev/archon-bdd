/**
 * The end of one round of bdd-deliver: done, another round, a question for a person, or a
 * technical stop. Nothing here judges the code; it reads the round's typed results.
 *
 * - A machine failure the writer reported, a validation that could not run, or a conflict with
 *   the task text or the pack's format stops the run with that reason (plan R3, R9): no person
 *   can answer it, and it is fixed after the run.
 * - Fixable work outranks a question (plan R6): a failing validation, a finding for the writer, an
 *   unresolved review thread start another round, and no person is asked while one is open.
 * - With nothing fixable left, every question goes to a person at once: the reviewer's findings
 *   for a person (a disagreement after two answered rounds among them, plan R2), the writer's
 *   conflicts, a thread that needs a decision. Who is asked follows from the ids.
 * - Done: the validation passed at this head, the review is ready, no thread is open, and the pull
 *   request was marked ready.
 * - A round whose writer changed nothing and answered nothing, after no amendment, would only
 *   repeat itself: that is a technical stop, not another round (plan, step 6, from the step-7
 *   review).
 *
 * - A round whose answer was recorded is an amending round, also when it is resumed after the
 *   amendment's commit (its later steps then skip); an unchanged head is then another round.
 * - The ids an answer changed wait in `bdd-deliver/reopened.json` until a review has read them:
 *   when the reviewer ran this round, the ids it was given are taken out.
 *
 * The bound (6 rounds; each answer permits one more) is the loop's own `max_iterations`.
 * Carried to the next round: the last published report (a round with no review keeps the one
 * before), the failing validation's output, and the writer's conflicts not asked yet.
 */

import { existsSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, refuse } from 'archon:script';

type Role = 'architect' | 'owner';

interface Question {
  readonly role: Role;
  readonly ids: readonly string[];
  readonly question: string;
}

const bool = (name: string): boolean | null => {
  const raw = input(name).trim();
  return raw === '' || raw === 'null' ? null : raw === 'true';
};
const text = (name: string): string => {
  const raw = input(name).trim();
  return raw === 'null' ? '' : raw;
};
const json = <T>(name: string, empty: T): T => {
  const raw = text(name);
  return raw === '' ? empty : (JSON.parse(raw) as T);
};

/** Who is asked about these ids (plan, "who is asked"): a decision, the architect; only rules, the owner. */
function roleOf(ids: readonly string[], kind: string): Role {
  if (ids.some(id => !id.includes('/'))) return 'architect';
  if (ids.length > 0) return 'owner';
  return kind === 'foundation' ? 'architect' : 'owner';
}

/** The ids each finding of the published report quotes, for the reviewer's questions. */
function findingIds(reportJson: string): Map<string, string[]> {
  const ids = new Map<string, string[]>();
  if (reportJson === '' || !existsSync(reportJson)) return ids;
  const report = JSON.parse(readFileSync(reportJson, 'utf8')) as { findings?: { id: string; ids?: string[] }[] };
  for (const f of report.findings ?? []) ids.set(f.id, f.ids ?? []);
  return ids;
}

function render(questions: readonly Question[]): string {
  return questions
    .map((q, i) => `**Q${String(i + 1)}** (for the ${q.role}${q.ids.length > 0 ? `; ${q.ids.join(', ')}` : ''}): ${q.question}`)
    .join('\n\n');
}

try {
  const round = Number(input('round'));
  const kind = input('kind');
  const machine = json<string[]>('machine', []);
  const named = json<{ ids: string[]; why: string }[]>('conflicts', []);
  // A conflict the writer named in an earlier round and that no person was asked about yet is carried
  // until it is asked; the writer naming it again (the same ids) is the same conflict.
  const key = (c: { ids: string[] }): string => [...c.ids].sort().join(',');
  const carriedConflicts = json<{ ids: string[]; why: string }[]>('prev_conflicts', []);
  const conflicts = [...named, ...carriedConflicts.filter(c => !named.some(n => key(n) === key(c)))];
  const validation = text('validation_verdict');
  // One reviewer ran, the one of the order's kind; the other's inputs arrive null.
  const side = text('foundation_verdict') !== '' ? 'foundation' : 'sprint';
  const review = text(side === 'foundation' ? 'foundation_verdict' : 'sprint_verdict');
  const reviewed = (field: 'report' | 'report_json' | 'asks'): string =>
    side === 'foundation'
      ? text(field === 'report' ? 'foundation_report' : field === 'report_json' ? 'foundation_report_json' : 'foundation_asks')
      : text(field === 'report' ? 'sprint_report' : field === 'report_json' ? 'sprint_report_json' : 'sprint_asks');
  const threadsOpen = Number(text('threads_open') || '0');
  const reportJson = reviewed('report_json') || text('prev_report_json');
  const carried = {
    rounds: round,
    report: reviewed('report') || text('prev_report'),
    report_json: reportJson,
    validation_red: validation === 'repair' ? text('validation_output') : '',
    pr_url: text('pr_url') || text('prev_pr_url'),
    threads_open: review === '' ? Number(text('prev_threads_open') || '0') : threadsOpen,
    verdict: review === '' ? (validation === 'repair' ? 'red' : '') : review,
  };

  if (machine.length > 0) throw new Error(`the writer reports that the machine failed it: ${machine.join(' | ')}`);
  if (validation === 'stop') throw new Error(`the validation could not run: ${text('validation_reason') || 'no reason given'}`);
  if (validation !== 'pass' && validation !== 'repair') throw new Error(`the validation gave no verdict (${JSON.stringify(validation)})`);
  const ownText = conflicts.filter(c => c.ids.some(id => id === 'task' || id === 'format'));
  if (ownText.length > 0) {
    throw new Error(`the writer finds the pack's own text in conflict (fixed after the run, plan R9): ${ownText.map(c => c.why).join(' | ')}`);
  }

  const questions: Question[] = [];
  if (review !== '') {
    const ids = findingIds(reportJson);
    const raw = reviewed('asks');
    for (const ask of (raw === '' ? [] : JSON.parse(raw)) as { finding: string; role: Role; question: string }[]) {
      questions.push({ role: ask.role, ids: ids.get(ask.finding) ?? [], question: `${ask.question} (the review's ${ask.finding})` });
    }
  }
  for (const c of conflicts) questions.push({ role: roleOf(c.ids, kind), ids: c.ids, question: `The writer cannot meet both: ${c.why}` });
  if (bool('settle_ask') === true) {
    questions.push({ role: roleOf([], kind), ids: [], question: `A review thread needs a decision this run cannot make: ${text('settle_summary')}` });
  }

  if (review !== '') {
    const pending = join(artifactsDir(), 'bdd-deliver', 'reopened.json');
    const given = new Set(json<string[]>('given', []));
    if (given.size > 0 && existsSync(pending)) {
      const left = (JSON.parse(readFileSync(pending, 'utf8')) as string[]).filter(id => !given.has(id));
      writeFileSync(`${pending}.tmp`, JSON.stringify(left));
      renameSync(`${pending}.tmp`, pending);
    }
  }

  const fixable = validation === 'repair' || review === 'correct' || carried.threads_open > 0;
  const amended = text('recorded') !== '';
  const stuck = bool('changed') === false && bool('answered') !== true && !amended;
  let out: { done: boolean; ask: boolean; reason: string; summary: string };
  if (fixable) {
    if (stuck && named.length === 0) {
      throw new Error(
        `round ${String(round)}: the writer changed nothing and answered nothing, and the round still has work ` +
          `(${validation === 'repair' ? 'the validation fails' : review === 'correct' ? 'findings for the writer' : 'open review threads'}); another round would repeat it`
      );
    }
    if (stuck) {
      out = { done: false, ask: true, reason: 'writer_conflict', summary: `The writer changed nothing and names ${String(conflicts.length)} conflict(s) for a person.` };
    } else {
      const why = validation === 'repair' ? 'the validation fails' : review === 'correct' ? 'findings for the writer are open' : 'review threads are open';
      out = { done: false, ask: false, reason: 'another_round', summary: `Round ${String(round)}: ${why}; another round.` };
    }
  } else if (questions.length > 0) {
    out = { done: false, ask: true, reason: 'ask', summary: `Round ${String(round)}: ${String(questions.length)} question(s) for a person, nothing fixable left.` };
  } else if (review === 'ready' && bool('ready') === true) {
    out = { done: true, ask: false, reason: 'delivered', summary: `Round ${String(round)}: the validation passed, the review is ready, the pull request is ready.` };
  } else {
    throw new Error(`round ${String(round)} ended with nothing to fix, nothing to ask and no ready pull request (review ${JSON.stringify(review)}, ready ${JSON.stringify(text('ready'))})`);
  }
  const asked = out.ask ? questions : [];
  // Asked conflicts are settled by the answer; those not asked yet wait for the next round.
  emit({ ...out, ...carried, questions: render(asked), asks: JSON.stringify(asked), conflicts: JSON.stringify(out.ask ? [] : conflicts) });
} catch (error) {
  refuse(`bdd-deliver round: technical stop: ${error instanceof Error ? error.message : String(error)}`);
}
