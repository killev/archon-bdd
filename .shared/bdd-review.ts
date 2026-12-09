/**
 * The report of bdd-review-foundation and bdd-review-sprint (design 1.1), and the rules that
 * hold no judgment: its shape, the join of two reports, the verify step's demotions, the count
 * of rounds the writer and the reviewer disagreed (plan R2), who is asked (decided by the ids a
 * finding quotes), and the verdict, computed from the findings alone.
 */

export const REVIEW_DIR = 'bdd-review';
export const PUBLISHED = 'published';
export const REVIEWED_HEAD = 'reviewed-head';
/** A finding the writer answered and the reviewer kept, this many rounds, goes to a person. */
export const DISPUTE_ROUNDS = 2;

export type Verdict = 'correct' | 'ask' | 'ready';
export type Role = 'architect' | 'owner';

export interface Finding {
  id: string;
  where: string;
  shows: string;
  expected: string;
  for: 'writer' | 'person';
  ids: string[];
  smaller: string;
  /** Set by settle: a finding the writer and the reviewer disagree on, after DISPUTE_ROUNDS. */
  disagreement?: { writer: string; rounds: number };
}

export interface Answer {
  finding: string;
  state: 'closed' | 'stands';
  writer: string;
  why: string;
}

export interface ReviewIdLine {
  id: string;
  /** The reviewer writes met, not met or not due; `not checked here` only settle writes (below). */
  state: 'met' | 'not met' | 'not due' | 'not checked here';
  saw: string;
  finding: string;
}

export interface Elsewhere {
  check: string;
  who: string;
  when: string;
}

export interface Report {
  findings: Finding[];
  answers: Answer[];
  review_ids: ReviewIdLine[];
  elsewhere: Elsewhere[];
  notes: string[];
  stopped: string;
}

export interface Vote {
  id: string;
  repeated: boolean;
  in_task: boolean;
  saw: string;
}

export interface Ask {
  finding: string;
  role: Role;
  question: string;
}

export interface Settled extends Report {
  round: number;
  head: string;
  verdict: Verdict;
  asks: Ask[];
  /** Per open finding for the writer: the rounds the writer answered it and it stood. */
  disputes: Record<string, number>;
  /** Findings the verify step could not repeat, or found outside the task. */
  dropped: { id: string; saw: string }[];
}

const text = (value: unknown): string => (typeof value === 'string' ? value : '');
const texts = (value: unknown): string[] => (Array.isArray(value) ? value.filter(v => typeof v === 'string') : []);
const objects = (value: unknown): Record<string, unknown>[] =>
  Array.isArray(value) ? value.filter((v): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v)) : [];

/** A reviewer's reply, read strictly: an unknown `for`, `state` or a finding with no id refuses. */
export function parseReport(raw: string, label: string): Report {
  let value: unknown;
  try {
    value = JSON.parse(raw);
  } catch {
    throw new Error(`${label}: the reviewer's reply is not JSON`);
  }
  if (typeof value !== 'object' || value === null || Array.isArray(value)) throw new Error(`${label}: the reply is not an object`);
  const r = value as Record<string, unknown>;
  const findings = objects(r.findings).map((f, i): Finding => {
    const who = text(f.for);
    if (who !== 'writer' && who !== 'person') throw new Error(`${label}: finding ${i + 1} is for ${JSON.stringify(who)}, not writer or person`);
    if (text(f.id).trim() === '') throw new Error(`${label}: finding ${i + 1} has no id`);
    return { id: text(f.id).trim(), where: text(f.where), shows: text(f.shows), expected: text(f.expected), for: who, ids: texts(f.ids), smaller: text(f.smaller) };
  });
  const answers = objects(r.answers).map((a): Answer => {
    const state = text(a.state);
    if (state !== 'closed' && state !== 'stands') throw new Error(`${label}: the answer about ${text(a.finding)} is ${JSON.stringify(state)}, not closed or stands`);
    return { finding: text(a.finding).trim(), state, writer: text(a.writer), why: text(a.why) };
  });
  const reviewIds = objects(r.review_ids).map((line): ReviewIdLine => {
    const state = text(line.state);
    if (state !== 'met' && state !== 'not met' && state !== 'not due') throw new Error(`${label}: ${text(line.id)} is ${JSON.stringify(state)}, not met, not met or not due`);
    return { id: text(line.id), state, saw: text(line.saw), finding: text(line.finding).trim() };
  });
  const elsewhere = objects(r.elsewhere).map((e): Elsewhere => ({ check: text(e.check), who: text(e.who), when: text(e.when) }));
  return { findings, answers, review_ids: reviewIds, elsewhere, notes: texts(r.notes), stopped: text(r.stopped).trim() };
}

