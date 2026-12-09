/**
 * Start one round of bdd-deliver: its number, its folder, the sprint's kind (from the order, the
 * only place a delivery learns it, C4), and whether the round begins with an amendment (the last
 * round ended asking a person; the answer is applied before the writer runs).
 *
 * Run again on a resumed round (Archon 0.18 re-runs a round in full), it gives the same answers:
 * the number comes from the last completed round, not from a counter of its own.
 *
 * Bound inputs: order (path), previous (the last round's number, empty on the first), asked
 * ("true" when the last round ended with a question).
 */

import { mkdirSync, readFileSync, existsSync } from 'node:fs';
import { join } from 'node:path';
import { artifactsDir, emit, input, refuse } from 'archon:script';

try {
  const orderPath = input('order').trim() || 'docs/order.yaml';
  if (!existsSync(orderPath)) throw new Error(`there is no sprint order at ${orderPath}; the ship commits it before the delivery`);
  const order = Bun.YAML.parse(readFileSync(orderPath, 'utf8')) as { kind?: unknown; features?: unknown; done?: unknown };
  if (order.kind !== 'foundation' && order.kind !== 'coding') throw new Error(`${orderPath} names no kind (foundation or coding)`);
  if ((order.kind === 'foundation') !== (order.done === 'foundation')) {
    throw new Error(`${orderPath}: a ${String(order.kind)} sprint whose done is ${String(order.done)}`);
  }
  const previous = input('previous').trim();
  const round = previous === '' ? 1 : Number(previous) + 1;
  if (!Number.isInteger(round) || round < 1) throw new Error(`the last round's number is ${JSON.stringify(previous)}`);
  const dir = join(artifactsDir(), 'bdd-deliver', `round-${String(round)}`);
  mkdirSync(dir, { recursive: true });
  const features = Array.isArray(order.features) ? order.features.map(String) : [];
  emit({
    round,
    kind: order.kind,
    dir,
    order: orderPath,
    features: features.join(','),
    amend: round > 1 && input('asked').trim() === 'true',
    task: join(import.meta.dir, '..', '..', '.shared', 'tasks', `${order.kind}.md`),
  });
} catch (error) {
  refuse(`bdd-deliver start: ${error instanceof Error ? error.message : String(error)}`);
}
