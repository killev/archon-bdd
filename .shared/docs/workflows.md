# The pack's workflows

Nineteen workflows. A **binding** starts a workflow on an item when another run ends (or, for
`bdd-requirements`, when a label is added); an **include** runs inside its caller's run; a
**child** is a separate run its caller starts once per feature. Each workflow is in the folder of
its name.

## The chain

```
the label bdd-requirements on an issue holding the brief
  → bdd-requirements                      ⊃ bdd-interview-product
  → bdd-split                             ends foundation | sprint | complete
     foundation → bdd-foundation-requirements ⊃ bdd-interview-architecture (subject: skeleton)
                → bdd-foundation-ship         ⊃ bdd-deliver ⊃ bdd-implement, archon-pr,
                                                              bdd-review-foundation
                                              ⊃ bdd-snapshot
     sprint     → bdd-sprint-requirements     ⊃ bdd-interview-architecture (subject: additions)
                                              + bdd-interview-feature, one child per feature
                → bdd-sprint-ship             ⊃ bdd-tests
                                              ⊃ bdd-deliver ⊃ bdd-implement, bdd-mutate,
                                                              archon-pr, bdd-review-sprint
                                              ⊃ bdd-snapshot
  → each ship ending merged starts bdd-split again, on the product
```

Every loop of a writer and its reviewer is one include of `bdd-round` (below): the three
interviews, the feature interview's source loop, `bdd-tests` and `bdd-deliver`. The chart leaves
it out.

## Each workflow

