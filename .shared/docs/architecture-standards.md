# The pack's architecture standards

Two lists. **Asked:** fifteen base questions every foundation's architect is asked first, each
with a default the architect can take in one word (`all: standard` takes them all). An answer
becomes one short decision in the area file named: the default's words with this file as its
source, or the architect's own words. Nothing here is written without the architect's word.
**The pack's contract:** what the pack checks every product by. It is not asked and not
written as decisions: the format says which file holds what it needs.

## Asked

The words of each question and its default are in `architecture-base.yaml`, beside this file.

- **T2 Sign-in** (`tests.yaml`): how the tests sign in on this computer.
- **T3 Outside hosts** (`tests.yaml`): whether the started work may call one while the examples run.
- **T4 Browser** (`tests.yaml`): the browsers and window sizes the UI tests run in.
- **T8 Reference** (`tests.yaml`, `app.yaml`): how the gates reach an original the work copies.
- **T9 Standard checks** (`tests.yaml`): whether they run, and at which screen sizes.
- **C1 Linter** (`code.yaml`): which linter and formatter, with which rules.
- **C2 Names** (`code.yaml`): the conventions for names, files and folders.
- **C3 Types** (`code.yaml`): how strict type checking is.
- **C4 Generated code** (`code.yaml`): where it lives and how it is kept fresh.
- **C5 Packages** (`code.yaml`): how packages are installed and pinned.
- **S1 Secrets** (`security.yaml`): where secrets and configuration live.
- **D1 Services** (`system.yaml`): how the app runs on this computer for the gates.
- **D3 Ports** (`security.yaml`): what the app publishes on this computer, and to whom.
- **D7 Deployment** (`system.yaml`): how a deployment gets its secrets and its test content.
- **D8 Reaching the deployment** (`security.yaml`): who may reach it, and how it is signed in to.

## The pack's contract

### tests (`tests.yaml`, `app.yaml`)

- **T1 State.** Every test sets up, before it acts, the state its example's `given` says, and
  relies on nothing else: no other test, no order, no earlier run. The tests run in any
  order and side by side; one that needs data all tests share in one exact state runs with
  no other beside it. A decision of the architecture (the tests lens asks it) names how a test
  puts the local work's data into a given state: a way that reaches everything a test can
  change (data that is only ever added to as well), is fast, restarts no service, and is not there on the deployment. When that way
  writes a store directly, `tests.yaml`'s `state` lists every table the setup writes and every
  column it writes there, by the exact names the code will use; the tests are written before
  the code and guess no name. It works on the foundation the sprint starts from: the tests are
  written before the code and fail first on a check, never in their setup.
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

### deployment (`app.yaml` version 2)

How a product with a foundation runs on this computer and, when the brief or the architect says
where it is deployed, there.

- **D2 Detached start.** `start` brings every service up detached and exits 0; `stop` is the
  only teardown and removes the project's containers, networks and volumes.
- **D4 Ready and revision.** `ready` answers 2xx once every service the pages need answers (its
  body says so for each, e.g. `"database":"ok"`); `revision` answers the 40-character commit
  the app was built from (`$BDD_REVISION`, given to the build only: a build argument baked into
  the image; on the deployment, what `deploy` was given), as plain text.
- **D5 Probes.** Each probe names a marker its page holds: a 200 alone proves nothing. A probe
  that names `needs` fails while that service is stopped. The home page's marker is one the
  page still holds after a feature replaces what it shows, never the words of the foundation's
  placeholder. Which pages and which services are proved is the architect's.
- **D6 Reset.** `fingerprint` prints one line that changes whenever the seeded data does;
  `dirty` changes it; `reset` puts it back exactly, through the app's own write path or the
  database's own tools.