/** Two reports of one round (the feature reviewer's `use` and `break`) as one: ids kept apart by prefix. */
export function joinReports(parts: { prefix: string; report: Report }[], previousIds: ReadonlySet<string>): Report {
  const known = (id: string, prefix: string): string => {
    if (prefix === '' || id.startsWith(`${prefix}-`) || previousIds.has(id)) return id;
    return `${prefix}-${id}`;
  };
  const joined: Report = { findings: [], answers: [], review_ids: [], elsewhere: [], notes: [], stopped: '' };
  const lines = new Map<string, ReviewIdLine>();
  for (const { prefix, report } of parts) {
    for (const f of report.findings) joined.findings.push({ ...f, id: known(f.id, prefix) });
    for (const a of report.answers) joined.answers.push({ ...a, finding: known(a.finding, prefix) });
    for (const line of report.review_ids) {
      const own = { ...line, finding: findingIdsOf(line.finding).map(id => known(id, prefix)).join(', ') };
      const had = lines.get(line.id);
      // One line per id: a `not met` some part showed wins over a `met`, a `met` over a `not due`.
      const rank = (s: ReviewIdLine['state']): number => ['not due', 'met', 'not met'].indexOf(s);
      if (!had || rank(own.state) > rank(had.state)) lines.set(line.id, own);
    }
    joined.elsewhere.push(...report.elsewhere);
    joined.notes.push(...report.notes);
    if (report.stopped !== '' && joined.stopped === '') joined.stopped = report.stopped;
  }
  joined.review_ids = [...lines.values()];
  const seen = new Set<string>();
  for (const f of joined.findings) {
    if (seen.has(f.id)) throw new Error(`two findings carry the id ${f.id}`);
    seen.add(f.id);
  }
  return joined;
}

/** The finding ids a `review_ids` line names: every `F<n>` in it (`U-F<n>`/`B-F<n>` after the
 *  sprint join), whatever joins them: "F1, F2", "F1 and F2", "F1; F2" (3a-analysis, change 3). */
export function findingIdsOf(finding: string): string[] {
  return [...new Set(finding.match(/\b(?:[UB]-)?F\d+\b/g) ?? [])];
}

/** The design's one refusal: a `not met` line that names no finding of the report, or names one
 *  the report does not hold. A line may name several findings (`F1, F2`). */
export function unbackedNotMet(report: Report): string[] {
  const ids = new Set(report.findings.map(f => f.id));
  return report.review_ids
    .filter(line => {
      if (line.state !== 'not met') return false;
      const named = findingIdsOf(line.finding);
      return named.length === 0 || named.some(id => !ids.has(id));
    })
    .map(line => line.id);
}

/** Who is asked about a finding for a person: the ids it quotes decide (plan, "who is asked"). */
export function roleOf(finding: Finding, kind: 'foundation' | 'coding'): Role {
  if (finding.ids.some(id => !id.includes('/'))) return 'architect'; // a decision: A12
  if (finding.ids.length > 0) return 'owner'; // only rules of features: counter/R3
  return kind === 'foundation' ? 'architect' : 'owner';
}

export function verdictOf(findings: readonly Finding[]): Verdict {
  if (findings.some(f => f.for === 'writer')) return 'correct';
  if (findings.some(f => f.for === 'person')) return 'ask';
  return 'ready';
}

function questionOf(f: Finding): string {
  if (f.disagreement) {
    return `The reviewer and the writer disagree about ${f.id} (${f.where}) after ${String(f.disagreement.rounds)} rounds. ` +
      `The reviewer: ${f.shows} Expected: ${f.expected} The writer: ${f.disagreement.writer} Which holds?`;
  }
  return `${f.shows} ${f.expected}`.trim();
}

/**
 * Settle one round: the verify step's votes (a writer finding it could not repeat, or found
 * outside the task, becomes a note; one without a vote stands), the disputes carried from the
 * last report, then who is asked and the verdict.
 */
