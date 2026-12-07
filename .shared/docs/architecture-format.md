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
```

- A decision answers one question in plain words, one to three sentences a reader can
  check; it names no tool unless the decision is the choice of that tool. It is split into
  two only when its parts are held by different checks, never to be smaller.
- `verify.alint` names a rule `alint list` reports for `.alint.yml`. Use it only where a
  rule guards what the code could break unnoticed and fails when the decision is broken:
  imports between folders (`import_gate`), forbidden files (secrets, dumps), a required
  value in a configuration file. No decision is written only so that a rule can hold it.
- What the pack's standards give (`architecture-standards.md`) is written without asking,
  as `by: standard` decisions naming their item
  (`bdd pack: .shared/docs/architecture-standards.md, T1`), with no `settles`.
- A question of the catalogue that is not architecture (what the platform decides by
  default, how a number is checked, how the product is operated) goes to
  `no-decision.yaml` as `Qn: not architecture: <why>`, unless the architect answered it.
- `verify.review` says how a reviewer checks it; the delivery's review reports each such
  decision a change touches as met or not met.
- `settles` lists the questions of the architecture's catalogue
  (`docs/architecture/interview/questions.yaml`) the decision answers. A question whose
  answer is that the work has none of it is settled by a decision saying so. Only a
  question that truly needs no decision goes in `docs/architecture/interview/no-decision.yaml`
  as `Qn: <why>`. The gate checks that every question of the catalogue is in one of them.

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
  config: [<the linter's configuration file>]   # frozen with the quality files
  command: "<runs the linter>"      # exits 0 when clean; run from the repository root
  install: "<installs it>"          # optional: what the command needs installed first
```

The package knows no language: it runs `lint.command` and freezes `lint.config`.

### `tests.yaml`: the environment and the budget

```yaml
environment: "The app starts once from docs/architecture/app.yaml with the seeded data and no
  secret; every example runs against that one instance."
budget: { suite_seconds: 110, test_seconds: 30 }   # the default per feature (standards T5)
standard_skip: []                   # pages the standard checks do not read (standards T9)
costs:                              # estimated seconds per example, by kind (standards T6)
  default: 1.5
  interaction: 3
  layout-sweep: 8
  write: 10
```

`feasibility.py` holds every feature to these: its examples × their cost within its
budget, and no example that needs another environment (a key, a secret, another start)
unless its rule is `verify: review`.

## `app.yaml`: how the gates start the app

```yaml
app:                       # the work being built
  cwd: app                 # its folder, from the repository root
  start: [bash, scripts/start.sh]  # serves on $PORT; $NAME is a name no other run uses
  ready: /                 # a path that answers 2xx once it is up
  reset: [bash, scripts/reset.sh]  # optional: puts the data back as the tests expect it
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
- **`app.yaml`.** A command is a list of words (`[bash, scripts/start.sh]`); an older plain
  string is accepted when it is a plain command line (words, quotes, `$PORT`, `$NAME`, `&&`
  between commands), and anything else (`;`, a pipe, a redirect, another variable, `$(…)`)
  is refused. No shell reads it: the gates run it through `<pack>/.shared/gates/run.py`, in
  `cwd` (from the repository root), with `$PORT` and `$NAME` replaced and set as the variables
  `PORT`, `NAME` and `COMPOSE_PROJECT_NAME`, and nothing else from the environment but `PATH`,
  `LANG` and a `HOME` and `TMPDIR` of its own (one `HOME` from start to stop). A bash script runs
  as `bash -euo pipefail` and must lie in the repository; a variable it reads that it is not
  given and does not set, or an empty default such as `${X:-}`, is refused before it runs. It
  runs in a sandbox (macOS): it writes only in the repository and its own folders, reads no
  credential, and reaches Docker (its services) only as an app command. The gates ask for
  `ready` every half second until it answers 2xx, for at most `app_start_seconds` of
  `<pack>/.shared/gates/settings.yaml` (180), and stop the whole process group at the end.
  `reset` runs before every run of the tests. `lint.command` and `lint.install` in `code.yaml`
  are read the same way, without Docker.
- **`tests.yaml`.** `feasibility.py` adds up each feature's browser-checked examples at the
  cost of their `kind` (else `default`) and refuses a total over `budget.suite_seconds`.
  `test_seconds` is the timeout of one test. The pack's standard checks (`tests.py final`)
  read every page the tests opened, but those whose path is or starts with one of
  `standard_skip`.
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
