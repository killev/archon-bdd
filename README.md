# archon-bdd

An [Archon](https://github.com/coleam00/Archon) workflow pack that takes a product from a
short brief in a GitHub issue to merged, tested code, one sprint at a time: requirements
first (worked out with the product owner and the architect), then UI tests that fail
before the code exists, then the code. Every step is checked by scripts (the pack's gates).
The requirements, the architecture, the tests and the code are also checked by a reviewer from
another model provider than the one that wrote them, given the server's model aliases (see "Roles
and models" in `.shared/docs/README.md`); a change made from the owner's answer during the build,
and the merge of a ticket's deltas into `docs/`, are checked by the gates only. It names no
language or framework.

The pack is installed once on an Archon server and used by every project registered there.
A project holds only its product: `docs/` (requirements, architecture), `tests/` and its
code.

## The flow

| Workflow | Started by | Does | Ends |
|---|---|---|---|
| `bdd-requirements` | the label `bdd-requirements` on an issue holding the brief | once per product, short: learns what the brief points to and splits the product into features (and the rules every feature holds) with the product owner, published into that issue | `ready` |
| `bdd-split` | `bdd-requirements` ending `ready`, or a sprint's `bdd-sprint-ship` or `bdd-foundation-ship` ending `merged` | the router: files only the next sprint issue (first the foundation, a sprint with no feature; then up to three features a sprint, the first being the first page a visitor sees working, built on it) | `filed`, `complete` |
| `bdd-sprint-requirements` | the `bdd-split` run that filed the sprint | the architecture this sprint needs with the architect, then its features' requirements with the product owner (none for the foundation), published into the sprint issue | `ready` (a coding sprint), `foundation` |
| `bdd-sprint-ship` | the `bdd-sprint-requirements` run of a coding sprint (`ready`) | requirements committed and frozen, UI tests written and reviewed, code built, mutated (the tests strengthened against what they missed), reviewed and validated, merged | `merged` |
| `bdd-foundation-ship` | the `bdd-sprint-requirements` run of the foundation (`foundation`) | the foundation's build: the architecture committed first, the running skeleton written by an author loop checked by the launch check and rehearsed on the test environment, the delivery's review and validation, the deploy files sealed, the snapshot, the merge | `merged` |
| `bdd-validate` | a person | runs the gates on a project's checkout | |

`bdd-interview-feature` (one child run per feature) and `bdd-interview-architecture` are parts of
`bdd-sprint-requirements`. The package's own specification is
[.shared/docs/README.md](.shared/docs/README.md); the formats of the requirements, the
architecture and the tests are beside it, and [engineering.md](.shared/docs/engineering.md)
says what done is.

## Install on a server

Prerequisites on the Archon host: Archon 0.17.x with a database store; the `claude` and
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
  "@bdd-writer":   { provider: claude, model: opus }
  "@bdd-lens":     { provider: claude, model: opus }
  "@bdd-merger":   { provider: claude, model: sonnet }
  "@bdd-fast":     { provider: claude, model: sonnet }
  "@bdd-checker":  { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-tests": { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@bdd-mutator":  { provider: claude, model: opus }   # the mutation step's mistakes (bdd-mutate)
  # the delivery inside bdd-sprint-ship: Claude writes the code, Codex checks it
  "@implementer":     { provider: claude, model: opus }
  "@reviewer":        { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-code":     { provider: codex, model: gpt-6.1-sol, effort: high }
  "@review-ux":       { provider: codex, model: gpt-6.1-sol, effort: high }
  "@review-verify":   { provider: codex, model: gpt-6.1-sol, effort: high }
  "@review-seams":    { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-errors":   { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-docs":     { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-simplify": { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@review-route":    { provider: codex, model: gpt-6.1-sol, effort: low }
  "@settle-threads":  { provider: codex, model: gpt-6.1-sol, effort: medium }
  "@ci":              { provider: codex, model: gpt-6.1-sol, effort: medium }
```

Define all of them. Each workflow names its alias in a list that ends in a tier, such as
`['@bdd-checker', medium]`, so an installed pack stays portable: an alias the server does not
define falls back to that tier, as the server's `tiers:` set it, else the built-in tier of its
default provider (Claude and Codex have built-in tiers; any other default needs `tiers:`). The
fallback keeps the pack running, not its roles: without the aliases the checker may be the
writer's provider, and a misspelt alias falls back silently.

The delivery inside `bdd-sprint-ship`, taken from Archon's SDLC pack, names its own aliases
(`@implementer`, `@planner`, `@reviewer`, `@review-code`, `@review-*`, …). Undefined, they fall
back to tiers too: on a server whose tiers are Claude, Claude would write the code and Claude
would check it. The block above pins the writer (`@implementer`) on Claude and puts every node that
judges its work on Codex, at the effort the review rates it: the code and ux lenses and the three
verifiers high (`large` in the workflow); the scope, the synthesis (`@reviewer`) and the other
lenses medium; the lens router low; `settle-threads` (judges the writer's answers to review
threads) and `ci` (judges a red check) medium. With two providers the verifiers are Codex too: they
re-check Codex's findings, since a Claude verifier could clear a blocker in Claude's own code.

The mutation step (`bdd-mutate`, `.shared/docs/mutation.md`) runs once in a sprint, inside the
delivery, after the first implementation whose tests pass: `@bdd-mutator` writes realistic
mistakes into the code (small patches in any language, styles included, and the JavaScript or
TypeScript logic ranges where the Stryker instrumenter flips conditions; the gate installs the
instrumenter apart from the project, in `~/.cache/bdd-pack/`), the gates run each against the
tests (logic mutants switched at run time in the app's Node processes and in the browser, a
mutant whose own tests never run its mutated code counted as not reached), and `@bdd-writer`
strengthens a test against each mistake they let through or declines it with its reason in
`tests/mutations.md`. Nothing it finds goes to a person. A stage that cannot run, a run that
judged none of the mutants written, or a failed test writer stops the delivery before its pull request step,
with nothing committed; `archon workflow resume` runs the round, and the step, again.

These aliases are the server's, so Archon's own bundled workflows on that server (`archon-review`,
…) use them as well. A run keeps the aliases it started with, and the server reads its config when
it starts: restart `archon serve` after changing them.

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