export function settle(args: {
  report: Report;
  votes: readonly Vote[] | null;
  previous: Settled | null;
  kind: 'foundation' | 'coding';
  round: number;
  head: string;
}): Settled {
  const { report, votes, previous, kind } = args;
  const dropped: { id: string; saw: string; repeated: boolean }[] = [];
  let findings = report.findings.filter(f => {
    if (f.for !== 'writer' || votes === null) return true;
    const vote = votes.find(v => v.id === f.id);
    if (vote && (!vote.repeated || !vote.in_task)) {
      dropped.push({ id: f.id, saw: vote.saw, repeated: vote.repeated });
      return false;
    }
    return true;
  });
  const notes = [...report.notes, ...dropped.map(d => `${d.id} was not repeated within the task by the verify step: ${d.saw}`)];
  // A `not met` line stands on its finding. When the verify step drops that finding, the line
  // follows it, so the published report (the next round's memory) never shows a rule as not met
  // beside a verdict the finding no longer holds: `met` when the failure did not repeat; `not
  // checked here` when it repeated outside the task, with the reason.
  const review_ids = report.review_ids.map((line): ReviewIdLine => {
    if (line.state !== 'not met') return line;
    const named = findingIdsOf(line.finding);
    const kept = named.filter(id => !dropped.some(x => x.id === id));
    // The line stands while any finding it names stands; it follows only the last one dropped.
    if (kept.length > 0) return kept.length === named.length ? line : { ...line, finding: kept.join(', ') };
    const d = dropped.find(x => named.includes(x.id));
    if (!d) return line;
    return d.repeated
      ? { ...line, state: 'not checked here', finding: '', saw: `${line.saw} The verify step found ${d.id} outside the task: ${d.saw}` }
      : { ...line, state: 'met', finding: '', saw: `${line.saw} The verify step could not repeat ${d.id}: ${d.saw}` };
  });
  const disputes: Record<string, number> = {};
  findings = findings.map(f => {
    if (f.for !== 'writer') return f;
    const answer = report.answers.find(a => a.finding === f.id && a.state === 'stands');
    const before = previous?.disputes[f.id] ?? 0;
    const rounds = answer ? before + 1 : before;
    if (rounds >= DISPUTE_ROUNDS && answer) {
      return { ...f, for: 'person', disagreement: { writer: answer.writer, rounds } };
    }
    if (rounds > 0) disputes[f.id] = rounds;
    return f;
  });
  const asks = findings.filter(f => f.for === 'person').map(f => ({ finding: f.id, role: roleOf(f, kind), question: questionOf(f) }));
  return {
    ...report,
    findings,
    review_ids,
    notes,
    round: args.round,
    head: args.head,
    verdict: verdictOf(findings),
    asks,
    disputes,
    dropped,
  };
}

/** The report as people read it on the pull request. Nothing parses it. */
export function renderMarkdown(s: Settled, kind: 'foundation' | 'coding'): string {
  const out: string[] = [];
  out.push(`## ${kind === 'foundation' ? 'Foundation' : 'Sprint'} review, round ${String(s.round)}: ${s.verdict}`, '');
  out.push(`Head: \`${s.head}\`. The verdict is computed from the findings: any for the writer, correct; else any for a person, ask; else ready.`, '');
  const section = (title: string, lines: string[]): void => {
    if (lines.length === 0) return;
    out.push(`### ${title}`, '', ...lines, '');
  };
  section('Findings for the writer', s.findings.filter(f => f.for === 'writer').map(f =>
    `- **${f.id}** \`${f.where}\`: ${f.shows}\n  - Expected: ${f.expected}${f.smaller ? `\n  - Smaller fix: ${f.smaller}` : ''}`));
  section('Questions for a person', s.asks.map(a => `- **${a.finding}** (${a.role}): ${a.question}`));
  section('Answers to the last round', s.answers.map(a => `- ${a.finding}: ${a.state}. ${a.why}`));
  section('Held by review', s.review_ids.map(l => `- ${l.id}: ${l.state}${l.finding ? ` (${l.finding})` : ''}. ${l.saw}`));
  section('Checked elsewhere', s.elsewhere.map(e => `- ${e.check}: ${e.who}, ${e.when}`));
  section('Notes', s.notes.map(n => `- ${n}`));
  return `${out.join('\n').trim()}\n`;
}
