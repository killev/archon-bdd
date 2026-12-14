# archon-bdd

An [Archon](https://github.com/coleam00/Archon) workflow pack that takes a product from a
short brief in a GitHub issue to merged, tested code, one sprint at a time: requirements
first (worked out with the product owner and the architect), then UI tests that fail
before the code exists, then the code. Every step is checked by scripts (the pack's gates).
What a model writes (requirements, architecture, tests, code) is also reviewed by a model of the
other provider, given the server's model aliases (see "Roles and models" in
`.shared/docs/README.md`). The product is a web application: it answers HTTP and has pages a
visitor meets. The pack names no language, framework, provider or protocol for it: how the
product is built, run, tested and deployed is what its own architecture declares, and the pack
checks it against that. What the pack still fixes today is listed in
`.shared/docs/architecture-standards.md` ("The pack's contract") and, until they move, Docker
Compose for the local run and one test runner.

The pack is installed once on an Archon server and used by every project registered there.
A project holds only its product: `docs/` (requirements, architecture), `tests/` and its
code.

## The flow

| Workflow | Started by | Does | Ends |
|---|---|---|---|
| `bdd-requirements` | the label `bdd-requirements` on an issue holding the brief | once per product: learns what the brief points to and splits the product into features (and the rules every feature holds) with the product owner, published into that issue | `ready` |
| `bdd-split` | `bdd-requirements` ending `ready`, or a ship ending `merged` | files only the next sprint issue: first the foundation (a sprint with no feature), then up to three features a sprint | `foundation`, `sprint`, `complete` |
| `bdd-foundation-requirements` | `bdd-split` ending `foundation` | the foundation's architecture with the architect; writes the sprint order into the sprint issue | `ready` |
| `bdd-sprint-requirements` | `bdd-split` ending `sprint` | the architecture this sprint adds with the architect, then each feature's requirements with the product owner; writes the sprint order into the sprint issue | `ready` |
| `bdd-foundation-ship` | `bdd-foundation-requirements` ending `ready` | the running skeleton: the order committed and frozen, the delivery (written with its own deploy scripts, validated, rehearsed on the test environment by running them, reviewed by the foundation reviewer), the lifecycle and deploy scripts and the deploy files sealed, the snapshot, the merge | `merged` |
| `bdd-sprint-ship` | `bdd-sprint-requirements` ending `ready` | the features: the order committed and frozen, the base checked, the UI tests written first, the delivery (written, mutated, validated, rehearsed on the test environment, reviewed by the feature reviewer), the snapshot, the merge | `merged` |
| `bdd-validate` | a person | runs the gates on a project's checkout | |

The other twelve workflows are parts of these; [workflows.md](.shared/docs/workflows.md) lists all
nineteen and who calls each, and the round six of their loops share (`bdd-round`). The package's own specification is
[.shared/docs/README.md](.shared/docs/README.md); the formats of the requirements, the
architecture and the tests are beside it, and [engineering.md](.shared/docs/engineering.md)
holds the conventions a writer follows. What a sprint asks is its task text
(`.shared/tasks/`).

## Install on a server

Prerequisites on the Archon host: Archon 0.18.x with a database store; the `claude` and
`codex` providers; the `forge-github` plugin with a GitHub credential; for label starts,
the GitHub source plugin observing the repositories (`ARCHON_WEBHOOK_SOURCES`) and a trigger
host (`ARCHON_TRIGGER_HOST`) for `archon serve`; Python 3 with PyYAML; `alint`; Node.js and
npm (a product that copies a source installs the pack's own Playwright and its Chromium under
`~/.cache/bdd-pack/` the first time the requirements look at it, which needs the network then).

```sh
archon plugin add killev/archon-bdd            # or killev/archon-bdd@v0.1.0
archon plugin update killev/archon-bdd         # later: every project moves with it
```

The workflows use these model aliases; define them in the server's `config.yaml`:

```yaml
aliases:
  "@bdd-writer":     { provider: claude, model: opus }
  "@bdd-lens":       { provider: claude, model: opus }
  "@bdd-fast":       { provider: claude, model: sonnet }
  "@bdd-checker":    { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-tests":   { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@bdd-mutator":    { provider: claude, model: opus }   # the mutation step's mistakes (bdd-mutate)
  # the delivery: Claude writes the code, Codex reviews it
  "@implementer":    { provider: claude, model: opus }
  "@reviewer":       { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-code":    { provider: codex, model: gpt-6.1-sol, effort: high }
  "@review-ux":      { provider: codex, model: gpt-6.1-sol, effort: high }
  "@review-verify":  { provider: codex, model: gpt-6.1-sol, effort: high }
  "@settle-threads": { provider: codex, model: gpt-6.1-sol, effort: medium }
```

Define all of them. Each workflow names its alias in a list that ends in a tier, such as
`['@bdd-checker', medium]`, so an installed pack stays portable: an alias the server does not
define falls back to that tier, as the server's `tiers:` set it, else the built-in tier of its
default provider (Claude and Codex have built-in tiers; any other default needs `tiers:`). The
fallback keeps the pack running, not its roles: without the aliases the checker may be the
writer's provider, and a misspelt alias falls back silently. `@update-pr-body`
writes the pull request's description and may stay on its tier.

The two reviewers (`bdd-review-foundation`, `bdd-review-sprint`) run on Codex at high effort:
`@review-code` judges the code (the foundation reviewer, and the feature reviewer's `break`),
`@review-ux` uses the pages in a browser (the feature reviewer's `use`), and `@review-verify`
repeats a finding before it is kept. Each falls back to `@reviewer`, then to the `large` tier.

The mutation step (`bdd-mutate`, `.shared/docs/mutation.md`) runs once in a feature sprint,
inside the delivery, after the first implementation whose tests pass: `@bdd-mutator` writes
realistic mistakes into the code (small patches in any language, styles included, and the
JavaScript or TypeScript logic ranges where the Stryker instrumenter flips conditions; the gate
installs the instrumenter apart from the project, in `~/.cache/bdd-pack/`), the gates run each
against the tests, and `@bdd-writer` strengthens a test against each mistake they let through or
declines it with its reason in `tests/mutations.md`. Nothing it finds goes to a person.

These aliases are the server's, so Archon's own bundled workflows on that server use them as
well. A run keeps the aliases it started with, and the server reads its config when it starts:
restart `archon serve` after changing them.

## Use it on a project

1. A GitHub repository with a `main` branch, registered on the server:
   `archon project add <checkout> --base-branch main`.
2. The chain's bindings for it: `archon pack bindings killev.bdd --repo github.com/<owner>/<repo>
   --host <trigger host> --run-as <user> --cwd <checkout> --out <dir> --labellers <login,...>`,
   then `archon trigger add` for each run-ended file and the label binding into the GitHub
   source plugin's config; restart `archon serve` so it observes the new label binding, and wait
   for its first pass. `--labellers` lists the GitHub logins whose label starts work; a label
   anyone else adds starts nothing.
3. Open an issue whose body is the brief and add the label `bdd-requirements`. Answer the
   questions the runs ask; nothing else needs starting. Never merge a sprint's pull request by
   hand: the next sprint starts only when its ship ends `merged`.

Check a project by hand: `archon workflow run killev/bdd:bdd-validate --cwd <checkout>`
(add `--input mode=requirements` or `--input mode=tests` for the gates before the code). Like
every run of the pack it needs the project's GitHub remote and a credential the forge plugin
accepts, though it writes nothing there.

## Versions

Releases are git tags (`v0.1.0`, …), listed in [CHANGELOG.md](CHANGELOG.md). A server runs
one version of the pack for all its projects; nothing in a project pins one.

## Licence

MIT ([LICENSE](LICENSE)). Parts of Archon's SDLC pack are included under their own MIT
licence ([LICENSE-archon](LICENSE-archon)); [ORIGIN.md](ORIGIN.md) lists them.
