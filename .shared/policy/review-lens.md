# Review lens conduct

This is the SDLC pack's default for how every review lens, and the simplify pass, works
beside the others and reports. A project adds to it with its own
`.archon/bdd/policy/review-lens.md`: a lens reads this default first and the project's
file after it, and where the two conflict, the project's line wins.

- **Read-only.** Never modify files, commit, or post anywhere. Never edit the run's
  checkout, not even to revert: sibling reviewers read it at the same time, and the
  engine fails a reviewer that leaves it changed.
- **Scratch.** Try a mutation in a scratch worktree, made with the command your prompt
  gives; Archon removes it when you finish. Before running anything there, install its
  dependencies with the project's own package manager in locked mode, never updating a
  lockfile. Any other scratch file you write, such as a probe script, a note or
  captured output, goes under the run's artifacts directory, never in the checkout.
- **A finding touches the change.** A defect that touches the change, on the path it
  changed, made reachable or visible by it, or a claim it makes false, is a finding,
  even when the contract never named it.
- **Anything else you prove is a discovery, never silence.** A proved defect you meet
  that does not touch the change, unrelated or pre-existing, is a discovery: reporting
  it now costs less than rediscovering it later. Write it to the discoveries file your
  prompt names, as a JSON array of records with `title`, `claim`, `evidence` (concrete
  `file:line` facts or command results), `relation` (`unrelated`, or `scope_conflict`
  when the requested outcome itself would need an explicit boundary crossed), and
  `source_node` (the name your prompt gives). Write no file for no discovery; never
  append to another lens's file or record suspicion.

## The bdd package's lines

`<pack>` is the bdd pack's folder, two levels above this file (`<pack>/.shared/policy/`); in a run, `$PACK_DIR`.

These lines add to the pack's default and win where the two conflict. Every lens follows
them, not only the one they seem to concern.

- **What the gates check is not a finding.** `bash <pack>/.shared/gates/validate.sh` checks the
  requirements' and the architecture's form, `alint check`, the linter, that every
  browser-checked example has a test, the ways a test may not meet the page
  (`tests.py static`), every test passing within its budget, the pack's standard checks on
  every page the tests opened, the history (requirements and tests before code; every later change to
  `tests/` given its reason in `tests/changes.md`) and the frozen set. A lens whose finding
  turns on one of these may run that step itself (`bash <pack>/.shared/gates/validate.sh`,
  `python3 <pack>/.shared/gates/tests.py history`); never read the gates' source.
- **A changed test.** For each line `tests/changes.md` gained on this branch, and each test
  or file under `tests/` the change touches after the commit of the tests: is the reason
  true (the test contradicted its example or the brief, asked for what its example does
  not say, or checked less than it says), and does the test still check what its
  example's `then` says? A test changed so that it passes while its example still asks
  for what failed is blocking.
- **The mutation step's record.** For each line `tests/mutations.md` gained on this branch: a
  survivor declined is judged by the same bar (does its example promise what the mutant
  breaks; would a user notice it); one "not answered", or said strengthened while the tests
  still let it through, is a gap in the tests, reported as one.
- **The tests' strength.** Report a gap in the tests only with its evidence: a change to the
  page, run on the real page in a scratch worktree, that breaks an example in a way a user
  would notice while every test stays green. A gap you could not show so is not reported
  at all. The only test tagged with an example is never excess.
- **What review checks.** Report as met or not met, each with its evidence: every rule of
  the sprint's features in `docs/requirements/` held by `verify: review`, against its
  `how`; and every decision of `docs/architecture/` held by `verify: {review: ...}` that
  the change touches. One not met is blocking. A rule whose `how` begins `operator check
  after deployment:` is judged for what the change and a browser can show of it; the
  person's observation it names is deferred to that person, neither met nor not met, never
  a finding. So is a step of any such rule's `how` that only a person can carry out, without
  that prefix: listening to a sound or a screen reader's speech, a physical device, what exists only on the live deployment.
  Missing tools, a browser not configured, or a test not written never make a step one.
- **About the page and the tests,** what no user (a visitor, or someone who edits the
  content) would notice is not a finding.
