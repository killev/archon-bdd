# The bdd package

Archon workflows that take a product from a brief to merged, tested code, one sprint at
a time, with GitHub issues as the orchestration and `docs/` as the truth.
They are technology-neutral: nothing here names a language, framework or product.

| Workflow | Started by | Does | Ends with (outcome) |
|---|---|---|---|
| `bdd-requirements` | the label `bdd-requirements` on an issue holding the brief | level 1, once per product and short: learns what the brief points to (product.parts.md) and splits the product into features by the split principles below, with the rules every feature holds (plan/rules.md), the product owner approving the list; writes them into that issue (the product ticket). No architecture, no feature's requirements | `ready` |
| `bdd-split` | `bdd-requirements` ending `ready`, or a `bdd-sprint-ship` or `bdd-foundation-ship` it filed ending `merged` | the router: files **only the next** sprint ticket: the foundation, a sprint with no feature, while the default branch lacks `docs/foundation.json`; then coding sprints of up to three features in the list's order whose dependencies are delivered or earlier in the sprint; fails, saying why on the product ticket, when a sprint is already open (one it filed only in part is finished instead) | `filed`, `complete` |
| `bdd-sprint-requirements` | the `bdd-split` run that filed its ticket | level 2, just before the sprint is built: the architecture the sprint needs with the architect (for the foundation the whole architecture, the architect seeing every feature's scope; later only what `docs/architecture/` on the default branch does not decide, no interview when nothing is open), then each feature's requirements with the product owner (none for the foundation); publishes what it changed against the default branch into the sprint ticket | `ready` (a coding sprint), `foundation` |
| `bdd-sprint-ship` | the `bdd-sprint-requirements` run of a coding sprint ending `ready` | triage, apply the ticket's deltas to `docs/`, tests, code, simplify, review, merge; its claim refuses the foundation | `merged`, `blocked` |
| `bdd-foundation-ship` | the `bdd-sprint-requirements` run of the foundation ending `foundation` | the foundation's build: the architecture applied and committed first (`docs/foundation.json`, frozen but for what the foundation writes before its seal), the draft pull request, the test environment provisioned, an author loop (at most three rounds: an agent writes the running skeleton, a script runs the launch check and every gate, then rehearses on the test environment through the pack's provider operations), the delivery's review and validation, the seal (`freeze_deploy`), the snapshot, merge | `merged` |
| `bdd-snapshot` | included by `bdd-sprint-ship` and `bdd-foundation-ship` before their merge (a building block) | the sprint's head kept running on this machine and deployed to the test environment, both serving exactly it with the content loaded, before the merge: at most three attempts (the deploy and two reviewed repairs of the deploy files); a failure classified (build, revision, seed, probe: repaired; auth, quota, outage, token: the run stops); the reason on the issue; the previous copy keeps serving until the cutover; the evidence the merge requires | (its `report`) |

Internal blocks, never started by hand: `bdd-interview-architecture` (included by
`bdd-sprint-requirements`) and `bdd-interview-feature` (one child run per feature).

The chain closes through Archon's run-ended bindings on linked items: a sprint ticket's
item is `part_of` the product ticket's item; `bdd-split` ending `filed` starts
`bdd-sprint-requirements` on the sprint item; that ending `ready` starts `bdd-sprint-ship` on the
same item, and ending `foundation` starts `bdd-foundation-ship` there instead (an outcome starts
exactly one build); `bdd-sprint-ship` or `bdd-foundation-ship` ending `merged` starts `bdd-split` on the
product item. Sprints go one after another: the next sprint's requirements are gathered
after the previous one merged. The chain stops when `bdd-split` ends `complete` (no feature
left) or a sprint does not merge.

### Two kinds of sprint

The **foundation** is a product's first sprint and carries **no feature**: the
architecture, and the running skeleton every feature is built on (every service the
architecture names, the framework installed in an empty configuration, how the app starts,
stops and resets, the deploy scripts), deployed. Its marker is
`<!-- bdd:sprint <product> @foundation -->`; its merge writes `docs/foundation.json`, and
while the default branch lacks that file `bdd-split` files the foundation. A **coding**
sprint carries one to three features (`<!-- bdd:sprint <product> <feature>+<feature> -->`;
a marker filed before the two kinds existed reads as coding). The first feature is the
first page a visitor sees working, built on the foundation. One parser reads the marker
(`.bdd/tickets.ts`, `sprintMarker`); `bdd-sprint-ship`'s claim refuses the foundation, and
`bdd-foundation-ship`'s claim refuses a coding sprint (one shared claim, `.shared/scripts/sprint-claim.ts`, with the kind each build takes).

