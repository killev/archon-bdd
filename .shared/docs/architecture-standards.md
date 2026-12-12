# The pack's architecture standards

What every product's architecture holds without asking the architect. A lens never asks
about these. The writer writes each item the product needs as one short decision
`by: standard`, `standard: "bdd pack: .shared/docs/architecture-standards.md, <item>"`, in
the area the item names, with no `settles`. Where the brief or the architect says
otherwise, that wins and the item is not written.

## tests (`tests.yaml`, `app.yaml`)

- **T1 State.** Every test sets up, before it acts, the state its example's `given` says, and
  relies on nothing else: no other test, no order, no earlier run. The tests run in any
  order and side by side; one that needs data all tests share in one exact state runs with
  no other beside it. The decision names how a test puts the local work's data into a given
  state: a way that reaches everything a test can change (data that is only ever added to
  as well), is fast, restarts no service, and is not there on the deployment. When that way
  writes a store directly, `tests.yaml`'s `state` lists every table the setup writes and every
  column it writes there, by the exact names the code will use; the tests are written before
  the code and guess no name. It works on the foundation the sprint starts from: the tests are
  written before the code and fail first on a check, never in their setup.
- **T2 Sign-in.** The seed creates a test-only user whose fixed credential is plainly not a
  secret; seeding refuses any database but the local test one. That local fixture sign-in and
  the deployment's sign-in are separate contracts: the fixed credential never works on the
  deployment (D8).
- **T3 No outside host.** While the examples run, the started work calls no host outside
  this computer: each outside service and store has a local stand-in, named in
  `tests.yaml`'s `environment`.
- **T4 Browser.** One engine (Chromium) with one phone profile (390 px, touch) by default;
  other widths only where an example names them.
- **T5 Budget.** `budget.suite_seconds` is twice the largest estimate of any feature in
  `docs/requirements/plan/features.yaml`, and a later sprint only ever raises it. The work's
  build and start, and what the gates do to the data before a run, are not counted; what
  `tests/run.sh` does before the tests (its installs, its setup) and what each test does to set
  up its state are, so both stay small. `budget.test_seconds` is 30.
- **T6 Costs.** `costs` by an example's kind, in seconds: `default` 1.5 (one page visited
  and checked), `interaction` 3 (a visitor's action and what it shows, motion included),
  `layout-sweep` 8 (one page at every width the example names), `write` 10 (an edit
  published and seen on the site, its state set up first).
- **T7 Review.** What the local work cannot show (the hosting, its CDN and storage, figures
  measured on the deployment, the overall likeness to a reference) is checked by review.
- **T8 Reference.** When the work copies something that runs, `reference` in `app.yaml` is
  that original by its address (`reference: {url: ...}`).
- **T9 Standard checks.** The pack's standard checks (no text cut off by its own box at any
  main screen size) read every page the tests open. `standard_skip` in `tests.yaml` lists the
  paths of a user interface the work does not style itself, such as a content system's own
  admin (`/admin`); nothing else.

## code (`code.yaml`)

- **C1 Linter.** The language's standard linter with its recommended rule set (and the
  framework's, when it has one) and the language's standard formatter with its defaults; a
  warning fails. They check the product's own files only: generated files are excluded, and so
  are the files the pack writes in its own format (`docs/`, `.alint.yml`, `tests/changes.md`,
  `tests/mutations.md`), since nobody may reformat them and a check over them could never pass.
  The decision says this in words for the stack chosen: which linter, which formatter, which
  rule sets, what is excluded. The architecture writes no configuration file: the foundation's
  delivery writes the files `lint.config` names and runs `lint.command` on its own code until
  it passes.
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

## deployment (`app.yaml` version 2, `system.yaml`)

What every product with a foundation holds: how it runs on this computer and, when the brief
names a hosting target, on the deployment. Written into `app.yaml` (the format:
`architecture-format.md`), and as `by: standard` decisions where a decision is needed.

- **D1 Services in Docker.** Every service the app runs (its web server, its database, each
  local stand-in) is a service of one Compose file, named in `app.services`; nothing the app
  needs is installed on this computer.
- **D2 Detached start.** `start` brings every service up detached and exits 0; `stop` is the
  only teardown and removes the project's containers, networks and volumes; every service has
  `restart: unless-stopped`, and Docker starts at login, so a copy outlives a restart of the
  computer.
- **D3 Ports.** Only the web service publishes a port, on `127.0.0.1`, chosen by Docker
  (`127.0.0.1::<port>`); every Compose name comes from `$NAME` (`-p "$NAME"`), so two copies run
  side by side.
- **D4 Ready and revision.** `ready` answers 2xx once every service the pages need answers (its
  body says so for each, e.g. `"database":"ok"`); `revision` answers the 40-character commit
  the app was built from (`$BDD_REVISION`, given to the build only: a build argument baked into
  the image; on the deployment, what `deploy` was given), as plain text.
- **D5 Probes.** At least the home page and, where the framework has one, its admin, each by
  a marker the page holds; and, for every service but the web one, a probe that needs it
  (`needs: [<service>]`). The home page's marker is one the page still holds after a feature
  replaces what it shows (something the app puts on every page it serves), never the words of
  the foundation's placeholder.
- **D6 Reset.** `fingerprint` prints one line that changes whenever the seeded data does;
  `dirty` changes it; `reset` puts it back exactly, through the app's own write path or the
  database's own tools.
- **D7 Deploy target.** The product deploys itself: `provision`, `deploy` and `promote` are its
  own scripts, run by the pack. The build runs on the provider, never on this computer. A
  decision names where it is hosted and each resource with its plan; the scripts create exactly
  those. Secrets live with the provider: `provision` sets them, and none is in the repository.
  `credentials` holds the names the provider's own tool reads. The deployment loads its test
  content itself at `deploy.seed.endpoint`, which the pack calls after it has checked the
  revision.
- **D8 Remote sign-in.** The deployment is never signed in to with the local fixture
  credential (T2): its sign-in comes from a provider secret; nothing stands in front of the
  addresses (format, `deploy`).
