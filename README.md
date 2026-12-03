# archon-bdd

An [Archon](https://github.com/coleam00/Archon) workflow pack that takes a product from a
short brief in a GitHub issue to merged, tested code, one sprint at a time: requirements
first (worked out with the product owner and the architect), then UI tests that fail
before the code exists, then the code. Every step is checked by scripts (the pack's gates)
and by a reviewer from another model provider than the one that wrote it, given the server's
model aliases (see "Roles and models" in `.shared/docs/README.md`). It names no language or
framework.

The pack is installed once on an Archon server and used by every project registered there.
A project holds only its product: `docs/` (requirements, architecture), `tests/` and its
code.

## The flow

| Workflow | Started by | Does | Ends |
|---|---|---|---|
| `bdd-requirements` | the label `bdd-requirements` on an issue holding the brief | the architecture with the architect, every feature's requirements with the product owner, all published into that issue | `ready` |
| `bdd-split` | `bdd-requirements` ending `ready`, or a sprint's `bdd-ship` ending `merged` | files only the next sprint issue (the foundation first, then one or two features) | `filed`, `complete` |
| `bdd-ship` | the `bdd-split` run that filed the sprint | requirements committed and frozen, UI tests written and reviewed, code built, reviewed and validated, merged | `merged` |
| `bdd-validate` | a person | runs the gates on a project's checkout | |

`bdd-requirements-feature` (one child run per feature) and `bdd-architecture` are parts of
`bdd-requirements`. The package's own specification is
[.shared/docs/README.md](.shared/docs/README.md); the formats of the requirements, the
architecture and the tests are beside it, and [engineering.md](.shared/docs/engineering.md)
says what done is.

## Install on a server

Prerequisites on the Archon host: Archon 0.17.x with a database store; the `claude` and
`codex` providers; the `forge-github` plugin with a GitHub credential; for label starts,
the GitHub source plugin observing the repositories (`ARCHON_WEBHOOK_SOURCES`) and a trigger
host (`ARCHON_TRIGGER_HOST`) for `archon serve`; Python 3 with PyYAML; `alint`; Node.js.

```sh
archon plugin add killev/archon-bdd            # or killev/archon-bdd@v0.1.0
archon plugin update killev/archon-bdd         # later: every project moves with it
```

The workflows use these model aliases; define them in the server's `config.yaml`:

```yaml
aliases:
  "@bdd-writer":   { provider: claude, model: opus }
  "@bdd-lens":     { provider: claude, model: opus }
  "@bdd-merger":   { provider: claude, model: sonnet }
  "@bdd-fast":     { provider: claude, model: sonnet }
  "@bdd-checker":  { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-tests": { provider: codex, model: gpt-6.1-sol, effort: medium }
  # the delivery inside bdd-ship: Claude writes the code, Codex reviews it
  "@implementer":     { provider: claude, model: opus }
  "@reviewer":        { provider: codex, model: gpt-6.1-sol, effort: high }
  "@review-seams":    { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-errors":   { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-docs":     { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-simplify": { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-route":    { provider: codex, model: gpt-6.1-sol, effort: low }
```

Define all of them. Each workflow names its alias in a list that ends in a tier, such as
`['@bdd-checker', medium]`, so an installed pack stays portable: an alias the server does not
define falls back to that tier, as the server's `tiers:` set it, else the built-in tier of its
default provider (Claude and Codex have built-in tiers; any other default needs `tiers:`). The
fallback keeps the pack running, not its roles: without the aliases the checker may be the
writer's provider, and a misspelt alias falls back silently.

The delivery inside `bdd-ship`, taken from Archon's SDLC pack, names its own aliases
(`@implementer`, `@planner`, `@reviewer`, `@review-code`, `@review-*`, …). Undefined, they fall
back to tiers too: on a server whose tiers are Claude, Claude would write the code and Claude
would review it. The block above pins the writer (`@implementer`) on Claude and puts the whole
review on Codex: `@reviewer` serves the scope, the code and ux lenses, the synthesis and the three
verifiers (the nodes the review rates `large`, at effort high); the other lenses have their own
aliases at medium; `@review-route` picks the lenses. A run keeps the aliases it started with, and
the server reads its config when it starts: restart `archon serve` after changing them.

## Use it on a project

1. A GitHub repository with a `main` branch, registered on the server:
   `archon project add <checkout> --base-branch main`.
2. The chain's bindings for it: `archon pack bindings killev.bdd --repo github.com/<owner>/<repo>
   --host <trigger host> --run-as <user> --cwd <checkout> --out <dir>`, then `archon trigger add`
   for each run-ended file and the label binding into the GitHub source plugin's config;
   restart `archon serve` so it observes the new label binding, and wait for its first pass.
3. Open an issue whose body is the brief and add the label `bdd-requirements`. Answer the
   questions the runs ask; nothing else needs starting.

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
