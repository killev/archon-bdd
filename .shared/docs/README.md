# The bdd package

Archon workflows that take a product from a brief to merged, tested code, one sprint at
a time, with GitHub issues as the orchestration and `docs/` as the truth.
They are technology-neutral: nothing here names a language, framework or product.

The nineteen workflows, how each is started and what it ends with, are in
[workflows.md](workflows.md), with the round they share. In short:

- `bdd-requirements` (the label `bdd-requirements` on an issue holding the brief): once per
  product, the product split into features with the owner, published into that issue (the
  product ticket).
- `bdd-split`: files only the next sprint ticket and ends `foundation` or `sprint` with its kind,
  or `complete` when no feature is left.
- `bdd-foundation-requirements` or `bdd-sprint-requirements`, by the kind: the sprint's
  architecture with the architect, then (a feature sprint only) each feature's requirements
  with the owner; ends by writing the **sprint order** into the sprint ticket.
- `bdd-foundation-ship` or `bdd-sprint-ship`, by the kind: takes the order, builds the sprint
  (tests first in a feature sprint), has it reviewed, snapshots it and merges it.
- A merged sprint starts `bdd-split` again. The chain stops when `bdd-split` ends `complete` or a
  sprint does not merge.
- Every loop of a writer and its reviewer (the three interviews, the source loop, the tests, the
  delivery) is one shared block, `bdd-round`, with one script, `.shared/gates/round.py`
  ([workflows.md](workflows.md), "The round").

The chain closes through Archon's run-ended bindings on linked items (`.pack/pack.yaml`): a
sprint ticket's item is `part_of` the product ticket's item; `bdd-split` starts the requirements
workflow of the sprint's kind on the sprint item; that ending `ready` starts the ship of the same
kind there; a ship ending `merged` starts `bdd-split` on the product item. Sprints go one after
another: the next sprint's requirements are gathered after the previous one merged.

### Two kinds of sprint

The **foundation** is a product's first sprint and carries **no feature**: the
architecture, and the running skeleton every feature is built on (every service the
architecture names, the framework installed in an empty configuration with one placeholder
page at `/` that says "Coming soon", `tests/` set up with that page's one test, how the app
starts, stops and resets, the deploy files), deployed. Its marker is
`<!-- bdd:sprint <product> @foundation -->`; its merge writes `docs/pack/foundation.json`, and
while the default branch lacks that file `bdd-split` files the foundation. A **feature
sprint** (`coding` in the order and the marker) carries one to three features
(`<!-- bdd:sprint <product> <feature>+<feature> -->`). The first feature is the first page a
visitor sees working, the one at the home address (`/`), built on the foundation in place of
its placeholder; the first feature sprint always replaces the placeholder. One parser reads
the marker (`.bdd/tickets.ts`, `sprintMarker`). Each requirements workflow and each ship refuses a sprint of the other kind.

What each kind asks is its **task text**, given word for word to the writer and to the reviewer:
`<pack>/.shared/tasks/foundation.md` and `<pack>/.shared/tasks/coding.md`. Each kind has its own
reviewer, with its own principles: `<pack>/.shared/principles/foundation.md` and `sprint.md`.

### The sprint order

The requirements workflow ends by writing `docs/order.yaml` (`<pack>/.shared/gates/order.py`)
and publishing it into the sprint ticket with the files it names. The ship takes it, checked
whole, before anything is committed. The final publish replaces what the run saved as it went
(below) with the order and every file it names, whole.

```yaml
order: 1              # the schema's version
revision: 1           # +1 with every amendment (an answer during the ship)
sprint: 12
product: 3
kind: foundation      # foundation | coding
features: []          # none for a foundation; 1–3 ids otherwise
base: <40 hex>        # the default-branch commit the requirements were gathered against
files:                # only what this sprint adds or changes against base
  - { path: docs/architecture/app.yaml, sha256: … }
  - { path: ops/reset.sh, unseal: A12 }   # a sealed file this sprint's data needs changed
done: foundation      # the validate.sh mode that must pass at the head: foundation | all
review: [A41, counter/R3]   # ids of `files` held by review
operator: [A44]             # ids of `files` a person checks after deployment
```

