import { mkdirSync, symlinkSync, writeFileSync } from 'node:fs';
import { checkoutPath, safePath, sprintMarker, sprintMarkerText } from '../../.bdd/tickets.ts';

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
// The sprint marker: one parser, one writer (.bdd/tickets.ts).
const same = (a: unknown, b: unknown) => JSON.stringify(a) === JSON.stringify(b);
const reads = (body: string, want: unknown, why: string) => {
  try {
    const got = sprintMarker(body);
    if (same(got, want)) ok(`${why}: ${JSON.stringify(got)}`); else bad(`${why}: ${JSON.stringify(got)}`);
  } catch (e) { bad(`${why}: ${e}`); }
};
reads('<!-- bdd:sprint 3 @foundation -->\nPart of #3.', { product: 3, kind: 'foundation', features: [] }, 'the foundation marker');
reads('<!-- bdd:sprint 3 cart+checkout -->\r\nPart of #3.', { product: 3, kind: 'coding', features: ['cart', 'checkout'] }, 'a coding marker (CRLF body)');
reads('<!-- bdd:sprint 12 home -->', { product: 12, kind: 'coding', features: ['home'] }, 'a legacy first-sprint marker with a feature reads as coding');
reads('A brief, no marker\n<!-- bdd:sprint 3 @foundation -->', null, 'a body not beginning with a marker is no sprint');
for (const body of ['<!-- bdd:sprint 3 @foundation+cart -->', '<!-- bdd:sprint 3 @coding -->', '<!-- bdd:sprint 0 cart -->',
  '<!-- bdd:sprint x cart -->', '<!-- bdd:sprint 3 Cart -->', '<!-- bdd:sprint 3 cart+cart -->', '<!-- bdd:sprint 3 cart+ -->',
  '<!-- bdd:sprint 3 -->', '<!-- bdd:sprint 3 cart --> trailing', '<!-- bdd:sprint 3 cart --> ', '<!-- bdd:sprint 3 a+b+c+d -->']) {
  try { sprintMarker(body); bad(`malformed marker accepted: ${body}`); } catch { ok(`malformed marker refused: ${body}`); }
}
const round = (m: Parameters<typeof sprintMarkerText>[0]) => {
  try {
    const text = sprintMarkerText(m);
    if (same(sprintMarker(`${text}\nbody`), m)) ok(`written and read back: ${text}`); else bad(`round trip of ${text}`);
  } catch (e) { bad(`round trip ${JSON.stringify(m)}: ${e}`); }
};
round({ product: 3, kind: 'foundation', features: [] });
round({ product: 3, kind: 'coding', features: ['a', 'b-c', 'd9'] });
for (const m of [{ product: 3, kind: 'foundation', features: ['a'] }, { product: 3, kind: 'coding', features: [] },
  { product: 3, kind: 'coding', features: ['a', 'b', 'c', 'd'] },
  { product: -1, kind: 'coding', features: ['a'] }, { product: 3, kind: 'other', features: ['a'] }] as const) {
  try { sprintMarkerText(m as never); bad(`marker written for ${JSON.stringify(m)}`); } catch { ok(`no marker for ${JSON.stringify(m)}`); }
}
console.log(`== ${fails} failed`);
process.exit(fails ? 1 : 0);
