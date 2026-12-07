// Preloaded into the app's Node processes by <pack>/.shared/gates/mutate.py (NODE_OPTIONS=--require).
// Code the Stryker instrumenter wrote reads globalThis.__stryker__:
// - which logic mutant is on: read from the file BDD_MUTANT_FILE names whenever an instrumented
//   line asks (at most every 50 ms), so one running app serves one mutant after another without
//   a restart; each new mutant may run its mutated code at most HIT_LIMIT times (the
//   instrumenter then throws), so a mutant that loops forever ends instead of hanging the app;
// - which mutants this process ran: <file>.cov-<pid> (a JSON list, kept up to date). When the
//   gate writes `tests` into <file>.phase, the process first saves what it ran so far (while it
//   was built or started) into <file>.static-<pid> and counts afresh, so the gate can tell code
//   the tests run from code that runs only at the start;
// - <file>.loaded-<pid> when it loads, so the gate knows the app's server took it at all (an app
//   started in a container or served by another runtime does not);
// - <file>.hit-<pid>, a line with the mutant's id, the moment the mutant on first runs its mutated
//   code in this process, so the gate knows its tests ran it (a mutant they never ran did not
//   survive them).
const fs = require('node:fs');
const path = require('node:path');

const HIT_LIMIT = 1000000;
const file = process.env.BDD_MUTANT_FILE;
// What this process reports goes to BDD_MUTANT_OUT (a folder the app may write), apart from the
// control files (BDD_MUTANT_FILE, its .phase), which the gate keeps where the app cannot write.
const out = file && process.env.BDD_MUTANT_OUT ? path.join(process.env.BDD_MUTANT_OUT, path.basename(file)) : file;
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
        fs.appendFileSync(`${out}.hit-${process.pid}`, `${active}\n`);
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
  write(`${out}.loaded-${process.pid}`, '');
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
      write(`${out}.static-${process.pid}`, JSON.stringify(ran()));
      const seen = ns.mutantCoverage && ns.mutantCoverage.static;
      if (seen) for (const id of Object.keys(seen)) delete seen[id];
      written = -1;
    }
    const ids = ran();
    if (ids.length === written) return;
    written = ids.length;
    write(`${out}.cov-${process.pid}`, JSON.stringify(ids));
  };
  setInterval(save, 200).unref();
  process.on('exit', save);
}
