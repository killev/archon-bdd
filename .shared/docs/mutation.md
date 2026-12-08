# The mutation step

Once the code of a sprint is written and its UI tests pass, realistic mistakes are put into
that real code to find where the tests are weak. It runs once per sprint, inside the
delivery, after the implementation and before the review (`bdd-mutate`, included by
`archon-deliver` when `bdd-sprint-ship` asks for it). A mistake the tests let through (a surviving
mutant) is a finding for the test writer: it never becomes a question for the owner or the
architect, and no verdict blocks the delivery by itself. A stage of the step that cannot run
at all (the app does not start, the tests do not run on the code as it is, the instrumenter
cannot be installed), a run that judged none of the mutants written (none written is recorded: a sprint with no code a mutant may change), a test writer that fails or a record that
cannot be made is a technical failure: it stops the delivery before its pull request step,
like any failed node, with nothing committed and no record; a resumed run starts the round
again, and the step discards what its failed attempt left in `tests/` and runs again. The
step is done for a sprint once its record (its heading in `tests/mutations.md`) is committed.

Why after the code: a mutant written before the code guesses a page nobody has built; on a
real framework it raced the page's own rendering, and it found no gap in the first sprint.
The gaps were in how the real code can fail: a style at one screen size, one path of several
on the server, focus during a transition.

The limits (how many patches and logic mutants, how many lines of logic, how many minutes)
are those under `mutation` in `<pack>/.shared/gates/settings.yaml`.

## 1. The mutants (the mutation writer)

Into the folder the step names (`<dir>`), never into the checkout:

- `mutants.yaml`, the **code patches**, in any language the work is written in:

  ```yaml
  - id: C1                 # C<number>, once
    breaks: R26.a          # the example whose `then` the mistake makes false; it has a test
    sees: "on a phone the policy's lists are cut after 200px"   # what a user sees
    patch: C1.patch        # in <dir>: a unified diff from the repository root
  ```

  Each is one realistic mistake a developer of this code could make, that a user would
  clearly notice, aimed at where the tests look weak: read the tests and the code, not only
  the requirements. Styles count as much as scripts: a rule at one screen size, a colour, an
  overflow. Small (at most 30 changed lines), in the code only: never `tests/`, `docs/`, a
  manifest, a lock file or a migration (the gate refuses them, on both sides of a rename or a
  deletion), only files git tracks, by plain paths (no path git quotes, no symbolic link), and
  it applies (`git apply --check`). No two are the same mistake; spread them
  over the examples and the kinds of mistake.
- `logic.yaml`, **logic ranges** of the sprint's JavaScript or TypeScript (other languages:
  patches only):

  ```yaml
  - file: app/src/orders.ts
    lines: "40-62"          # first-last, from 1
    examples: [R35.a]       # the examples whose tests run this code
  ```

  Where a flipped condition would break an example: what is stored, changed, refused or
  redirected; how an input is validated; what a key, a click or a focus change does. The
  step puts the Stryker instrumenter's logic mutants there (a condition always true or false,
  a boolean flipped, `&&` and `||` swapped, an equality loosened or turned): one per line
  first, then the rest, up to the step's limit of logic mutants (the others are `not run`).
  They need no judgement of what the tests already cover.
- `python3 <pack>/.shared/gates/mutate.py check <dir>` passes.

## 2. The run (a script)

- `mutate.py patches <dir>` runs the tests of the patches' examples once on the code as it is,
  then starts the app from each patch and runs the tests of its example. When those first tests
  cannot run at all, or none of the examples passes, the stage cannot run.
