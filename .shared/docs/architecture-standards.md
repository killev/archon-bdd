# The pack's architecture standards

What every product's architecture holds without asking the architect. A lens never asks
about these. The writer writes each item the product needs as one short decision
`by: standard`, `standard: "bdd pack: .shared/docs/architecture-standards.md, <item>"`, in
the area the item names, with no `settles`. Where the brief or the architect says
otherwise, that wins and the item is not written.

## tests (`tests.yaml`, `app.yaml`)

- **T1 State.** Every example starts from the seeded data and depends on no other. Examples
  that only read run in parallel; one that writes runs alone and puts back what it changed,
  before and after, even when it fails, through the work's own write path.
- **T2 Sign-in.** The seed creates a test-only user whose fixed credential is plainly not a
  secret; seeding refuses any database but the local test one.
- **T3 No outside host.** While the examples run, the started work calls no host outside
  this computer: each outside service and store has a local stand-in, named in
  `tests.yaml`'s `environment`.
- **T4 Browser.** One engine (Chromium) with one phone profile (390 px, touch) by default;
  other widths only where an example names them.
- **T5 Budget.** `budget.suite_seconds` is twice the largest estimate of any feature in
  `docs/requirements/plan/features.yaml`, and a later sprint only ever raises it. The work's
  build, start and `reset` are not counted; what `tests/run.sh` does before the tests (its
  installs, its setup) is, so it stays small. `budget.test_seconds` is 30.
- **T6 Costs.** `costs` by an example's kind, in seconds: `default` 1.5 (one page visited
  and checked), `interaction` 3 (a visitor's action and what it shows, motion included),
  `layout-sweep` 8 (one page at every width the example names), `write` 10 (an edit
  published and seen on the site, run alone).
- **T7 Review.** What the local work cannot show (the hosting, its CDN and storage, figures
  measured on the deployment, the overall likeness to a reference) is checked by review.
- **T8 Reference.** When the work copies something that runs, `reference` in `app.yaml` is
  that original by its address (`reference: {url: ...}`).
- **T9 Standard checks.** The pack's standard checks (no text cut off by its own box at any
  main screen size) read every page the tests open. `standard_skip` in `tests.yaml` lists the
  paths of a user interface the work does not style itself, such as a content system's own
  admin (`/admin`); nothing else.

## code (`code.yaml`)

- **C1 Linter.** The language's standard linter with its recommended configuration (and the
  framework's, when it has one) and the language's standard formatter; zero warnings;
  generated files excluded.
- **C2 Names.** The language's and the framework's official conventions for names, files and
  folders.
- **C3 Types.** For a typed language its strict mode; a type error fails the build.
- **C4 Generated code.** Committed at a fixed path, produced only by its generator; a check
  fails when it is stale.
- **C5 Packages.** The package manager that ships with the runtime (not one a framework's
  scaffold prefers); one committed lock file; every install from it, frozen; direct
  dependencies at exact versions; the runtime version the brief names, pinned; stable
  releases only.

## security (`security.yaml`)

- **S1 Secrets.** No secret in the repository; configuration from the environment, checked
  at start with a message naming a missing variable; a committed example file with
  local-safe values only.
