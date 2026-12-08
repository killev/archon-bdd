// Preloaded into the app's Node processes by <pack>/.shared/gates/mutate.py (NODE_OPTIONS=--require).
// Code the Stryker instrumenter wrote reads globalThis.__stryker__:
// - which logic mutant is on: read from the file BDD_MUTANT_FILE names whenever an instrumented
//   line asks (at most every 50 ms), so one running app serves one mutant after another without
//   a restart; each new mutant may run its mutated code at most HIT_LIMIT times (the
//   instrumenter then throws), so a mutant that loops forever ends instead of hanging the app;
// - which mutants this process ran: <file>.cov-<key> (a JSON list, kept up to date). When the
//   gate writes `tests` into <file>.phase, the process first saves what it ran so far (while it
//   was built or started) into <file>.static-<key> and counts afresh, so the gate can tell code
//   the tests run from code that runs only at the start;
// - <file>.loaded-<key> when it loads, so the gate knows the app's server took it at all (an app
//   served by another runtime, or started in a container without the gates' override, does not);
// - <file>.hit-<key>, a line with the mutant's id, the moment the mutant on first runs its mutated
//   code in this process, so the gate knows its tests ran it (a mutant they never ran did not
//   survive them).
// <key> is the process's number and a random part: processes of several containers share one out
// folder and often one number (1), so the number alone would mix their reports.
// In Docker (an app.yaml version 2 app with services) the gates mount the control folder read-only
// and the out folder writable into every service, and give BDD_MUTANT_FILE, BDD_MUTANT_OUT and this
// file's path (NODE_OPTIONS=--require) as container paths (projects.mutation_override).
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');

const HIT_LIMIT = 1000000;
const file = process.env.BDD_MUTANT_FILE;
// What this process reports goes to BDD_MUTANT_OUT (a folder the app may write), apart from the
// control files (BDD_MUTANT_FILE, its .phase), which the gate keeps where the app cannot write.
const out = file && process.env.BDD_MUTANT_OUT ? path.join(process.env.BDD_MUTANT_OUT, path.basename(file)) : file;
const key = `${process.pid}x${crypto.randomBytes(4).toString('hex')}`;
let readAt = 0;
let active;
let hits = 0;
let told = false;
const ns = {};
Object.defineProperty(ns, 'hitCount', {
  enumerable: true,
  get() {
    return active === undefined ? undefined : hits;
  },
  set(v) {
    hits = v;
    if (v > 0 && !told && active !== undefined && file) {
      told = true;
      try {
        fs.appendFileSync(`${out}.hit-${key}`, `${active}\n`);
      } catch {}
    }
  },
});
Object.defineProperty(ns, 'activeMutant', {
  enumerable: true,
  get() {
    const now = Date.now();
    if (file && now - readAt > 50) {
      readAt = now;
      let next;
      try {
        next = fs.readFileSync(file, 'utf8').trim() || undefined;
      } catch {
        next = undefined;
      }
      if (next !== active) {
        active = next;
        hits = 0;
        told = false;
        ns.hitLimit = HIT_LIMIT;
      }
    }
    return active;
  },
  set() {}, // the instrumented header sets it only from its own environment variable, never set here
});
globalThis.__stryker__ = ns;

if (file) {
  const write = (name, data) => {
    try {
      fs.writeFileSync(name, data);
    } catch {}
  };
  write(`${out}.loaded-${key}`, '');
  const ran = () => Object.keys((ns.mutantCoverage && ns.mutantCoverage.static) || {});
  let phase = '';
  let written = -1;
  const save = () => {
    let now = '';
    try {
      now = fs.readFileSync(`${file}.phase`, 'utf8').trim();
    } catch {}
    if (now === 'tests' && phase !== 'tests') {
      phase = 'tests';
      write(`${out}.static-${key}`, JSON.stringify(ran()));
      const seen = ns.mutantCoverage && ns.mutantCoverage.static;
      if (seen) for (const id of Object.keys(seen)) delete seen[id];
      written = -1;
    }
    const ids = ran();
    if (ids.length === written) return;
    written = ids.length;
    write(`${out}.cov-${key}`, JSON.stringify(ids));
  };
  setInterval(save, 200).unref();
  process.on('exit', save);
}