- `review` and `operator` list only the ids this sprint adds or changes against the base. A
  decision or rule that was there before is the base, held by the gates and judged by no one
  again.
- `files` is the sprint's task. An `unseal` entry is a sealed file (the lifecycle scripts, the
  Compose file, the deploy files) the architecture interview named, with the decision that needs
  it changed: the ship lets that one file change and seals it again afterwards.
- The ship refuses an order that is not this sprint's own, whose files do not match their
  hashes, or whose base moved under one of its files.
- **An answer during a ship** (in `bdd-tests` or `bdd-deliver`) is a turn of its own: recorded
  word for word, applied to the order's files only, checked by script, written into the order
  again (`revision` +1), saved into the sprint ticket and committed (`<pack>/.shared/gates/amend.py`).
  The next review reopens the ids the answer changed and keeps every other verdict. In the
  delivery, the tests the answer invalidated are rewritten by a turn of their own before the next
  code.

The delivery, `bdd-deliver`, is the same for both kinds: rounds of implement → commit → (mutate, a
feature sprint only) → the validation of the order's `done` (with a deploy target, also the
rehearsal on the test environment) → the pull request → the reviewer of the order's kind →
ask, last. Each round's code is committed and pushed whatever comes after it. A red validation
ends the round with no review. Fixable findings always come before a
question; a question goes to a person only when nothing is left for the writer, and every
question of the round goes at once. Who is asked follows from the ids: a decision to the
architect, a feature's rule to the owner. At most six rounds; each answer allows one more.

### Splitting into features (bdd-requirements)

A feature is a vertical slice a user can see working on its own, never a layer. The
foundation comes before the features and is none of them. The first feature is the first
page a visitor sees working, the one at the home address (`/`), built on the foundation in
place of its placeholder: one complete page, deployed, with its edit-publish-render loop and
the frame every page shares. Then the brief's priorities,
after real dependencies only (a preferred order is no dependency). Each feature can be
shown alone: its main links lead to working pages. Every behaviour has one owning feature; qualities every page needs (speed, search
engines and AI crawlers, accessibility, screen sizes, fidelity to a source, fixing a source's
faults) are rules in `plan/rules.md` that every feature's requirements hold from the first on,
not features; only a quality with its own deliverable (a sitemap, an API or MCP endpoint) is
one. Sizes similar, within a feature's caps. No product decision is made while splitting.
(Chosen by a blind comparison of four ways to split, two runs each, on 4 Dec 2026.)

## The target repository

What these workflows read and write in the repository they run on:

```
docs/order.yaml                           the sprint order (above)
docs/requirements/product.brief.md        the product's brief, word for word
docs/requirements/product.parts.md        what was learnt of what the brief points to
docs/requirements/product.owner.md        the owner's answers on the feature list, word for word
docs/requirements/plan/features.yaml      the feature list; plan/rules.md, the rules every feature holds
docs/requirements/plan/upward.yaml        the owner's answers in a feature's interview that change the
                                          product (from <feature>.upward.json), each settled once the
                                          list took it in
docs/requirements/<feature>.yaml          behaviour: rules and examples (requirements-format.md)
docs/requirements/<feature>.brief.md      the feature's brief, word for word
docs/requirements/<feature>.owner.md      the owner's answers, word for word, written by the workflow
docs/requirements/<feature>.upward.json   an answer of the owner that changes the product, written by
                                          the workflow
docs/requirements/<feature>.questions.yaml the feature's question catalogue
docs/requirements/<feature>.parts.md      what was learnt of an existing source, if any; with a reference,
                                          its pages measured on it and the section "Examples checked
                                          on the source"
docs/requirements/<feature>.source-check.json   with a reference: the last source check of the
                                          examples marked on_reference
docs/architecture/<area>.yaml             decisions, one file per area (architecture-format.md)
                                          (the base questions and the pack's contract:
                                          architecture-standards.md)
docs/architecture/architecture.owner.md   the architect's answers, word for word
docs/architecture/interview/              the architecture's question catalogue (questions.yaml),
                                          the lens questions, no-decision.yaml, review-notes.json,
                                          unseal.yaml (the sealed files a sprint needs changed)
docs/architecture/app.yaml                how the gates start the app, and its deploy target
.alint.yml                                architecture as code: the rules decisions link to
<lint config>                             the linter's and the formatter's configuration, named in docs/architecture/code.yaml,
                                          written by the foundation's delivery, sealed with it
tests/                                    the UI tests (tests/run.sh runs them); tests/changes.md, why a test
                                          changed after the code; tests/mutations.md, the mutation step's record
docs/pack/                                the pack's own records, written only by its scripts
docs/pack/frozen.json                     hashes of the frozen set (frozen.py)
docs/pack/foundation.json                 written by the foundation's merge
docs/pack/deploy.json                     an older product's record of its test environment (rc.19 and before):
                                          frozen when there, read by nobody
```