### Splitting into features (bdd-requirements)

A feature is a vertical slice a user can see working on its own, never a layer. The
foundation comes before the features and is none of them. The first feature is the first
page a visitor sees working, built on the foundation: one complete page, deployed, with its
edit-publish-render loop and the frame every page shares. Then the brief's priorities,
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
docs/requirements/<feature>.yaml          behaviour: rules and examples (requirements-format.md)
docs/requirements/<feature>.brief.md      the feature's brief, word for word
docs/requirements/<feature>.owner.md      the owner's answers, word for word, written by the workflow
docs/requirements/<feature>.questions.yaml the feature's question catalogue
docs/requirements/<feature>.parts.md      what was learnt of an existing source, if any; with a reference,
                                          its pages measured on it and the section "Examples checked
                                          on the source"
docs/requirements/<feature>.source-check.json   with a reference: the last source check of the
                                          examples marked on_reference (a run continued after it does
                                          not look again)
docs/architecture/<area>.yaml             decisions, one file per area (architecture-format.md)
                                          (the pack's own answers: architecture-standards.md)
docs/architecture/architecture.owner.md   the architect's answers, word for word
docs/architecture/interview/              the architecture's question catalogue (questions.yaml),
                                          the lens questions, no-decision.yaml, review-notes.json
docs/architecture/app.yaml                how the gates start the app and the reference
.alint.yml                                architecture as code: the rules decisions link to
<lint config>                             the language linter's configuration, named in docs/architecture/code.yaml
tests/                                    the UI tests (tests/run.sh runs them); tests/changes.md, why a test
                                          changed after the code; tests/mutations.md, the mutation step's record
docs/frozen.json                          hashes of the frozen set (frozen.py)
```

**The quality files** (the foundation set): every `docs/architecture/*.yaml`,
`docs/architecture/app.yaml`, `.alint.yml`, the lint configuration named in
`docs/architecture/code.yaml`, and `docs/requirements/<feature>.yaml` of every feature a
sprint delivers. A sprint never reaches its tests until they are committed and recorded
in `docs/frozen.json`; after that only a sprint's own requirements step, or a change the
owner or the architect answered, changes them. The UI tests are committed before the code
but are not frozen: the code may correct a wrong test, with its reason in
`tests/changes.md` (`<pack>/.shared/docs/tests-format.md`, "After the code"), which the history
gate holds it to and the review judges.

**Requirements grow by sprint.** The product ticket carries only the product's split (the
feature list, its rules, the brief and what was learnt). A sprint ticket carries what its
requirements stage settled: its features' requirements and the architecture it added or
changed (all of it for the foundation), with the product's files the default branch lacks;
after it merges they are in `docs/`. `docs/` is the truth for everything delivered; a ticket
is the transport for what is not delivered yet. The architecture's catalogue grows sprint by
sprint: each sprint's questions are numbered after the earlier ones and carry its number. A
sprint ticket cannot remove a file: a requirements run that deleted one stops at publish.

## Tickets

A ticket body or comment carries files as marked sections:

```
<!-- bdd:delta docs/requirements/search.yaml part 1/1 -->
~~~~yaml
...only the entries to add or change, by id; `remove: [ids]` removes...
~~~~
```

- `bdd:delta <path>`: what to add or change in the file (a new file: its whole content).
- `bdd:file <path>`: the file as it stands (the product ticket's transport copy).
- Parts: a section longer than one comment is split into parts `i/n`, one comment each,
  marked by path and part (the comment marker). The ticket body carries a manifest: each
  path, its part count and the sha256 of the joined text.
- The fence is a run of tildes longer than any run inside the text.

A delta is merged into its file by an agent; `delta.py` then checks the merge: every
entry of the delta is in the result exactly, every removed id is gone, and nothing else
changed (`<pack>/.shared/gates/delta.py <base> <delta> <result>`).

### Saving as it goes

`bdd-requirements` (into the product ticket) and `bdd-sprint-requirements` (into the sprint
ticket) save their work as soon as each piece exists, so a run stopped anywhere (cancelled or
abandoned, crashed, the server restarted, the checkout lost) is continued by the next run
instead of starting over (`<pack>/.shared/scripts/checkpoint.ts` and `restore.ts`). A run
paused at a question is stopped with `archon workflow abandon`, not `cancel`.

- **What is saved, when:** the learnt parts; the approved feature list; the architecture's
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
  one) and its drafts, or goes straight to its gate when its interview had ended. A feature
  saved as done whose files no longer pass its gates is done again.
- **The brief changed** since the work was saved: the run stops and says on the ticket how to
  go on: put the saved brief back to continue, or start over with the input `reset=true` (or
  by deleting the manifest section). Input `redo` names stages to do again although saved.
- **Not saved:** the feature-list rounds before approval (a stop there asks the owner again
  for that list), and an answer in the seconds between the owner giving it and the next
  round recording it.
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
| `bdd-sprint-active` | sprint ticket | `bdd-sprint-ship` is working on it |
| `bdd-sprint-blocked` | sprint ticket | the sprint stopped; its comment says why |
| `bdd-foundation-ship` | sprint ticket | the foundation sprint (no feature; `bdd-foundation-ship` builds it) |

Labels are state for people, derived from the facts by each workflow's last node; they
start nothing except `bdd-requirements`.

## Gates (`<pack>/.shared/gates/`)

Run from the repository root.

| Command | Checks | Used by |
|---|---|---|
| `python3 <pack>/.shared/gates/requirements.py [files]` | the form of `docs/requirements/*.yaml` | requirements, split, ship |
| `python3 <pack>/.shared/gates/architecture.py` | the form of `docs/architecture/*.yaml`; every decision has `verify`; every `alint:` link names a rule of `.alint.yml`; `alint validate-config`; `code.yaml` names the lint config and command | requirements, ship |
| `python3 <pack>/.shared/gates/feasibility.py` | each feature fits a sprint and its budget; every example can run in the one environment the gates start | requirements |
| `python3 <pack>/.shared/gates/delta.py <base> <delta> <result>` | a delta was merged exactly | ship |
| `python3 <pack>/.shared/gates/frozen.py record\|check [--unsealed]\|paths\|unsealed\|deploy-files` | the frozen set's hashes (requirements, architecture, `.alint.yml`, the lint configuration, the files app.yaml names, its deploy files, `docs/foundation.json`, `docs/deploy.json`); no link, no missing named file; `--unsealed`: the files a foundation writes before its seal stay out until it | ship, foundation |
| `bash <pack>/.shared/gates/validate.sh requirements` | requirements and architecture forms | ship (apply) |
| `bash <pack>/.shared/gates/validate.sh tests` | the above, then the tests: static, reference, red | ship (tests) |
| `bash <pack>/.shared/gates/validate.sh [all] [--base <ref>]` | (with no mode: `foundation` when the base holds no `docs/foundation.json` and the tree does, else `all`) a coding sprint's full triad: architecture (`alint check`), app.yaml's form, the language linter, every test of every active feature within budget, the standard checks on every page the tests opened, the history, every feature the base recorded still recorded, the launch check when the base has a version 2 foundation, the frozen set | ship (build), merge |
| `bash <pack>/.shared/gates/validate.sh foundation [--base <ref>] [--allow <path>]...` | a foundation sprint: architecture, app.yaml version 2 complete, `alint check`, the linter, the foundation's history (architecture first, no feature, no test), the launch check, the frozen set (`--unsealed`; the paths after `--allow` may differ) | foundation, bdd-validate |
| `python3 <pack>/.shared/deploy/vercel.py provision\|deploy\|revision\|seed\|alias\|status` | the pack's only holder of the deploy token: fixed operations on the product's Vercel project, bound to its ledger and a phase, no delete, every output redacted | foundation, snapshot |
| `python3 <pack>/.shared/deploy/live.py stage\|promote\|retire\|serving\|reserve\|release\|status` | the kept copy of the last snapshot on this machine, and the product's reservation | snapshot, merge |
| `python3 <pack>/.shared/deploy/snapshot.py <step>` | the snapshot's deterministic steps, each recorded before it answers (a resume continues, debits nothing twice, deploys nothing twice); the merge's recheck | snapshot, merge |
| `python3 <pack>/.shared/gates/launch.py form\|local\|remote <sha>\|janitor` | app.yaml version 2's form; the app built, started (two copies), probed, reset and stopped with real Docker, and reached through Tailscale; the deployment answering the commit; Docker projects of gone checks removed by their label | architecture, validation |
| `python3 <pack>/.shared/gates/launch.py base [--base <ref>] [--record <file>]` | a coding sprint's pinned base holds `docs/foundation.json` and passes `launch.py local` in a checkout of that commit apart from the sprint's (a temporary worktree, removed after) | ship (`foundation_check`) |
| `python3 <pack>/.shared/gates/launch.py deploy-delta [--base <ref>]` | what the sprint changes of the deploy target against its base, as JSON; `provision` true when a target, project, resource or secret name must be created before the next deploy (the snapshot's provision operation does it) | ship (`provision_request`) |
| `python3 <pack>/.shared/gates/look.py kind\|page\|run\|record\|marked\|unmarked` | looks at the reference (`reference` of app.yaml: a url, or a local app it starts and resets) in the pack's own browser: what a page shows at each size with every visible part's box, or what your own script sees after an action; records a source check into the parts (counting what differs), fingerprints the examples marked on_reference, checks the ground of an example unmarked | requirements (learn, the source check), ship (examples whose tests fail on the reference) |
| `python3 <pack>/.shared/gates/mutate.py check\|patches\|logic\|report <dir>` | the mutation step after the code (mutation.md): code patches and Stryker logic mutants run against the tests; what survived | ship (bdd-mutate) |

## Roles and models

Model aliases are set on the install (`archon ai alias set`), all of them (the delivery's below):

| Alias | Model | Fallback tier | Writes or checks |
|---|---|---|---|
| `@bdd-writer` | Claude Opus | `large` | learns the source, proposes features, writes requirements, architecture, the next sprint, tests, change requests |
| `@bdd-lens` | Claude Opus | `large` | the lens questions |
| `@bdd-fast` | Claude Sonnet | `medium` | picking the lenses (`route`), grouping their questions (`group`) |
| `@bdd-merger` | Claude Sonnet | `medium` | merges a ticket's deltas into `docs/` |
| `@bdd-checker` | Codex | `medium` | reviews everything `@bdd-writer` wrote; looks at the reference for the examples marked `on_reference` (the source check) |
| `@review-tests` | Codex | `medium` in `bdd-sprint-ship`'s `review_tests`; `@reviewer`, then `medium`, in the delivery's tests lens | the pack's tests review and the delivery's tests lens |

A workflow names each alias in a list ending in its fallback tier (`['@bdd-checker', medium]`),
as an installed pack must. The tier is the install's (`tiers:`, else the built-in tier of its
default provider), so the rule that the checker is the other provider holds only when these
aliases are defined, and a misspelt alias falls back silently.

The delivery in `bdd-sprint-ship` (Archon's SDLC blocks) names its own aliases: `@implementer`,
`@planner`, `@investigator`, `@triage`, `@reviewer`, `@review-code`, `@review-route`,
`@review-seams`, `@review-errors`, `@review-docs`, `@review-ux`, `@review-simplify`,
`@settle-threads`, `@ci`, `@pr-prepare`, `@update-pr-body`. Undefined, each falls back to its tier,
so on a server whose tiers are Claude the code would be written and reviewed by Claude. Set:

| Alias | Model | Serves |
|---|---|---|
| `@implementer` | Claude Opus | writes the code (pinned, not left to the `large` tier) |
| `@review-code`, `@review-ux`, `@review-verify` | Codex, effort high | the code and ux lenses and the three verifiers (`large` in the review) |
| `@reviewer` | Codex, effort medium | the review's scope and synthesis; any review node whose own alias is missing |
| `@review-seams`, `@review-errors`, `@review-docs`, `@review-simplify` | Codex, effort medium | the lenses the review rates `medium` |
| `@review-route` | Codex, effort low | picks the lenses |
| `@settle-threads` | Codex, effort medium | judges the writer's answers to review threads (fixed or declined) |
| `@ci` | Codex, effort medium | judges whether a red check comes from the change |

`@review-tests` (above) is the tests lens. `@planner`, `@investigator`, `@triage`, `@pr-prepare`
and `@update-pr-body` plan, route or write and stay on their tiers. With two providers the three
verifiers are Codex: they re-check Codex's findings, since a Claude verifier could clear a blocker
in Claude's own code. Not reviewed by another provider: what `apply_answer` changes from the
owner's answer during the build, and `dmerge`'s merge of a ticket's deltas (gates and `dcheck`
only). The aliases are the server's, so Archon's bundled workflows there use them too. A run keeps
the aliases it started with; the server reads them when it starts.

The product owner answers behaviour questions and the architect architecture questions;
each question names its role. Scripts own every write to GitHub and every gate.
