/**
 * File the next sprint, or close the product when no feature is left.
 *
 * A sprint is one issue whose body begins with its marker (.bdd/tickets.ts, `sprintMarker`):
 * `<!-- bdd:sprint <product> @foundation -->` for the foundation, a sprint with no feature
 * (bdd-foundation-ship builds it), `<!-- bdd:sprint <product> <feature>+<feature> -->` for a coding
 * sprint (bdd-sprint-ship builds it). The forge recovers the issue by its marker, so a rerun finishes
 * the one it filed instead of filing a second. It carries the sections sprint.py packed (the
 * product's files the default branch lacks; for a coding sprint its features'), the labels
 * `bdd-sprint` (and `bdd-foundation`), and a `part_of` link from its item to the product's,
 * which the run-ended binding follows to start bdd-sprint-requirements on it. The product
 * ticket then reads `bdd-in-delivery`.
 *
 * Reconciled, never filed twice: a recovered ticket that is closed is refused (its sprint was
 * filed and ended already); a recovered ticket that has a manifest is not published again
 * (filing writes the first; a later stage may have saved into it); `partial` from facts, an
 * open sprint filed only in part, is addressed by its number and must carry this run's marker.
 * Nothing is filed on a run with no item: its links and outcome would start nothing.
 */

import { readFileSync } from 'node:fs';
import { emit, input, item, linkItem, refuse } from 'archon:script';
import { closeIssue, createIssue, viewIssue } from '../../.shared/issue.ts';
import { ensureLabels, setLabels } from '../../.bdd/labels.ts';
import { upsertComment } from '../../.shared/pr.ts';
import { manifestFull, publish as publishSections, type Section, sprintMarkerText, thisIssue } from '../../.bdd/tickets.ts';
import { retriedRead } from '../../.bdd/retry.ts';

const PLAN_MARKER = '<!-- bdd:plan -->';

interface Choice {
  readonly path: 'complete' | 'foundation' | 'slice';
  readonly features: string[];
  readonly delivered: string[];
  readonly remaining: string[];
}

const quoted = (features: readonly string[]) => features.map(f => `\`${f}\``).join(', ');

function partialInput(): number | null {
  const raw = input('partial').trim();
  if (raw === '' || raw === 'null') return null;
  const number = Number(raw);
  if (!Number.isInteger(number) || number <= 0) throw new Error(`partial is no issue number: ${raw}`);
  return number;
}