**The quality files** (the foundation set): every `docs/architecture/*.yaml`,
`docs/architecture/app.yaml`, `.alint.yml` and `docs/requirements/<feature>.yaml` of every feature
a sprint delivers. The lint configuration named in `docs/architecture/code.yaml` joins them at
the foundation's seal, with the lifecycle and deploy scripts and the deploy files. A sprint never
reaches its tests until they are committed and recorded in `docs/pack/frozen.json`; after that
only a sprint's own requirements step, or a change the owner or the architect answered, changes
them. The UI tests are committed before the code but are not frozen: the code may correct a wrong
test, with its reason in
`tests/changes.md` (`<pack>/.shared/docs/tests-format.md`, "After the code"), which the history
gate holds it to and the review judges.

**Requirements grow by sprint.** The product ticket carries only the product's split (the
feature list, its rules, the brief and what was learnt). A sprint ticket carries what its
requirements stage settled: the order, and every file it names, whole; after it merges they are
in `docs/`. `docs/` is the truth for everything delivered; a ticket is the transport for what is
not delivered yet. The architecture's catalogue grows sprint by sprint: each sprint's questions
are numbered after the earlier ones and carry its number. A sprint ticket cannot remove a file:
a requirements run that deleted one stops at publish.

## Tickets

A ticket body or comment carries files as marked sections:

```
<!-- bdd:file docs/requirements/search.yaml part 1/1 -->
~~~~yaml
...the file as it stands...
~~~~
```

- `bdd:file <path>`: the file as it stands (`bdd:file64` for a binary one).
- `bdd:delta <path>`: only in what `bdd-split` packs into a new sprint ticket from the product
  ticket: what to add or change in a file the default branch has (a new file: its whole content).
  The requirements run applies it (`<pack>/.shared/gates/delta.py`'s rules) and publishes the
  whole file; a ship refuses a ticket that still carries a delta.
- Parts: a section longer than one comment is split into parts `i/n`, one comment each,
  marked by path and part (the comment marker). The ticket body carries a manifest: each
  path, its part count and the sha256 of the joined text.
- The fence is a run of tildes longer than any run inside the text.

### Saving as it goes

`bdd-requirements` (into the product ticket) and both sprint requirements workflows (into the
sprint ticket) save their work as soon as each piece exists, so a run stopped anywhere (cancelled or
abandoned, crashed, the server restarted, the checkout lost) is continued by the next run
instead of starting over (`<pack>/.shared/scripts/checkpoint.ts` and `restore.ts`). A run
paused at a question is stopped with `archon workflow abandon`, not `cancel`.

- **What is saved, when:** the learnt parts; each owner's answer on the feature list and the
  drafts after each review, then the approved list; the architecture's
  catalogue, each architect's answer as soon as it is recorded, the drafts after each review,
  the end of its interview; for each feature the same, then the feature as done. Each save
  publishes every file the run added or changed, `bdd:file`, cumulatively: the manifest keeps
  what it already carries, a file whose sha256 it holds is not written again, and a file the
  run deleted leaves it.
- **The manifest** says `complete: false` and lists the stages saved as done in `progress`
  (`learn`, `features`, `architecture`, `feature:<id>`) until the final publish marks it
  `complete: true` (its last write). Only a complete manifest is published requirements:
  `facts` refuses a new gathering on it, `labels` and `bdd-split` read only it. A manifest
  from before these fields is complete.
- **Atomic:** a changed file is written into the slot (`slot a|b` in its marker) the manifest
  does not name, then the manifest switches, so a save stopped half way leaves the saved
  version whole. A reader picks among duplicate comments of a marker by the manifest's sha256.
- **Continuing:** `restore` writes the saved files back and the stages saved as done are
  skipped; a feature or the architecture saved part way continues from its catalogue (the
  lenses do not run again), its owner's log (new rounds are numbered after the highest saved
  one) and its drafts, or goes straight to its check when its interview had ended. A feature
  saved as done whose files no longer pass its gates is done again.