- `mutate.py logic <dir>` instruments the ranges once and starts the app once, with a switch in
  its Node processes (`switch.cjs`, through `NODE_OPTIONS`) and a script at the top of every
  page in the browser (put in by the gates' proxy). With no mutant on, the tests of the ranges'
  examples run once, and the instrumented code tells which mutants they ran: those are then
  switched on one at a time without a restart (the data reset with none on); a mutant that runs
  only while the app is built or starts gets a start of its own with it on; a mutant the tests
  never run is `not reached`. The switch also tells whether a mutant's own tests ran its mutated
  code while it was on: one they did not run (code that runs once per process, a cached page)
  gets a start of its own, and is `not reached` when they still do not; it never survives. When
  the instrumented code does not build or start, no logic mutant is judged (`does not start`);
  the patches' verdicts stand. After the mutants, the tests run once more with none on; when
  they fail in the running app but pass in a fresh start, an earlier mutant left state behind,
  and the kills found in that app are `not judged`.
  An app whose server is not a Node process (another runtime) takes only the browser's switch:
  its server code is then `not reached`, never a survivor.
- **In Docker** (an `app.yaml` version 2 app with `services`): every start builds the images
  again from the tree as it is then (the patched code, the instrumented code), its build given
  that tree's own key as `$BDD_REVISION` (the commit when the tree is exactly a commit), and the
  running app must answer that key at its `revision` path: an image not built from this very
  tree (a build that skipped, an image of another run) is refused at the start, never judged. A
  patch's result records the key it was judged at (`built_from`). For the logic mutants, the
  gates' Compose override (`$BDD_COMPOSE_OVERRIDE`, which every `docker compose` call of the
  app's scripts passes after its own file) mounts the switch into every declared service: its
  control folder (which mutant is on, the phase, `switch.cjs` itself) read-only at
  `/bdd-gate/control`, its out folder (what the app's Node processes report: loaded, ran, hit)
  writable at `/bdd-gate/out`, and gives `BDD_MUTANT_FILE`, `BDD_MUTANT_OUT` and
  `NODE_OPTIONS=--require /bdd-gate/control/switch.cjs` by those container paths (replacing a
  `NODE_OPTIONS` of the Compose file for the step). A start whose services were not started with
  the override judges no logic mutant (`does not start`, saying why). Code that runs only while
  the image is built (inside `docker build`) is never reached: the switch is not in a build.
- `mutate.py report <dir>` writes `<dir>/survivors.md`.

The verdicts:

| Verdict | Means |
|---|---|
| killed | a test of its examples failed on a check |
| survived | every test of its examples ran and passed with the mistake in place: a finding |
| not reached | no test of its examples runs that code (listed apart; nothing to answer) |
| not judged | its examples' tests do not pass without any mutant, the run was skipped, timed out or broke on the harness, a test failed though the mutated code never ran, or an earlier mutant's state stayed in the app |
| not run | over the step's limit of mutants or of minutes |
| malformed, does not apply, does not start | the mutant itself is wrong: the build refused it (for logic: the instrumented code as a whole), or it is not what this file asks for |

A run stopped by force leaves a journal in the checkout's git folder; the next run of
`mutate.py` (any mode, and `mutate.py restore`) puts the code back from it first: the files the
mutant changed, those it created, and any other committed file that changed while the app ran
with it (a generated file its start rewrote).

## 3. The test writer's answer to each survivor

For each survivor of `survivors.md`, one of:

- **Strengthen** a test of its example so that it fails on a check with the mutant in place
  and passes on the real code. It checks what the example promises and nothing more, and it
  keeps `<pack>/.shared/docs/tests-format.md` ("Each test": what a user meets, no code run in
  the page). Prefer one general check that catches the kind of mistake (what a user sees of
  an element, not only its computed property) over one check per mutant. Confirm it:
  `mutate.py patches <dir> C3` or `mutate.py logic <dir> L12 L15` runs those survivors again
  against the strengthened tests: each is killed now.
- **Decline** it, with the reason: the example does not promise what it breaks (catching it
  would need a new or changed example: a note for a later sprint, never a question now); no
  user would notice it in normal use; it is equivalent (the page behaves the same); or no
  test can meet it as the contract allows.

A strengthened test that fails on the real code shows a defect of the code: keep it, and name
it in `code_fails`; the delivery's round then goes again and its implementer fixes the code.
Never change `docs/` or the code.

The record: `tests/mutations.md`, one section per sprint, opened by the heading the step names
(`## <sprint>`), with one line per survivor, each starting `- <id> (`:

```
- C3 (R26.a): strengthened `@R26.a the privacy policy shows …`: each list item must show its bullet
- L12 (R35.a): declined: equivalent, the row lock only matters for two changes at once
```

A survivor without its line is recorded as "not answered", and one said strengthened that the
tests still let through is recorded as such, when the step commits. Every changed test and
helper has its line in `tests/changes.md`, as tests-format.md ("After the code") says. The
review reads both, and judges a declined survivor's reason as it judges a changed test's.