| Workflow | Started | By | Does | Ends with |
|---|---|---|---|---|
| `bdd-requirements` | binding (label) | the label `bdd-requirements` on an issue | once per product: learns what the brief points to, splits the product into features with the owner, publishes the plan into the product ticket | `ready` |
| `bdd-interview-product` | include | `bdd-requirements` | the feature list and the product's rules: write → check → review → ask the owner, until approved | (its files) |
| `bdd-split` | binding | `bdd-requirements` ending `ready`; either ship ending `merged` | files only the next sprint ticket, or closes the product | `foundation`, `sprint`, `complete` |
| `bdd-foundation-requirements` | binding | `bdd-split` ending `foundation` | the foundation's architecture with the architect; writes the sprint order (`docs/order.yaml`) into the sprint ticket | `ready` |
| `bdd-sprint-requirements` | binding | `bdd-split` ending `sprint` | the architecture this sprint adds, then each feature's requirements; writes the sprint order into the sprint ticket | `ready` |
| `bdd-interview-architecture` | include | both requirements workflows | the decisions of its subject (the skeleton, or this sprint's additions): write → check → review → ask the architect | (its files) |
| `bdd-interview-feature` | child, one per feature | both requirements workflows (a foundation has no feature, so none starts) | one feature's requirements: write → check → review → ask the owner | (its files) |
| `bdd-foundation-ship` | binding | `bdd-foundation-requirements` ending `ready` | takes the order, commits and freezes it, opens the draft pull request, delivers (each round rehearses the deploy scripts it wrote), seals the lifecycle and deploy scripts, the deploy files and the lint configuration, snapshots, merges | `merged` |
| `bdd-sprint-ship` | binding | `bdd-sprint-requirements` ending `ready` | takes the order, commits and freezes it, opens the draft pull request, checks the base, writes the tests, delivers, snapshots, merges | `merged` |
| `bdd-tests` | include | `bdd-sprint-ship` | the UI tests before the code, each failing first: write → check → review → ask | `committed` |
| `bdd-deliver` | include | both ships | rounds of implement → (mutate) → validate → pull request → review → ask, until the reviewer finds the sprint ready | `delivered` |
| `bdd-round` | include, the only node of a loop | the three interviews (the feature interview twice: its interview and its source loop), `bdd-tests`, `bdd-deliver` | one turn of a place's loop: pick → writer → write-set → gates → record → review → decide → ask (below) | (the decision) |
| `bdd-implement` | include | `bdd-round`, in the delivery | writes the code for the round, given the task text and the order (later rounds: the findings) | `green` |
| `bdd-mutate` | include, or by hand | `bdd-round`, in a feature sprint's delivery, once | puts realistic mistakes into the code and strengthens the tests against those they let through | (its report) |
| `archon-pr` | include | `bdd-round`, in the delivery | pushes the branch and updates its pull request | (the pull request) |
| `bdd-review-foundation` | include | `bdd-round`, in a foundation's delivery | the foundation reviewer: runs the skeleton, reports findings; a script computes the verdict | `correct`, `ask`, `ready` |
| `bdd-review-sprint` | include | `bdd-round`, in a feature sprint's delivery | the feature reviewer: uses the pages in a browser and reads the change; a script computes the verdict | `correct`, `ask`, `ready` |
| `bdd-snapshot` | include | both ships, before the merge | the head deployed to the test environment by the product's own deploy scripts, checked, with the evidence the merge requires | (its report) |
| `bdd-validate` | by hand | a person | runs the pack's gates on a checkout | |

Entry points (`archon-plugin.json`): the nine workflows a binding, a child start or a person
starts: `bdd-requirements`, `bdd-split`, `bdd-foundation-requirements`,
`bdd-sprint-requirements`, `bdd-interview-feature`, `bdd-foundation-ship`, `bdd-sprint-ship`,
`bdd-validate`, `bdd-mutate`. The bindings are in `.pack/pack.yaml`.

## What every sprint is given

- **The task text** of its kind, `.shared/tasks/foundation.md` or `.shared/tasks/coding.md`, word
  for word to the writer and to the reviewer.
- **The order**, `docs/order.yaml` (written by the requirements workflow, taken by the ship):
  `kind`, `features`, `base`, `files` (whole, with sha256; or `{path, unseal: <decision>}` for a
  sealed file this sprint may change), `done` (the validation mode), `review` and `operator` (only
  the ids this sprint adds or changes).
- **The reviewers' principles**, `.shared/principles/foundation.md` and `sprint.md`, with the
  report form and the verify step's instruction beside them.

A person is asked one way everywhere: the wait is the loop's last step and carries every
question at once; the next round starts by recording the answer, word for word, and saving it
into the ticket.

## The round (`bdd-round`, rc.23)

Six places loop a writer against a reviewer. Each is a `loop_group` whose only node includes
`bdd-round` with the place's parameters, and whose `until_bash` reads `$round.output.done`. One
iteration is one **turn**; every step is a command of `.shared/gates/round.py`, which keeps the
round's state in `$ARTIFACTS_DIR/round/<place>/` and reads what survives the iterations from state
(the answer logs, git, that folder), never from the iteration's number.

- **`pick`** chooses the turn: `author` (the writer's work), `amend` (an answer applied, recorded
  word for word in its log first), `tests` (in the delivery: the tests an answer invalidated,
  rewritten before the next code) or `none` (no writer: the product owner's `approve`, the source
  loop's first look). It renders the whole prompt from `bdd-round/texts/<place>.<what>.md` (the
  delivery's code writer: `first.md`, `again.md`). A turn already recorded (its marker
  `turn: <run> <place> <kind><k>` in git or in `turns.json`) is not written again after a stop (but
  a code turn whose writer reported a machine failure, which is written again).
- **One writer node** runs it: `write` (an author turn, with context7), `apply` (an answer, the
  source's correction, the delivery's tests turn; no context7), or in the delivery `code`
  (`bdd-implement`). No writer has the watching tool (`denied_tools: [Monitor]`).
- **`after`** holds the turn to its write-set: a protected input (an answer log, a catalogue) is
  put back from the run's copy; any other path outside the set stops the run with nothing of the
  turn recorded. A writer that committed by itself has its commits taken back into the checkout
  first, so a turn's only commit is the pack's. **`gate`** runs the place's gate table; **`save`**
  and **`commit`** record the turn (the ticket; in the tests and the delivery a commit, pushed).
- **The reviewer** of the place reads an author turn (the source's look, every turn); in the
  delivery, after the commit, the mutation step (a feature sprint), the validation at that head
  (`deliver_check.py`) and, when it passes, the pull request, the reviewer of the order's kind, the review threads and `ready`.
- **`decide`** applies the place's policy: fixable findings before a question, every question
  of the turn at once, a bound on author turns where the place has one; **`ask`**, the wait, is
  last and runs only when there is a question.

| Place | Includes it | Writes (author turn) | Gates | Reviewer | Who is asked | Bound |
|---|---|---|---|---|---|---|
| `architecture` | `bdd-interview-architecture` → `interview` | `docs/architecture/`, `.alint.yml` | `architecture.py --interview`, `launch.py form`, `order.py unsealed` (a feature sprint) | `@bdd-checker` | the architect | none: the quiet rounds |
| `feature` | `bdd-interview-feature` → `interview` | the feature's requirements and design | `requirements.py`, `feasibility.py`, the `upward` quotes | `@bdd-checker` | the owner | none: the quiet rounds |
| `source` | `bdd-interview-feature` → `source` | the feature's requirements | `requirements.py`, `feasibility.py`, `look.py unmarked` | `@bdd-checker`, the source check | nobody | 2 corrections |
| `product` | `bdd-interview-product` → `interview` | `docs/requirements/plan/` | `plan_shape.py` | `@bdd-checker` | the owner (`approve`) | none |
| `tests` | `bdd-tests` → `rounds` | `tests/` | `validate.sh tests --base <base>` | `@review-tests` | the owner | 3, one more per answer |
| `deliver` | `bdd-deliver` → `rounds` | all but `docs/` and the sealed files the order does not unseal | none before the commit; the validation after it | the foundation's or the sprint's reviewer | by the ids | 6, one more per answer |

An answer in the tests or the delivery (an `amend` turn) is applied to the order's files only,
checked (`amend.py`), written into the order again, saved into the sprint ticket and committed
with its key (`bdd-round-amendment: <key>`). In the delivery a conflict that names only the task
text or the format stops; any other goes to the owner of its other ids; a conflict asked and
answered is asked once more only when the answer changed its text; the same rehearsal command
failing for the script's reason in two author turns running is one technical stop.
