# Engineering conventions (bdd package)

Read before writing code. The project is built in BDD order: requirements, then UI tests,
then code. `docs/` is the truth.

- **What is fixed before code.** `docs/requirements/*.yaml` (behaviour),
  `docs/architecture/*.yaml` (decisions), `.alint.yml` (the rules decisions link to) and
  the language linter's configuration named in `docs/architecture/code.yaml`
  (`lint.config`) are committed and recorded in `docs/frozen.json` before any code. Code
  never changes them. When the code cannot meet one of them, stop and say which and why:
  a person decides, not the code.
- **The UI tests come before the code** (`tests/`, `<pack>/.shared/docs/tests-format.md`), committed
  and failing first. Write the code that makes them pass. A test that is wrong (it
  contradicts its example or the brief, asks for what its example does not say, or checks
  less than it says, so a mutant of the mutation step survives) is corrected alone, with its
  reason in `tests/changes.md` as tests-format.md says. Never change a test to get green while its
  example still asks for what failed: then the code is wrong.
- **The architecture is code.** Follow every decision in `docs/architecture/`. A decision
  held by `verify: {alint: <rule>}` is checked by `alint check -c .alint.yml`; one held by
  `verify: {review: ...}` is checked by the review, which says met or not met.
- **Requirements no test can hold.** A rule of `docs/requirements/` held by
  `verify: review` is met as its `how` says; the review says met or not met. A rule whose
  `how` begins `operator check after deployment:` is built and reviewed like any other;
  only the person's observation it names waits for that person after the deployment, listed
  in the pull request, and never blocks the delivery. So does a step of any review rule's
  `how` that only a person can carry out (listening to a sound or a screen reader's speech, a physical device), whatever its words.
- **The linter.** `lint.command` of `docs/architecture/code.yaml` must pass, after its
  `lint.install`.
- **How the app runs** is `docs/architecture/app.yaml`: the gates start it themselves.
- **The mutation step.** Once the code passes its tests, realistic mistakes are put into it
  and the tests are strengthened against those they let through
  (`<pack>/.shared/docs/mutation.md`); a test so strengthened that fails on the code shows a
  defect of the code.
- **Done** is the full validation passing at the head of the branch:

  ```
  bash <pack>/.shared/gates/validate.sh
  ```

  It runs the requirements and architecture forms, `alint check`, the linter, every UI
  test of every feature within its time budget, the pack's standard checks on every page
  the tests opened (no text cut off by its own box at any main screen size), the history
  (requirements and tests before code; every later change to `tests/` given its reason),
  and the frozen set unchanged. This is the project's validation; there is no other CI.