- **The brief changed** since the work was saved: the run stops and says on the ticket how to
  go on: put the saved brief back to continue, or start over with the input `reset=true` (or
  by deleting the manifest section). Input `redo` names stages to do again although saved.
- **Not saved:** an answer in the seconds between the owner giving it and the next round
  recording it.
- **Saves without a stage never fail the run** (the next save carries the same files); a save
  that marks a stage done fails the run when it cannot be written.

## Labels

| Label | On | Means |
|---|---|---|
| `bdd-requirements` | product ticket | a person asks for requirements gathering (starts `bdd-requirements`) |
| `bdd-product` | product ticket | the ticket is a product ticket |
| `bdd-ready-for-split` | product ticket | a sprint is owed |
| `bdd-in-delivery` | product ticket | a sprint is open |
| `bdd-sprint` | sprint ticket | the ticket is a sprint ticket |
| `bdd-sprint-active` | sprint ticket | a ship is working on it |
| `bdd-sprint-blocked` | sprint ticket | the sprint stopped; its comment says why |
| `bdd-foundation` | sprint ticket | the foundation sprint (no feature; `bdd-foundation-ship` builds it) |

Labels are state for people, derived from the facts by each workflow's last node; they
start nothing except `bdd-requirements`, and that one only when a login the install lists adds it
(below).

## Gates (`<pack>/.shared/gates/`)

Run from the repository root.