function main(): void {
  const product = thisIssue();
  const choice = JSON.parse(input('choice')) as Choice;
  const partial = partialInput();
  if (choice.path === 'complete') {
    if (partial !== null) throw new Error(`sprint #${partial} was filed in part, and no feature is left to file: see to that sprint first`);
    upsertComment(
      { kind: 'issue', ref: product },
      PLAN_MARKER,
      `${PLAN_MARKER}\n\n## bdd: every feature is delivered\n\n${choice.delivered.map(f => `- \`${f}\``).join('\n')}`
    );
    setLabels(product, [], ['bdd-in-delivery', 'bdd-ready-for-split']);
    closeIssue(product, 'completed');
    emit({ outcome: 'complete', number: product.number, sprint: null, start: [] });
    return;
  }

  const foundation = choice.path === 'foundation';
  if (!foundation && choice.path !== 'slice') throw new Error(`unknown path ${String(choice.path)}`);
  const marker = sprintMarkerText({ product: product.number, kind: foundation ? 'foundation' : 'coding', features: choice.features });
  const title = foundation ? `Foundation (sprint of #${product.number})` : `${choice.features.join(' and ')} (sprint of #${product.number})`;
  const body = foundation
    ? [
        marker,
        `Part of #${product.number}. The foundation sprint: no feature. bdd-foundation-ship builds it.`,
        'It brings the architecture, the rules of `.alint.yml`, the language linter\'s configuration and how the app starts, stops and resets, and builds the running skeleton every feature is built on: every service the architecture names, the framework installed in an empty configuration, the deploy scripts, deployed. No page of a feature: the first feature, the first page a visitor sees working, is the next sprint, built on it.',
      ].join('\n\n')
    : [
        marker,
        `Part of #${product.number}. bdd-sprint-ship delivers it: requirements, then UI tests, then code.`,
        `Features: ${quoted(choice.features)}.`,
      ].join('\n\n');
  // The links and the outcome need the product's item: without one nothing would start the
  // sprint's requirements, so nothing is filed.
  if (item() === null) throw new Error(`this run is on no item: a sprint filed here would start nothing (run it on the product's item issue-${product.number})`);
  let sprint;
  if (partial !== null) {
    // The sprint filed in part is addressed directly, never created again: checked before
    // anything is written, since another marker means another sprint than this run's.
    sprint = { repo: product.repo, number: partial };
    const was = retriedRead(() => viewIssue(sprint));
    if (was.body.split(/\r?\n/, 1)[0] !== marker) {
      throw new Error(`sprint #${partial} was filed in part as another sprint than this run's (${marker}): the next sprint changed since; see to #${partial} first`);
    }
    ensureLabels(product.repo);
  } else {
    ensureLabels(product.repo);
    sprint = createIssue(product.repo, title, body, marker).issue;
  }
  const view = retriedRead(() => viewIssue(sprint));
  if (view.state !== 'open') {
    throw new Error(`sprint #${sprint.number} (${marker}) was filed before and is closed: its work should be on the default branch; it is not filed again`);
  }
  // Filed: its requirements are still to be gathered (bdd-foundation-requirements or
  // bdd-sprint-requirements, by kind), and the build
  // takes the sprint only once they are published (`requirements`). Filing writes the ticket's
  // first manifest; a ticket that has one keeps what it holds: a later stage may have saved
  // into it.
  if (manifestFull(view.body) === null) {
    const packed = JSON.parse(readFileSync(`${input('out')}/sections.json`, 'utf8')) as { path: string; kind: Section['kind']; file: string }[];
    const sections: Section[] = packed.map(s => {
      const raw = new Uint8Array(readFileSync(s.file));
      return { path: s.path, kind: s.kind, content: s.kind === 'file64' ? raw : new TextDecoder().decode(raw) };
    });
    publishSections(sprint, sections, { progress: ['filed'] });
  }
  setLabels(sprint, foundation ? ['bdd-sprint', 'bdd-foundation'] : ['bdd-sprint'], []);
  upsertComment(
    { kind: 'issue', ref: product },
    PLAN_MARKER,
    [
      PLAN_MARKER,
      '## bdd: the plan',
      `Delivered: ${quoted(choice.delivered) || 'nothing yet'}.`,
      foundation
        ? `Now: #${sprint.number}, the foundation (no feature: the architecture and the running skeleton every feature is built on).`
        : `Now: #${sprint.number}, ${quoted(choice.features)}.`,
      `Left after it: ${quoted(choice.remaining.filter(f => !choice.features.includes(f))) || 'nothing'}.`,
    ].join('\n\n')
  );
  setLabels(product, ['bdd-product', 'bdd-in-delivery'], ['bdd-ready-for-split']);
  // Linked last: a run that stopped before here is rerun and recovers its sprint by marker,
  // instead of being refused for an open sprint it never finished filing (facts.ts lets a
  // sprint without its `depends_on` link through as `partial`). The part_of link is what
  // starts the sprint's requirements; the product waits on its sprint while it is open.
  linkItem({ kind: 'part_of', from: `issue-${sprint.number}` });
  linkItem({ kind: 'depends_on', to: `issue-${sprint.number}` });
  emit({
    outcome: foundation ? 'foundation' : 'sprint',
    number: product.number,
    sprint: sprint.number,
    start: [{ key: `issue-${sprint.number}`, number: sprint.number }],
  });
}

try {
  main();
} catch (error) {
  refuse(`bdd-split publish: ${error instanceof Error ? error.message : String(error)}`);
}
