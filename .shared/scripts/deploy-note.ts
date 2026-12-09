/**
 * What the provision operation found and created, on the product ticket (one comment, replaced in
 * place, so every run reads back the same list): the project, its permanent address, every
 * resource and the secret names whose values the provider generated (names only, never a value).
 * `provision` (input) is vercel.py provision's JSON; `product` the product issue's number.
 */

import { emit, input, refuse } from 'archon:script';
import { upsertComment } from '../pr.ts';
import { thisIssue } from '../../.bdd/tickets.ts';

const MARKER = '<!-- bdd:deploy-resources -->';

interface Provision {
  readonly ok: boolean;
  readonly project: { id: string; name: string };
  readonly url: string;
  readonly created: string[];
  readonly generated: string[];
  readonly resources: { id: string; integration: string; store: string }[];
}

function main(): void {
  const p = JSON.parse(input('provision')) as Provision;
  if (!p.ok || !p.project?.id) throw new Error('provision gave no project');
  const sprint = thisIssue();
  const product = { repo: sprint.repo, number: Number(input('product')) };
  if (!Number.isInteger(product.number) || product.number <= 0) throw new Error('product must be the product issue number');
  const body = [
    MARKER,
    '',
    `**The test environment** (Vercel, created by the pack; nothing here is ever deleted by it):`,
    '',
    `- project \`${p.project.name}\` (\`${p.project.id}\`), no Git repository linked: it deploys only what the pack sends`,
    `- permanent address: ${p.url}`,
    ...p.resources.map(r => `- resource \`${r.id}\`: ${r.integration} store \`${r.store}\``),
    ...(p.created.length ? ['', `Created by the latest provision: ${p.created.join('; ')}.`] : []),
    ...(p.generated.length ? [`Secret values generated and kept by the provider: ${p.generated.join(', ')}.`] : []),
  ].join('\n');
  const c = upsertComment({ kind: 'issue', ref: product }, MARKER, body);
  emit({ comment: c.url, created: p.created.length });
}

try {
  main();
} catch (error) {
  refuse(`deploy-note: ${error instanceof Error ? error.message : String(error)}`);
}