| Command | Checks | Used by |
|---|---|---|
| `python3 <pack>/.shared/gates/requirements.py [files]` | the form of `docs/requirements/*.yaml` | feature interview, validation |
| `python3 <pack>/.shared/gates/architecture.py` | the form of `docs/architecture/*.yaml`; every decision has `verify`; when the catalogue holds the base questions, a `by: standard` decision only for a question the architect left to its default; every `alint:` link names a rule of `.alint.yml`; `alint validate-config`; `code.yaml` names the lint config and command; `--form-only`: the lint config not looked for; `--interview`: none of it written or changed (git) | architecture interview (`--interview`), amendment (`--form-only`), validation |
| `python3 <pack>/.shared/gates/feasibility.py` | each feature fits a sprint and its budget; every example can run in the one environment the gates start | feature interview |
| `python3 <pack>/.shared/gates/order.py ids\|unsealed\|write\|take\|unseals` | the sprint order: this sprint's ids, its `unseal` entries, written by the requirements workflow, taken by the ship | requirements, ships |
| `python3 <pack>/.shared/gates/round.py pick\|after\|gate\|commit\|decide` | the shared round's steps: which turn, its write-set, the place's gate table, its record, what comes next by the place's policy | `bdd-round` |
| `python3 <pack>/.shared/gates/amend.py check\|order` | an answer during a ship: only the order's files changed, the kind's gates pass, the order written again | `bdd-round` (the tests, the delivery) |
| `python3 <pack>/.shared/gates/frozen.py record\|check [--unsealed]\|paths\|held [--at <commit>]\|unsealed\|deploy-files\|deploy-target` | the frozen set's hashes (requirements, architecture, `.alint.yml`, the lint configuration, the files app.yaml names, its deploy scripts and files, `docs/pack/foundation.json`, an older product's `docs/pack/deploy.json`); `held`: the sealed files a record holds, kept while they are there; `--unsealed`: the files a foundation writes before its seal (the lint configuration among them) stay out until it | ships, amendment, validation |
| `bash <pack>/.shared/gates/validate.sh requirements` | requirements and architecture forms | |
| `bash <pack>/.shared/gates/validate.sh tests [--base <ref>] [--only tests/<file>...]` | the above, then the tests: static, the product's lint command, reference, red; the output ends with one line per gate (`== gates`); `--only`: the reference and red checks judge the named files' tests (the writer's narrow check; the round runs it whole) | `bdd-round` (the tests) |
| `bash <pack>/.shared/gates/validate.sh all [--base <ref>] [--allow <path>]...` | a feature sprint's full validation: architecture (`alint check`), app.yaml's form, the language linter (none with `lint: none`), every test of every active feature within budget, the standard checks on every page the tests opened (at the sizes `tests.yaml` `standard_checks` names, the pack's eight without it, none with `none`), the history, every feature the base recorded still recorded, the launch check (with `--no-placeholder`: the home page no longer the foundation's placeholder), the frozen set (the paths after `--allow`, the order's `unseal` files, may differ) | `deliver_check.py`, merge |
| `bash <pack>/.shared/gates/validate.sh foundation [--base <ref>] [--allow <path>]...` | a foundation: architecture, app.yaml version 2 complete, `alint check`, the linter (none with `lint: none`), the tests' form with at least one test (`tests.py static --foundation`: the placeholder page's), that test against the started app (`tests.py final`), the foundation's history (architecture first, no feature), the launch check, the frozen set (`--unsealed`) | `deliver_check.py`, `bdd-validate` |
| `python3 <pack>/.shared/gates/deliver_check.py` | the delivery's validation: `validate.sh` in the order's `done` mode, and with a deploy target the rehearsal: the product's own deploy scripts run on the round's files (`promote` too in a foundation, when it has one), the deployment checked; its stage, class and command in the result | `bdd-round` (the delivery) |
| `python3 <pack>/.shared/gates/plan_shape.py [--strict] .` | the feature list's shape; a delivered feature keeps its id and scope | `bdd-round` (the product interview), `bdd-interview-product`, `bdd-split` |
| `python3 <pack>/.shared/gates/skeleton.py open\|close\|--session <dir> <a\|b> <command>` | the foundation reviewer's two copies of the app at the reviewed head, under names the pack allocates, removed by their label afterwards | `bdd-review-foundation` |
| `python3 <pack>/.shared/gates/launch.py form\|local [--no-placeholder]\|remote <sha> --url <url>\|janitor` | app.yaml version 2's form; the app built, started (two copies), probed (with `--no-placeholder`, a feature sprint's: the home page does not say "Coming soon"), reset and stopped with real Docker; the deployment at an address the product declares, answering the commit; Docker projects of gone checks removed by their label | architecture interview, validation |
| `python3 <pack>/.shared/gates/launch.py base [--base <ref>] [--record <file>]` | a feature sprint's pinned base holds `docs/pack/foundation.json` and passes `launch.py local` in a checkout of that commit apart from the sprint's | `bdd-sprint-ship` (base check) |
| `python3 <pack>/.shared/gates/look.py kind\|page\|run\|record\|marked\|unmarked` | looks at the reference (`reference` of app.yaml) in the pack's own browser; records a source check into the parts | feature interview |
| `python3 <pack>/.shared/gates/upward.py hand\|open\|settle` | an answer of the owner, given in a feature's interview, that changes the product and not only the feature (the round writes it to `docs/requirements/<feature>.upward.json`): carried to the product ticket (`plan/upward.yaml`, a round of the product owner's log); bdd-split files no sprint while one is not settled; bdd-requirements with `redo=features` settles it | sprint requirements' publish, `bdd-split`, `bdd-requirements` |
| `python3 <pack>/.shared/gates/mutate.py check\|patches\|logic\|report <dir>` | the mutation step after the code (mutation.md): code patches and Stryker logic mutants run against the tests; what survived | `bdd-mutate` |
| `.shared/deploy/product.py` (a module) | the only reader of the deploy credential: runs the product's own `deploy.provision`, `deploy` and, when it has one, `promote` in a clean copy of the commit with the named variables set for that process alone; the class from the exit code and the last line; every output redacted; the pack's own revision and seed checks | rehearsal, snapshot |
| `python3 <pack>/.shared/deploy/snapshot.py <step>` | the snapshot's deterministic steps, each recorded before it answers; the product's reservation, held to the merge; the merge's recheck | snapshot, merge |

