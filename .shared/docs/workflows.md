# The pack's workflows

Eighteen workflows. A **binding** starts a workflow on an item when another run ends (or, for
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
| `bdd-implement` | include | `bdd-deliver` | writes the code for the round, given the task text and the order (later rounds: the findings) | `green` |
| `bdd-mutate` | include, or by hand | `bdd-deliver`, feature sprints only, once | puts realistic mistakes into the code and strengthens the tests against those they let through | (its report) |
| `archon-pr` | include | `bdd-deliver` | pushes the branch and updates its pull request | (the pull request) |
| `bdd-review-foundation` | include | `bdd-deliver`, a foundation | the foundation reviewer: runs the skeleton, reports findings; a script computes the verdict | `correct`, `ask`, `ready` |
| `bdd-review-sprint` | include | `bdd-deliver`, a feature sprint | the feature reviewer: uses the pages in a browser and reads the change; a script computes the verdict | `correct`, `ask`, `ready` |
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
