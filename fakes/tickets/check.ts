import { mkdirSync, symlinkSync, writeFileSync } from 'node:fs';
import { checkoutPath, safePath } from '../../.bdd/tickets.ts';

let fails = 0;
const ok = (m: string) => console.log(`ok   ${m}`);
const bad = (m: string) => { console.log(`FAIL ${m}`); fails += 1; };
const refuses = (f: (p: string) => string, p: string, why: string) => {
  try { f(p); bad(`${why}: ${p} accepted`); } catch { ok(`${why}: ${p} refused`); }
};
for (const p of ['/etc/passwd', '../x', 'a/../../x', 'a/../x', '.git/config', '.GIT/config', '.Archon/x.yaml', '.archon/workflows/x.yaml', '', '.', 'a/./b', 'a//b', 'a/\0b', 'a\\b']) refuses(safePath, p, 'unsafe path');
for (const p of ['docs/requirements/home.yaml', 'tests/a.spec.ts', '.github/workflows/ci.yml']) {
  try { safePath(p); ok(`safe path ${p}`); } catch (e) { bad(`safe path ${p}: ${e}`); }
}
mkdirSync('real', { recursive: true });
symlinkSync(process.env.FAKE_OUTSIDE ?? '/nonexistent', 'linked');
refuses(checkoutPath, 'linked/x.txt', 'a path through a link in the checkout');
try { checkoutPath('real/new/x.txt'); ok('a path through real folders and not yet there'); } catch (e) { bad(`real path: ${e}`); }
writeFileSync('real/file', 'x');
refuses(checkoutPath, 'real/file/x.txt', 'a path through a file as if it were a folder');
console.log(`== ${fails} failed`);
process.exit(fails ? 1 : 0);
