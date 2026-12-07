/**
 * The one deleter, for the pack's TypeScript scripts: a folder tree is deleted only through
 * .shared/gates/safe.py, inside a root it recorded, never by a recursive rmSync.
 */

import { execFileSync } from 'node:child_process';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const SAFE = join(dirname(fileURLToPath(import.meta.url)), 'gates', 'safe.py');

/** Delete `target` (a file or a tree) strictly below `root`, which must be this run's
 * $ARTIFACTS_DIR (adopted as a recorded root first). Throws when refused. */
export function removeUnder(root: string, target: string): void {
  execFileSync('python3', [SAFE, 'adopt', root, 'artifacts'], { stdio: ['ignore', 'ignore', 'inherit'] });
  execFileSync('python3', [SAFE, 'remove', target, '--root', root], { stdio: ['ignore', 'inherit', 'inherit'] });
}
