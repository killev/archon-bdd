# The bdd package

Three Archon workflows that take a product from a brief to merged, tested code, one
sprint at a time, with GitHub issues as the orchestration and `docs/` as the truth.
They are technology-neutral: nothing here names a language, framework or product.

| Workflow | Started by | Does | Ends with (outcome) |
|---|---|---|---|
| `bdd-requirements` | the label `bdd-requirements` on an issue holding the brief | gathers the architecture and every feature's requirements with the product owner and the architect; writes them into that issue (the product ticket) | `ready` |
| `bdd-split` | `bdd-requirements` ending `ready`, or a `bdd-ship` it filed ending `merged` | files **only the next** sprint ticket: the foundation first while the repository lacks the quality files, then one or two features; fails, saying why on the product ticket, when a sprint is already open | `filed`, `complete` |
| `bdd-ship` | the `bdd-split` run that filed its ticket | triage, apply the ticket's deltas to `docs/`, tests, code, simplify, review, merge | `merged`, `blocked` |

Internal blocks, never started by hand: `bdd-architecture` (included by
`bdd-requirements`) and `bdd-requirements-feature` (one child run per feature).

The chain closes through Archon's run-ended bindings on linked items: a sprint ticket's
item is `part_of` the product ticket's item; `bdd-split` ending `filed` starts `bdd-ship`
on the sprint item; `bdd-ship` ending `merged` starts `bdd-split` on the product item.
The chain stops when `bdd-split` ends `complete` (no feature left) or a sprint does not
merge.

## The target repository

What these workflows read and write in the repository they run on:

```
docs/requirements/<feature>.yaml          behaviour: rules, examples, mutants (requirements-format.md)
docs/requirements/<feature>.brief.md      the feature's brief, word for word
docs/requirements/<feature>.owner.md      the owner's answers, word for word, written by the workflow
docs/requirements/<feature>.questions.yaml the feature's question catalogue
docs/requirements/<feature>.parts.md      what was learnt of an existing source, if any
docs/architecture/<area>.yaml             decisions, one file per area (architecture-format.md)
docs/architecture/architecture.owner.md   the architect's answers, word for word
docs/architecture/interview/              the architecture's question catalogue (questions.yaml),
                                          the lens questions, no-decision.yaml, review-notes.json
docs/architecture/app.yaml                how the gates start the app and the reference
.alint.yml                                architecture as code: the rules decisions link to
<lint config>                             the language linter's configuration, named in docs/architecture/code.yaml
tests/                                    the UI tests (tests/run.sh runs them)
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

**Requirements grow by sprint.** The product ticket carries every feature's requirements.
A sprint ticket carries only its own features' requirements; after it merges they are in
`docs/requirements/`. `docs/` is the truth for everything delivered; the product ticket is
the transport for what is not delivered yet.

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

`bdd-requirements` saves its work into the product ticket as soon as each piece exists, so
a run stopped anywhere (cancelled, crashed, the server restarted, the checkout lost) is
continued by the next run instead of starting over (`<pack>/.shared/scripts/checkpoint.ts`,
`bdd-requirements/scripts/restore.ts`).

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
| `bdd-sprint-active` | sprint ticket | `bdd-ship` is working on it |
| `bdd-sprint-blocked` | sprint ticket | the sprint stopped; its comment says why |
| `bdd-foundation` | sprint ticket | the foundation sprint |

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
| `python3 <pack>/.shared/gates/frozen.py record\|check` | the frozen set's hashes (requirements, architecture, `.alint.yml`, the lint configuration) | ship |
| `bash <pack>/.shared/gates/validate.sh requirements` | requirements and architecture forms | ship (apply) |
| `bash <pack>/.shared/gates/validate.sh tests` | the above, then the tests: static, reference, red | ship (tests) |
| `bash <pack>/.shared/gates/validate.sh` | the full triad: architecture (`alint check`), the language linter, every test of every active feature within budget, every mutant killed, the history, the frozen set | ship (build), merge |

## Roles and models

Model aliases are set on the install (`archon ai alias set`), all of them (the delivery's below):

| Alias | Model | Fallback tier | Writes or checks |
|---|---|---|---|
| `@bdd-writer` | Claude Opus | `large` | learns the source, proposes features, writes requirements, architecture, the next sprint, tests, change requests |
| `@bdd-lens` | Claude Opus | `large` | the lens questions |
| `@bdd-fast` | Claude Sonnet | `medium` | picking the lenses (`route`), grouping their questions (`group`) |
| `@bdd-merger` | Claude Sonnet | `medium` | merges a ticket's deltas into `docs/` |
| `@bdd-checker` | Codex | `medium` | reviews everything `@bdd-writer` wrote |
| `@review-tests` | Codex | `medium` in `bdd-ship`'s `review_tests`; `@reviewer`, then `medium`, in the delivery's tests lens | the pack's tests review and the delivery's tests lens |

A workflow names each alias in a list ending in its fallback tier (`['@bdd-checker', medium]`),
as an installed pack must. The tier is the install's (`tiers:`, else the built-in tier of its
default provider), so the rule that the checker is the other provider holds only when these
aliases are defined, and a misspelt alias falls back silently.

The delivery in `bdd-ship` (Archon's SDLC blocks) names its own aliases: `@implementer`,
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