## Roles and models

Model aliases are set on the install (`config.yaml`, `aliases:`), all of them. A workflow names
each alias in a list ending in its fallback tier (`['@bdd-checker', medium]`), as an installed
pack must; an alias the install does not define falls back to that tier silently, so the rule
that every check is made by the other provider holds only when these aliases are defined.

| Alias | Model | Fallback tier | Writes or checks |
|---|---|---|---|
| `@bdd-writer` | Claude Opus | `large` | learns the source, proposes the features, writes requirements, architecture and tests, applies an answer |
| `@bdd-lens` | Claude Opus | `large` | the lens questions of the interviews |
| `@bdd-fast` | Claude Sonnet | `medium` | picking the lenses (`route`), grouping their questions (`group`) |
| `@bdd-checker` | Codex | `medium` | reviews what `@bdd-writer` wrote in the interviews; the source check |
| `@review-tests` | Codex | `medium` | reviews the UI tests in `bdd-tests` |
| `@bdd-mutator` | Claude Opus | `@bdd-writer`, then `large` | the mutation step's mistakes |
| `@implementer` | Claude Opus | `large` | writes the code (`bdd-implement`) |
| `@review-code` | Codex, effort high | `@reviewer`, then `large` | the foundation reviewer; the feature reviewer's `break` (the code) |
| `@review-ux` | Codex, effort high | `@reviewer`, then `large` | the feature reviewer's `use` (the pages, in a browser) |
| `@review-verify` | Codex, effort high | `@reviewer`, then `large` | the verify step of both reviewers |
| `@reviewer` | Codex, effort medium | `large` | any reviewer step whose own alias is missing |
| `@settle-threads` | Codex, effort medium | `medium` | judges the writer's answers to review threads |
| `@update-pr-body` | | `medium` | the pull request's description |

The product owner answers behaviour questions and the architect architecture questions;
which one is asked follows from the ids a question names. Scripts own every write to GitHub and
every gate.

## Running it (operator notes)

- **Who can start work.** Only the GitHub logins the install lists start work by adding the label
  `bdd-requirements`. The workshop's `bin/bind-repo` writes the label binding with
  `archon pack bindings --labellers <login,...>` (default: the login `gh` is signed in as). A
  label anyone else adds starts nothing and says nothing.
- **Keep the runs.** Where runs are analysed afterwards, set `retention: { days: false }` in the
  install's config; Archon 0.18 otherwise deletes a finished run's files after 14 days.
- **Never merge a sprint's pull request by hand.** The next sprint starts only when a ship ends
  `merged`; a pull request merged by hand while its ship has failed stops the chain silently.
- **A stopped run is resumed, not restarted,** when its review memory matters: the reviewer's
  last report lives in the run's artifacts, and a new run starts the review from zero. Every
  answer survives either way, in the sprint ticket.
