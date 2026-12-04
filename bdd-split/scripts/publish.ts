/**
 * File the next sprint, or close the product when no feature is left.
 *
 * A sprint is one issue whose body begins with its marker `<!-- bdd:sprint <product> <n> -->`,
 * so a rerun recovers it instead of filing a second one. It carries the sections
 * sprint.py packed (the features' requirements, and the quality files a foundation sprint
 * brings or a later one changes), the labels `bdd-sprint` (and `bdd-foundation`), and a
 * `part_of` link from its item to the product's, which the run-ended binding follows to
 * start bdd-sprint-requirements on it (its architecture and requirements are gathered there,
 * then bdd-ship builds it). The product ticket then reads `bdd-in-delivery`.
 */

import { readFileSync } from 'node:fs';
import { emit, input, linkItem, refuse } from 'archon:script';
import { closeIssue, createIssue } from '../../.shared/issue.ts';
import { ensureLabels, setLabels } from '../../.bdd/labels.ts';
import { upsertComment } from '../../.shared/pr.ts';
import { publish as publishSections, type Section, thisIssue } from '../../.bdd/tickets.ts';

const PLAN_MARKER = '<!-- bdd:plan -->';

interface Choice {
  readonly path: 'complete' | 'foundation' | 'slice';
  readonly features: string[];
  readonly delivered: string[];
  readonly remaining: string[];
}

function main(): void {
  const product = thisIssue();
  const choice = JSON.parse(input('choice')) as Choice;
  if (choice.path === 'complete') {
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

  const packed = JSON.parse(readFileSync(`${input('out')}/sections.json`, 'utf8')) as { path: string; kind: Section['kind']; file: string }[];
  const sections: Section[] = packed.map(s => {
    const raw = new Uint8Array(readFileSync(s.file));
    return { path: s.path, kind: s.kind, content: s.kind === 'file64' ? raw : new TextDecoder().decode(raw) };
  });
  const marker = `<!-- bdd:sprint ${product.number} ${choice.features.join('+')} -->`;
  const foundation = choice.path === 'foundation';
  const title = `${foundation ? 'Foundation and ' : ''}${choice.features.join(' and ')} (sprint of #${product.number})`;
  const body = [
    marker,
    `Part of #${product.number}. bdd-ship delivers it: requirements, then UI tests, then code.`,
    foundation
      ? 'This is the foundation sprint: it brings the architecture, the rules of `.alint.yml`, the language linter\'s configuration and how the app starts, and builds the minimal skeleton that makes them all run, together with its first feature.'
      : '',
    `Features: ${choice.features.map(f => `\`${f}\``).join(', ')}.`,
  ]
    .filter(line => line !== '')
    .join('\n\n');
  ensureLabels(product.repo);
  const sprint = createIssue(product.repo, title, body, marker).issue;
  // `filed`: its requirements are still to be gathered (bdd-sprint-requirements); bdd-ship
  // takes the sprint only once they are published (`requirements`).
  publishSections(sprint, sections, { progress: ['filed'] });
  setLabels(sprint, foundation ? ['bdd-sprint', 'bdd-foundation'] : ['bdd-sprint'], []);
  upsertComment(
    { kind: 'issue', ref: product },
    PLAN_MARKER,
    [
      PLAN_MARKER,
      '## bdd: the plan',
      `Delivered: ${choice.delivered.map(f => `\`${f}\``).join(', ') || 'nothing yet'}.`,
      `Now: #${sprint.number}, ${choice.features.map(f => `\`${f}\``).join(', ')}.`,
      `Left after it: ${choice.remaining.filter(f => !choice.features.includes(f)).map(f => `\`${f}\``).join(', ') || 'nothing'}.`,
    ].join('\n\n')
  );
  setLabels(product, ['bdd-product', 'bdd-in-delivery'], ['bdd-ready-for-split']);
  // Linked last: a run that stopped before here is rerun and recovers its sprint by marker,
  // instead of being refused for an open sprint it never finished filing. The part_of link
  // is what starts bdd-ship; the product waits on its sprint while it is open.
  linkItem({ kind: 'part_of', from: `issue-${sprint.number}` });
  linkItem({ kind: 'depends_on', to: `issue-${sprint.number}` });
  emit({
    outcome: 'filed',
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
