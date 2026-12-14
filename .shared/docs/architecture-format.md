# Architecture files

The architecture is code: decisions in `docs/architecture/<area>.yaml`, each linked to
the check that holds it. `<pack>/.shared/gates/architecture.py` checks the form below.

## A decision file

```yaml
area: code                      # the file's stem; one file per area
owner_log: architecture.owner.md
decisions:
  - id: A12                     # unique across docs/architecture: A1, A2, ... (continue from the last)
    decision: "Code under core/ never imports from adapters/."
    settles: [Q7]               # the questions of docs/architecture/interview/questions.yaml it answers
    source:                     # where the decision comes from, exactly one form
      by: architect             # brief | architect | standard
      quote: "Q7: the core stays free of the adapters"   # brief: its exact words in product.brief.md; architect: the words in owner_log
      # standard: "the named practice"                   # by: standard
    verify:                     # how it is held, exactly one key
      alint: core-does-not-import-adapters   # a rule id in .alint.yml
      # review: "the code review checks that every outside call has a timeout"
      # operator: "after deployment, a person opens the admin from a phone and signs in"
```

- A decision answers one question in plain words, one to three sentences a reader can
  check; it names no tool unless the decision is the choice of that tool. It is split into
  two only when its parts are held by different checks, never to be smaller.
- `verify.alint` names a rule `alint list` reports for `.alint.yml`. Use it only where a
  rule guards what the code could break unnoticed and fails when the decision is broken:
  imports between folders (`import_gate`), forbidden files (secrets, dumps), a required
  value in a configuration file. No decision is written only so that a rule can hold it.
- A `by: standard` decision gives a question's `default`, with the practice the question names
  in `standard`, and only when the architect left that question to its default. The base
  questions of a foundation (`architecture-standards.md`, "Asked") are questions of the
  catalogue like the lenses'. No decision enters without the architect's word.
- A question of the catalogue that is not architecture (what the platform decides by
  default, how a number is checked, how the product is operated) goes to
  `no-decision.yaml` as `Qn: not architecture: <why>`, unless the architect answered it
  (`Qn: none` excepted, see `settles`).
- `verify.review` says how a reviewer checks it; the delivery's review reports each such
  decision this sprint adds or changes as met or not met.
- `verify.operator` says what a person observes after deployment, when only a person can
  observe it (a hosted provider's setting, a physical device, what exists only on the live
  deployment). It is built like any other decision; only that observation is left to the person,
  listed in the pull request. It never blocks the delivery and is never a question. Missing
  tools or a check no one wrote do not make a decision one: it stays `review`.
