# Engineering conventions (bdd package)

How work is done in a bdd product. This file holds conventions only, not what a sprint asks.
What a sprint asks is its task text (`<pack>/.shared/tasks/foundation.md` or `coding.md`) and its
order (`docs/order.yaml`). Where this file and the task text differ, the task text holds.

- **What is frozen.** `docs/requirements/*.yaml` (behaviour), `docs/architecture/*.yaml`
  (decisions) and `.alint.yml` (the rules decisions link to) are committed and recorded in
  `docs/pack/frozen.json` before any code. Code never changes them. What the foundation writes
  for them (the lifecycle scripts, the deploy scripts and files, and the linter's and the
  formatter's configuration, `lint.config` of `docs/architecture/code.yaml`) joins them at its
  seal; a feature sprint may change one only when its order lists it as
  `{path, unseal: <decision>}`. When the work cannot be done without changing a frozen file, that
  is a contradiction for a person (the task text's first case); it is not worked around.
- **Which decisions and rules are asked.** Only those the task text and the order make this
  sprint's. A decision or a rule that was there before the sprint is the base: the change keeps
  it working and does not redo it. A decision about something a later sprint builds is not due.
- **How a decision or a rule is held.** A decision held by `verify.alint` is checked by
  `alint check -c .alint.yml`. A decision held by `verify.review`, and a rule held by
  `verify: review`, are judged by the sprint's reviewer as they say. A decision held by
  `verify.operator`, and a rule whose `how` begins `operator check after deployment:`, are built
  like any other; only the person's observation waits for that person after the deployment,
  listed in the pull request. It never blocks the delivery.
- **The UI tests (feature sprints).** `tests/` (`<pack>/.shared/docs/tests-format.md`) is
  committed before the code, each test failing first. The code makes them pass. A test that is
  wrong (it contradicts its example, asks for what its example does not say, or checks less than
  it says) is corrected alone, with its reason in `tests/changes.md`. Never change a test to get
  green while its example still asks for what failed: then the code is wrong. A foundation has
  one test, its placeholder page's (the tests format, "The foundation's test").
- **The linter.** `lint.command` of `docs/architecture/code.yaml` must pass, after its
  `lint.install` (no linter runs when `code.yaml` says `lint: none`).
- **How the app runs** is `docs/architecture/app.yaml`: the gates start it themselves.
- **The mutation step (feature sprints).** Once the code passes its tests, realistic mistakes
  are put into it and the tests are strengthened against those they let through
  (`<pack>/.shared/docs/mutation.md`). A test so strengthened that fails on the code shows a
  fault of the code.
- **Done** is the pack's validation in the order's `done` mode passing at the head:

  ```
  bash <pack>/.shared/gates/validate.sh foundation   # a foundation
  bash <pack>/.shared/gates/validate.sh all          # a feature sprint
  ```

  The pack commits the writer's work, runs it at that commit, and gives its output to the
  reviewer; when the architecture names a deploy target it also rehearses on the test
  environment. The
  writer runs only the focused checks on what it changed. This is the project's validation;
  there is no other CI.