- `settles` lists the questions of the architecture's catalogue
  (`docs/architecture/interview/questions.yaml`) the decision answers. A question whose
  answer is that the work has none of it is settled by a decision saying so. Only a
  question that truly needs no decision goes in `docs/architecture/interview/no-decision.yaml`
  as `Qn: <why>`. A question the architect answers `Qn: none` (nothing is fixed; the base
  and the framework's default hold) goes there too, with the architect's words, and makes
  no decision. The gate checks that every question of the catalogue is in one of them.

## Areas

The architecture lenses (system, code, tests, data, security, performance) decide which areas the work needs.

| File | Holds |
|---|---|
| `system.yaml` | components, their boundaries and responsibilities, where it runs, data stores, outside services and embeds and what happens when one fails |
| `code.yaml` | language, framework and versions, modules, layers and dependency rules, how styles and motion are built, generated code, packages, and the **lint** block below |
| `data.yaml` | schemas, identities, how existing content is carried over and seeded, how schema changes reach each database |
| `tests.yaml` | how the gates start the work and with what, the **environment**, **budget** and **costs** blocks below |
| `security.yaml` | secrets, access, what is exposed to whom |
| `performance.yaml` | how pages or responses are produced and served, caching and how a change reaches it |

Architectures written before these six lenses may hold other areas (`operations.yaml`,
`integration.yaml`, `delivery.yaml`, `parity.yaml`); they stay valid.

### `code.yaml`: the language linter

```yaml
lint:
  config: [<every file that configures the linter or the formatter, their ignore files among them>]   # named here, written by the foundation, sealed with it
  command: "<runs the linter and the formatter's check>"   # exits 0 when clean; run from the repository root
  install: "<installs them>"        # optional: what the command needs installed first
```

The package knows no language: it runs `lint.command` and seals `lint.config`. The architecture
names these paths and writes none of the files; what they must hold is a decision (base question
C1). The foundation's delivery writes them with the code they check and runs the command until
it passes; its reviewer holds them to the decisions; the foundation's seal freezes them with
the files `app.yaml` names, and a feature sprint changes one only as "A sealed file a sprint's
data needs changed" says. Every setting of the linter and the formatter is in a file named
here. `lint.command` calls the linter and the formatter themselves, with their flags written
out, not a script the package file defines: that file is not sealed. A product whose architect
decided it has no linter writes `lint: none`; the validation then runs none. A missing block fails.

### `tests.yaml`: the environment and the budget

```yaml
environment: "The app starts once from docs/architecture/app.yaml with the seeded data and no
  secret; every example runs against that one instance."
budget: { suite_seconds: 110, test_seconds: 30 }   # the default per feature (the contract, T5)
standard_checks: { sizes: [[<width>, <height>], …] }   # the sizes the decision on T9 names; none: the standard checks do not run
standard_skip: []                   # pages the standard checks do not read (base question T9)
costs:                              # estimated seconds per example, by kind (the contract, T6)
  default: 1.5
  interaction: 3
  layout-sweep: 8
  write: 10
state:                          # what a test's setup writes directly (the contract, T1); absent: nothing
  - { table: counter, columns: [value] }
  - { table: changes, columns: [id, direction, value, created_at] }
```

`state` is no decision and takes no id. It is there when a decision has the tests write a store
directly, and names every table and column that setup writes.

`feasibility.py` holds every feature to these: its examples × their cost within its
budget, and no example that needs another environment (a key, a secret, another start)
unless its rule is `verify: review`. It reads a feature's requirements, so it is a gate of
every feature sprint, never of a foundation (which has no feature). The pack runs it there
without being told: no decision names `feasibility.py`. A decision on the budget or the costs
has a `verify.review` line that says only what a reviewer reads: the numbers of `tests.yaml`
against `docs/requirements/plan/features.yaml` (the budget) or against the decision (the costs).

## `app.yaml`: how the gates build, start, check and stop the app

A new product's foundation writes **version 2**; an older product keeps version 1 (below).

```yaml
version: 2
app:
  cwd: .                         # its folder, from the repository root (default .)
  compose: compose.yaml          # the Compose file, from the repository root
  services: [web, db]            # every service the app runs, each in Docker
  web: { service: web, container_port: 3000 }   # the service that answers, and its port inside
  build: [bash, ops/build.sh]    # builds the images; run before every start of a new tree
  start: [bash, ops/start.sh]    # brings every service up DETACHED and exits 0
                                 # (docker compose -p "$NAME" -f "$COMPOSE_FILE" -f "$BDD_COMPOSE_OVERRIDE" up -d)
  stop: [bash, ops/stop.sh]      # required: the only teardown (containers, networks, volumes)
  reset: [bash, ops/reset.sh]    # puts the data back to the seeded state
  dirty: [bash, ops/dirty.sh]    # changes the data, so the reset has something to undo
  fingerprint: [bash, ops/fingerprint.sh]   # prints one line that changes when the data does
  ready: { path: /__bdd/ready, timeout_seconds: 180 }   # answers 2xx once everything is up
  revision: /__bdd/revision      # answers the 40-character commit the app was built from
  helpers: [ops/lib.py, web/Dockerfile]   # optional: other files the commands rely on (frozen with them)
  timeouts: { build: <seconds> }   # optional: a command's own limit, at most the pack's; only when a decision gives one
  probes:                        # what the launch check asks; each answer must hold `contains`
    - { path: /, status: 200, contains: "<a marker every page of the app holds>" }
    - { path: /__bdd/ready, status: 200, contains: '"database":"ok"', needs: [db] }
deploy:                               # absent: the product is not deployed
  address: { scheme: https, host: .example.test }   # what every address the commands print must have
  credentials: [<TOKEN_NAME>]   # names only; [] when there is no credential
  provision: [bash, ops/deploy/provision.sh]   # makes the test environment exist
  deploy: [bash, ops/deploy/deploy.sh]         # deploys the files it is run in
  promote: [bash, ops/deploy/promote.sh]       # optional: points the permanent address at a deployment
  seed: { endpoint: /__bdd/seed }              # optional: the deployment loads its test content itself
  files: [<each file the deployment needs beyond the app>]   # [] when it needs none
  timeouts: { deploy: <seconds> }              # optional: as `app.timeouts`
  probes: [{ path: /, status: 200, contains: "<a marker>" }]
reference:                       # optional, as in version 1
  url: https://example.com
```

- **Every command is a list of words** (`[bash, ops/start.sh]`); a string is refused. The script
  a command runs, the Compose file, the `cwd` and each helper are paths inside the repository
  (relative, no `..`, no link).
- **The start contract.** With `services`, `start` brings every service up detached (`docker
  compose up -d`) and exits 0; a non-zero exit is the failure. The gates then wait for
  `ready.path` to answer 2xx for at most `ready.timeout_seconds`. `stop` is the only teardown:
  it removes the project's containers, networks and volumes (`docker compose down -v`). Without
  `services`, `start` serves on `$PORT` in the foreground, as in version 1. A foundation cannot be
  started that way yet: the launch check runs Compose services only.
- **The commands' variables.** Each command runs with `$NAME` and `$COMPOSE_PROJECT_NAME` (the
  Compose project, a name no other run uses: pass it as `-p "$NAME"`), `$COMPOSE_FILE` (the
  declared Compose file; every service must be started from it) and `$BDD_COMPOSE_OVERRIDE` (the
  gates' own Compose file: every `docker compose` call passes it after the declared one,
  `-f "$COMPOSE_FILE" -f "$BDD_COMPOSE_OVERRIDE"`; it labels the containers, and in the mutation
  step mounts the mutation switch into them; the launch check fails a service started without
  it). `build` alone also gets `$BDD_REVISION`: the commit the tree is at, or, when the tree
  differs from its commit (a mutant's patch, the instrumented code), a key of the tree as it is:
  build it into the image (a build argument), so `revision` answers exactly what the running
  images were built from; the gates refuse an app that answers anything else, an app with
  services that names no `revision`, and a container of a service the Compose file builds that
  runs an image not built for this run (Compose labels what it builds with the project). Nothing else,
  never a secret. Without `services` the commands reach no Docker.
- **Ports.** In the copies the gates start from `app.compose`, Docker chooses the host port of
  whatever a service publishes (`ports: ["127.0.0.1::3000"]`); the gates read the web
  service's back. A fixed host port is refused there: two copies of the app run side by side.
  Which services publish a port, and on which address, is a decision (`security.yaml`).
- **Probes.** Each answers `status` with `contains` in its body: a 200 alone proves nothing. A
  probe that `needs` a service fails while that service is stopped and passes once it is
  started again.
- **Reset.** `fingerprint`, `dirty`, the fingerprint differs, `reset`, the fingerprint is as
  before; `dirty` on one copy leaves another copy's fingerprint as it was.
- **`deploy`.** How the product reaches its test environment, as the commands the foundation
  writes and seals with the lifecycle scripts, each a script inside the repository:

  | Command | Given (besides the credential's variables and `$BDD_STATE_DIR`) | Must do | Last line of stdout |
  |---|---|---|---|
  | `provision` | `$BDD_SEED_KEY`, when `deploy.seed` is there | Make everything the deployment needs exist: created only when missing, found again through the script's record. Store `$BDD_SEED_KEY` as the deployment's variable of that name. The pack's requests carry no credential: the revision, the probes and the seed (with its key) answer them. Who else may reach the addresses is the product's decision (`security.yaml`). | with `promote`: the permanent address; without: the environment's one address |
  | `deploy` | `$BDD_REVISION` | Deploy the files of the current folder so that the address it prints answers `app.revision` with `$BDD_REVISION`. With `promote`: as a deployment with an address of its own, leaving the permanent address where it points. | with `promote`: that deployment's address; without: the address `provision` printed |
  | `promote` | `$BDD_DEPLOYMENT` (the address `deploy` printed) | Optional: only when the environment has a permanent address apart from each deployment's. Point the permanent address at that deployment. | the permanent address |

  Each runs through `run.py` like the lifecycle commands (a list of words, `bash -euo
  pipefail`, the short environment), from the repository's root in a clean copy of the commit
  being deployed (its tracked files only), never from the checkout. For each:

  - An address is a URL with the scheme and the host `deploy.address` declares
    (`<scheme>://<host>[:<port>][/<path>]`): no credential, query or fragment. A host declared with
    a leading dot is a suffix (`.example.test` takes `a.example.test`).
  - Exit 0: done. Exit 2: nothing in the files can mend it (the credential refused, a quota, the
    place it deploys to not answering): the run stops and no writer is asked. Any other exit: the
    files' fault; what it printed says why (a build log's end).
  - Safe to run again for the same commit. `provision` runs in every round.
  - **Its own record.** `$BDD_STATE_DIR` is a folder the pack keeps for this product's deploy
    scripts between runs, outside the repository. A script writes there what it made (ids and
    names; never a value of the credential's variables), so that a later run finds it again and
    a second run for the same commit changes nothing.
  - It reads the credential only from the named variables, and never prints it, writes it to a file
    or passes it as an argument.
  - It uses the tools the decisions name and installs nothing on the machine.

  `credentials` names the variables the commands read their credential from, and may be empty:
  the pack sets exactly those, for the command alone, from a file no agent reads, and needs no
  file when none is named. `address` is the scheme and the host every address the commands print
  must have. `host` may be a list of hosts. A product with `promote` may give, in place of
  `host`, `permanent` (the host of the address `provision` and `promote` print) and `deployments`
  (the host of the address `deploy` prints), each one host or a list. `files` is what the
  deployment needs beyond the app, and may be empty. `seed` is optional: when it is there, the
  endpoint answers a POST carrying `Authorization: Bearer $BDD_SEED_KEY` with JSON `{"loaded":
  <how many items>}`. `timeouts` (here and under `app`) gives a command its own limit in seconds,
  at most the pack's. Leave it out unless a decision gives a limit: the pack's then holds. The
  pack runs the commands and then checks for itself: the revision at the address, the seed when
  declared, the probes. Where the product is deployed and what it needs there are decisions
  (`system.yaml`), held by review against the scripts. `launch.py form` refuses any other key.
- **Frozen.** The files `app.yaml` names (the Compose file, each command's script and every
  file it sources, the deploy commands' scripts and what they source, the helpers, the deploy
  files) are frozen with the architecture (`frozen.py`), as is `docs/pack/foundation.json`: a
  later change to one needs its `requirements:` line in `tests/changes.md`, like a change to the
  requirements or the architecture.
- **A sealed file a sprint's data needs changed.** When a feature sprint adds data the seed must
  load or the reset must put back, the lifecycle scripts or the deploy files that do it must
  change, and they are sealed. So is a lint configuration file (`lint.config`), when a decision
  of the sprint changes what the linter or the formatter checks. The architecture interview
  names each such file, once, in `docs/architecture/interview/unseal.yaml`, with the decision
  that needs it:
  `- {path: ops/reset.sh, decision: A57, why: "the history table is emptied with the counts"}`.
  The interview itself changes none of these files, and a file once sealed stays sealed when the
  architecture no longer names it: the delivery changes or removes it, through that entry.
  Only a sealed file (`frozen.py unsealed`) and a decision this sprint adds or changes may be
  named (`order.py unsealed` checks it). The sprint's order lists the file under `files` as
  `{path, unseal: <decision id>}`: the ship lets that one file change, and nobody is asked.
- A foundation's `app.yaml` gives every part above but `helpers`, `deploy` and `reference`
  (`python3 <pack>/.shared/gates/launch.py form`); each lifecycle command runs a script in the
  repository. With a `deploy` block a foundation's `app.yaml` also gives `address`.

**Version 1** (no `version`), read as before for older products:

```yaml
app:                       # the work being built
  cwd: app                 # its folder, from the repository root
  start: [bash, scripts/start.sh]  # serves on $PORT; $NAME is a name no other run uses
  ready: /                 # a path that answers 2xx once it is up
  reset: [bash, scripts/reset.sh]  # optional: puts the data back to the seeded state
  stop: [bash, scripts/stop.sh]    # optional: what the process group does not cover
reference:                 # optional: the source the work copies, started the same way, or url:
  cwd: reference
  start: "<command>"
  ready: /
```

## What the gates do with these files

Everything a writer needs from the gates is here; their source is not to be read.

- **Quotes.** A quote is compared with its source after both are normalised: every run of
  whitespace becomes one space, `**` and backticks are dropped, case is ignored, ends are
  trimmed. `by: brief` must be a part of `docs/requirements/product.brief.md`; `by: architect`
  a part of an answer (the text under `### Answered`) in `architecture.owner.md`.
- **`app.yaml` version 2.** The test gates (`serve.py`) allocate a Compose project name and
  record it, run `build`, then `start`, read back the port Docker chose, wait for `ready`, check
  that `revision` answers what the build was given (the tree's commit or key), run `reset`
  before the tests, and at the end run `stop` and remove every container, network, volume and
  image carrying that project's label (`com.docker.compose.project`), and only those. For a
  product with a foundation a failed start, reset or stop fails the test gates; there is no
  blank page. A coding sprint starts only on a working foundation: `launch.py base` checks
  that the base it is pinned to holds `docs/pack/foundation.json` and passes `launch.py local` in a
  checkout of that commit apart from the sprint's. The launch check (`launch.py local`) runs two copies side by side (A and B) and checks
  everything the list above says, and that after each copy's
  own `stop` nothing of it is left. It builds from the files a commit would hold: nothing
  ignored (installed modules, a runner's output) is in the build. With a `deploy` block, every
  round's validation also rehearses: the pack runs `provision` and `deploy` on the round's files
  and checks the deployment (in a foundation, `promote` too, when it has one). Without `promote` each rehearsal replaces
  what the one address serves. No agent runs them. Every command
  runs as the next item says.
- **`app.yaml`.** A command is a list of words (`[bash, scripts/start.sh]`); an older plain
  string is accepted when it is a plain command line (words, quotes, `$PORT`, `$NAME`, `&&`
  between commands), and anything else (`;`, a pipe, a redirect, another variable, `$(…)`)
  is refused. No shell reads it: the gates run it through `<pack>/.shared/gates/run.py`, in
  `cwd` (from the repository root), with `$PORT` and `$NAME` replaced and set as the variables
  `PORT`, `NAME` and `COMPOSE_PROJECT_NAME`, and nothing else from the environment but `PATH`,
  `LANG`, the account's own `HOME` and `TMPDIR` (in the bdd Archon container) and the Docker
  endpoint the gates use (`DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`, when set). A bash
  script runs as `bash -euo pipefail`: a variable it reads that is not set stops it, as does a
  failing command. The gates ask for `ready` every half second until it answers 2xx, for at most
  `app_start_seconds` of `<pack>/.shared/gates/settings.yaml` (180), and stop the whole process
  group at the end. The gates run `reset` once before every run of the tests, so that a run does
  not start from what the last one left. That run is the gates' own: no test relies on its
  having happened, and each sets up its own state (`tests-format.md`, "Each test").
  `tests/run.sh` is given the copy's values for that (`tests-format.md`, Layout).
  `lint.command` and `lint.install` in
  `code.yaml` are read and run the same way.
- **`lint.config`.** In the interview, `architecture.py --interview` refuses a lint
  configuration file written or changed there: the architecture names them and writes none.
  From the foundation's first round on, the validation wants each of them on disk.
- **`tests.yaml`.** `feasibility.py` adds up each feature's browser-checked examples at the
  cost of their `kind` (else `default`) and refuses a total over `budget.suite_seconds`.
  `test_seconds` is the timeout of one test. The standard checks (`tests.py final`: no text
  cut off by its own box) read every page the tests opened at the sizes `standard_checks`
  names, but the pages whose path is or starts with one of `standard_skip`.
  `standard_checks: none` turns them off. A product founded before the key existed has none:
  the checks run at the pack's eight sizes.
- **`.alint.yml`.** `architecture.py` runs `alint validate-config` and `alint list` only;
  `alint check` runs in the full validation, once the code exists. So a rule about files
  the code will have is right even while those files are missing.

### alint rule kinds (alint 0.15.2)

Each of these loaded and ran in a real `.alint.yml`. `alint list -c .alint.yml` shows
whether yours load; `alint check -c .alint.yml` runs them on the files there are now, so a
rule about files the code will have fails until the code exists.

```yaml
version: 1
rules:
  - id: app-holds-only-its-files          # nothing else in a folder
    kind: file_absent
    level: error
    message: \"<what is wrong, in one line>\"
    paths: { include: [app/**], exclude: [app/index.page, app/main.code] }
  - id: app-has-its-files                 # these files are in a folder
    kind: dir_contains
    level: error
    message: \"<what is wrong, in one line>\"
    select: app
    require: [index.page, main.code]
  - id: readme-exists                     # a file exists
    kind: file_exists
    level: error
    message: \"<what is wrong, in one line>\"
    paths: README.md
    root_only: true
  - id: core-imports-nothing              # imports between files (language: go, python,
    kind: import_gate                     #   rust, js, scala, java, dart, nix or generic)
    level: error
    message: \"<what is wrong, in one line>\"
    paths: app/core.code
    language: js
    forbid: .
  - id: no-fixme-left                     # forbidden content (a regular expression)
    kind: file_content_forbidden
    level: error
    message: \"<what is wrong, in one line>\"
    paths: app/**
    pattern: '\bFIXME\b'
  - id: page-loads-main                   # required content
    kind: file_content_matches
    level: error
    message: \"<what is wrong, in one line>\"
    paths: app/index.page
    pattern: 'src="main\.code"'
  - id: install-from-lock                 # a value in a YAML (or JSON) file
    kind: yaml_path_equals                #   also yaml_path_matches, json_path_equals,
    level: error
    message: \"<what is wrong, in one line>\"
    paths: docs/architecture/code.yaml    #   json_path_matches (with `matches:`)
    path: $.lint.install
    equals: "<installs from the lock file>"
  - id: formatter-defaults                # a size limit
    kind: file_max_size
    level: error
    message: \"<what is wrong, in one line>\"
    paths: .formatter-config
    max_bytes: 0
```
