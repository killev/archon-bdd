# Changelog

## Unreleased

- **The product decides; the pack checks it against what it declares (rc.24 S1).** The owner's
  principle: https, like any protocol, belongs to the product, and however the product is
  described is how it is done. The pack orchestrates and checks; it holds no product decision.
  `app.yaml`'s deploy block gains `address: {scheme: http|https, host}`, the scheme and the host
  every address its commands print must have (a host with a leading dot is a suffix); a
  foundation's form requires it. `product.address` and `launch.py remote` compare the lower-cased
  scheme and host with the declaration, and the failing line names the declared form. A product
  sealed before rc.24 declares none and reads as rc.23 did: https on any host, and in `launch.py
  remote` also http on 127.0.0.1 or localhost. A snapshot reuses a recorded deployment only while
  its address has the declared form, since the seed key goes to it. The fakes' switch on
  `$BDD_DEPLOY_ENV` no longer widens what an address may be. **The credential is optional:** with
  `credentials: []` the command reads no credential file and needs none, and its output is
  still redacted of the seed key; what the snapshot records is still scrubbed with the file's
  values when one is on the machine.
- **Two deploy gates and two pack rules leave (rc.24 S1).** The offline gate (`launch.py
  deploy-offline`, rc.23) and the word gate (`launch.py deploy-words`, rc.20) are deleted with
  their usage, `validate.sh`'s lines, `settings.yaml`'s `offline_seconds` and `run.py`'s offline
  argument; the rule that exit 2 means nothing in the files can mend it stays, and so does
  `round.py`'s decision after two failed rehearsals. "Deletes nothing / only its own resources"
  leaves the format, the task texts, `safety.md` and the reviews: it was the owner's instruction
  to the operator, and a shared account is protected by the one who runs the pack, outside it.
  "The build runs on the provider, never on this computer" leaves the format, the standards' D7
  and `settings.yaml`: where the product is built and deployed is the system lens's question and
  the architecture's decision, and the reviewer holds a deploy script to it.
- **Relics and words (rc.24 S2).** The launch check no longer wants `restart: unless-stopped` on
  every service, and the standards' D2 no longer says Docker starts at login. A foundation's form
  no longer wants every service but the web one named in some probe's `needs`, and the format's
  sample has no admin probe; a probe that names `needs` is still proved by stopping that service.
  The texts say only what the gates hold: each command is a script inside the repository (not
  under `ops/`), the seed endpoint is fixed only when `deploy.seed` is declared, and a deploy
  script uses the tools the decisions name and installs nothing on the machine.
- **The standards are asked (rc.24 S3).** The pack's silent standards end: a foundation's
  architecture interview asks fifteen base questions first (T2, T3, T4, T8, T9, C1 to C5, S1, D1,
  D3, D7, D8; `.shared/docs/architecture-base.yaml`), each with the pack's default, which the
  architect takes in one word (`all: standard` takes them all). `architecture-standards.md` is two
  lists: "Asked", and "The pack's contract" (T1, T5, T6, T7, D2, D4, D5, D6), which is checked,
  not asked, and not written as decisions. When the catalogue holds the base questions,
  `architecture.py` admits a `by: standard` decision only for questions the architect left to
  their default in the log (the last `Qn:` line counts, so a `rest:` or `all:` does not take back
  an answer in words; `all: standard` covers only the sprints its round asked), and a base question
  leaves through `no-decision.yaml` only after the architect's `Qn: none`. A catalogue with no base
  question, as in every product founded before rc.24, is read as before. The lenses no longer say
  "never ask it". Three decisions get a form: `code.yaml` may say `lint: none`; `tests.yaml` may
  give `standard_checks: {sizes: [...]}` or `none` (without it, the pack's eight sizes); the launch
  check reads the web port wherever it is bound and refuses only a fixed host port, since which
  services publish and on which address is the product's (D3). D1's question says that this
  release starts a foundation only as Docker Compose services. A lint rule holds T9's default to
  `settings.yaml`'s `standard_sizes`.
- **The deploy contract without a provider's shape (rc.24 S4).** `promote` is optional: without
  it the test environment has one address, which `provision` prints and each `deploy` replaces and
  prints again; the cutover then runs no command, checks the revision and the probes at the
  attempt's own address, and a cutover that finds it serving something else ends the attempt, so
  a resume deploys again. `deploy.files` may be empty. `app.timeouts` and `deploy.timeouts` give a
  command its own limit in seconds, at most the pack's ceiling, which stays the limit when none is
  given. `deploy.address`'s `host` may be a list of hosts. A product with `promote` may give, in
  place of `host`, `permanent` (the host of the address `provision` and `promote` print) and
  `deployments` (the host of the address `deploy` prints), each one host or a list, each checked
  against the command that prints it.
- **Docs and a lint rule (rc.24 S5).** `README.md` says the scope in its first paragraph: a web
  application, with nothing else fixed but what the architecture declares, the pack's contract and,
  until they move, Docker Compose for the local run and one test runner. `.shared/docs/README.md`
  names the base questions, `lint: none`, `standard_checks` and the optional `promote`;
  `safety.md` says the credential file stays in the container's home volume once copied there.
  `fakes/lint-pack.py` keeps the removed rules' sentences ("deletes nothing", "on the provider",
  "unless-stopped", "never ask it", "written without asking") out of `.shared/` and the `bdd-*/`
  folders, across line breaks too; `fakes/lint` proves it finds each of them.

- **One round for every loop (rc.23).** Six places wrote the same loop of a writer and its reviewer
  out by hand (the product, architecture and feature interviews, the feature interview's source
  loop, `bdd-tests`, `bdd-deliver`). Each is now a `loop_group` whose only node includes `bdd-round`
  (22 nodes) with the place's parameters, and every step of it is a command of
  `.shared/gates/round.py` (`pick`, `after`, `gate`, `commit`, `decide`). One iteration is one
  writer turn: `author`, `amend` (an answer), `tests` (in the delivery, the tests an answer
  invalidated) or `none`, chosen from state (the answer logs, git, `$ARTIFACTS_DIR/round/<place>/`)
  and never from the iteration's number, and marked `turn: <run> <place> <kind><k>`, so a turn
  recorded before a stop is not written again on a resume. `after` holds every turn to its
  write-set: an answer log or a catalogue the writer changed is put back, any other path outside the
  set stops the run with nothing of the turn recorded. A writer that committed by itself has its
  commits taken back into the checkout first, so a turn's only commit is the pack's, also in a machine
  failure's second attempt (a marker of its own, `… author<k> again<r>`); the marker is read as a whole
  line of a commit's message. The place's
  gate table runs before the record; the person is asked last, every question at once. The policies
  are rc.22's, moved (`tests_round.py`'s for the tests, `round.ts`'s for the delivery). The prompts
  move word for word into `bdd-round/texts/<place>.<what>.md`, with the texts the plan names added;
  `fakes/round` runs every place's cells and proves the move against rc.22's rendered prompts. The
  round was built first on a model-free stand in the workshop, whose cases the pack's block now
  runs.
- **An answer is a turn of its own (rc.23).** In the tests and the delivery an answer is applied
  on `apply`, held to the requirements of the features it is about, checked (`amend.py`, and only
  the ids asked about changed, or new ones), written into the order again, saved into the sprint
  ticket and committed with `bdd-round-amendment: <key>` before the next author turn. Its writer no
  longer touches `tests/`: in the delivery a `tests` turn rewrites the tests the answer
  invalidated, committed as `tests: the answer's tests, round <n>`. An answer the writer cannot
  apply is said in `blocked` and asked again with the reason; a second `blocked` stops. Every round
  of the tests and of the delivery is committed and pushed (`tests: round <n>`, `code: round <n>`)
  whatever its gates said.
- **The delivery's questions (rc.23).** A conflict that names only the task text or the format
  stops with what to change; any other is asked of the owner of its other ids (B1). A conflict
  asked and answered is asked once more only when the answer changed its text, else it is a
  technical stop (E59: the stand asked the same conflict four times). The same rehearsal command
  failing for the script's reason in two author turns running is one technical stop, after which a
  resume runs the rehearsal with no writer (E56: a provider that was down was blamed on the code
  writer). The code writer is held to everything but `docs/` and the sealed files the order does
  not unseal.
- **An answer about the product, given in a feature's interview (rc.23, E46).** The writer names
  it in the reply's `upward` with the owner's words; a script holds the quote to the log and writes
  `docs/requirements/<feature>.upward.json`; the sprint's publish carries it to the product ticket
  (`plan/upward.yaml`, a round of the product owner's log); `bdd-split` files no sprint while an
  entry is open, and `bdd-requirements` with `redo=features` settles it (`.shared/gates/upward.py`).
- **The gates (rc.23).** A sealed file stays sealed also once the architecture no longer names
  it, and a feature sprint changes one only through an `unseal` entry (D1, `frozen.py held`). The
  tests rounds' validation runs the product's lint command (A1). `validate.sh` ends with one line
  per gate (`== gates`), which survives a cut of its output and heads what the next writer and
  the reviewer are given (A2). The tests writer may run `validate.sh tests --only <files>` while it
  works; the pack's own run is whole. `launch.py deploy-offline` runs each deploy script with no
  network and requires exit 2 (E56), and says `NOT CHECKED` where the machine cannot make a
  network namespace. A part's text is given whole (C1).
- **Texts (rc.23).** A place or a size that depends on a text holds only with that text on the
  page, and a rule holds of the product as a commit has it (C1, C4, requirements format); the
  architecture lenses' default says what is used and rules a platform's way out only where the
  brief does (C3); the product's writer lists the work outside the sprints in its reply, and the
  owner approves with the one word `approve`; an example the tests' writer cannot check as written
  is listed in `unchecked` and asked of the owner at once (A4); the tests format says how a check
  read from pixels compares, that a platform's own screen is met by what the example states, and
  that a resting value is read once the part rests; the feature reviewer asks whether a rule rests
  on work nobody builds.
- **No watching tool for the writers (rc.23, A3).** The seven writer nodes (the round's `write`
  and `apply`, `bdd-implement`'s `turn`, `bdd-requirements`' and the feature interview's `learn`,
  `bdd-mutate`'s `write_mutants` and `harden`) declare `denied_tools: [Monitor]`, and
  `fakes/lint-pack.py` holds it. In snf-site-5 a writer waited 21 minutes on a monitor that could
  not see its command end; without the tool a command past the ten-minute cap goes to the
  background and its end wakes the writer.
- **What the round replaced leaves (rc.23).** `bdd-deliver/scripts/round.ts`, `start.ts`,
  `brief.ts`, `writer.ts`; `.shared/gates/tests_round.py`, `contract.py`;
  `.shared/scripts/amend-record.ts`, `amend-save.ts` (its body is in `bdd-round/scripts/round-save.ts`).
  `settle-threads.md`, `threads.ts` and `ready.ts` moved to `bdd-round/`; `bdd-tests`'
  `commit_tests` is `result`.

- **The architect decides the lint, the foundation writes its files (rc.22).** Replaces rc.21's
  stop-gap below. The architecture says in words (standard C1) which linter and formatter, which
  rule sets, that a warning fails and what is excluded, and names the configuration files in
  `code.yaml`'s `lint.config`, ignore files among them; it writes none of them. The foundation's
  delivery writes them with the code they check, runs `lint.install` and `lint.command` on the
  whole skeleton until the command exits 0, and lists in the ignores what the decisions exclude
  and the files the pack writes (`docs/`, `.alint.yml`, `tests/changes.md`,
  `tests/mutations.md`), no longer the configuration files themselves. `lint.command` calls the
  linter and the formatter themselves, not a script the package file defines. The foundation's
  reviewer holds the files to the decisions: a line that switches off or lowers a rule of a named
  set, changes a default no decision changes, or excludes what no decision excludes is a finding.
  The seal freezes them with the lifecycle and deploy scripts (`frozen.py unsealed` now lists
  `lint.config`; the architecture's commit records them no more), and a feature sprint changes
  one only through `interview/unseal.yaml`. `architecture.py --interview`, run by the
  architecture interview, refuses a `lint.config` file written or changed there (anything git shows
  against HEAD: staged, unstaged or untracked, renames included); `lint.config` may name no path
  the pack writes (`docs/`, `code.yaml` itself among them, `.alint.yml`, `tests/changes.md`,
  `tests/mutations.md`), or the architecture's record would leave it out; a foundation's
  amendment checks the form only (`--form-only`). Products past their foundation keep their
  record and need no migration. snf-site-5 (rc.20) stopped because the architect wrote
  `eslint.config.mjs` without being allowed to run the formatter, and the file was frozen before
  the one who could run it saw it. Not closed here (queued): a feature sprint can still change a
  sealed file, a lint file among them, outside the architecture interview without `unseal.yaml`,
  as before rc.22.
- **The lint configuration is out of its own formatter's reach (rc.21).** Standard C1 and the
  architecture writer's step 4 list the linter's and the formatter's configuration files in the
  ignore files too: they are frozen with the architecture, written without running the formatter,
  and a foundation (snf-site-5 on rc.20) stopped because its frozen `eslint.config.mjs` failed
  `prettier --check` with no allowed way to fix it.
- **The product deploys itself (rc.20).** How to commit is the pack's; how to deploy is the
  product's. `app.yaml`'s `deploy` block names three commands the foundation writes and seals
  (`provision`, `deploy`, `promote`, each a script under `ops/`), the names of the credential's
  variables (`credentials`), and what the pack checks (`seed`, `probes`, `files`). `provider`,
  `project`, `resources`, `secret_names` and `build` leave; an old block is refused with one
  message (`killev/bdd-v4-*` are retired, no migration). In run `a38efd25` (snf-site-4, rc.19) the
  pack's own Vercel code met a Blob store, which is no Marketplace integration's store, and stopped
  at the foundation ship's provision with no step the owner could take.

- **The pack runs the scripts and checks the result (rc.20).** `.shared/deploy/product.py`
  replaces `vercel.py`: it runs a command in a clean copy of the commit with the variables
  `deploy.credentials` names set for that process alone, gives it `$BDD_STATE_DIR` (the product's
  own folder outside the repository, where the scripts record what they created), and decides
  the class: a missing credential `token` and an exit 2 `provider` stop; any other failure, a
  deadline passed or no address on the last line is `script`, the writer's to repair with the
  output's end. The pack keeps its own checks: the revision, the seed, the probes, and a `deploy`
  that moved the permanent address. Every round's rehearsal runs `provision` and `deploy`, and a
  foundation's also `promote`; a sealed `provision` or `promote` of the base that fails is a stop.
  The snapshot's `provision`, `remote` and `cutover` run the same scripts. Everything they print is
  redacted.

- **Only the product's own resources (rc.20).** The provider's account holds other people's
  projects: the format and the foundation's task text say a script creates and updates only what
  its record holds, deletes nothing and exits 2 on a name someone else holds. The reviewer reads
  the scripts against that; a word gate (`launch.py deploy-words`, in `validate.sh foundation`,
  and in `all` when the order unseals a deploy script) refuses `delete`, `remove`, `destroy`,
  `purge`, `prune` and `rm` in them and what they source.

- **The provider code leaves (rc.20).** `vercel.py`, `ship_provision.py`, `deploy-note.ts`,
  `launch.py deploy-delta`, both ships' `provision` and `deploy_note` steps and
  `docs/pack/deploy.json` as a written record; `launch.py remote` takes `--url`. An older product's
  `docs/pack/deploy.json` stays a frozen file nobody reads. A lint rule keeps every provider's
  name out of the pack but this file and ORIGIN.md. The fakes' stand-in provider serves
  deployments only and is reached through a fake product's own scripts.

- **context7 for every writer (rc.20).** The eight writer nodes (every node with the git sentence
  but the two `apply` nodes and the feature interview's `source_fix`, which apply a settled
  result) declare `mcp: { path: /etc/bdd/mcp/context7.json, optional: true }`
  and say, by role, when to look up the documentation: the requirements writers what the platform
  already provides or cannot do, the architecture writer versions and resource kinds, the code
  and test writers how a call or flag behaves at the pinned version. Each ends with what to do
  without the tools: go on and say what was assumed. `bdd-implement`'s `implement` becomes a
  `loop_group` with one body node, `turn`, since Archon loads no MCP servers on a `loop:` node,
  and a `result` node collects its output for `returns`. A lint rule holds the sentences, the
  roles and the declarations. The workshop image installs the server; removing the config file
  turns it off.

- **The tests are committed after every round (rc.19).** `bdd-tests` gains `commit_round` in place
  of `snapshot_round`: after the gates it commits `tests/` as "tests: round <n>" and pushes, or
  only pushes when nothing changed, so a resumed round adds no second commit. The review reads
  `git diff` between the rounds' commits. `commit_tests` commits nothing; it checks the last
  round was done. In S18-1 the test writer removed the placeholder's test with `git rm`, and only
  because the owner answered, the amendment's commit met that staged deletion and stopped the
  run; now every round leaves a clean checkout, with or without an answer.

- **The test writer's contract (rc.19).** `contract.py` runs before and after the writer:
  before, nothing outside `tests/` differs from HEAD; after, still nothing outside `tests/`, and
  the writer changed `tests/` or answered every open finding (or the round follows an answer).
  Every writer's prompt says it does not stage, commit, stash or push and deletes with `rm`;
  reading git is fine.

- **The code writer no longer commits (rc.19).** `bdd-deliver`'s `commit_round` replaces
  `published`: after the writer, the pack stages everything but `.archon/` and commits and
  pushes it. `archon-implement` is renamed `bdd-implement`, and its command text says the pack
  commits; merges are started with `--no-commit` and left for the pack.

- **The architecture names what a test setup writes (rc.19).** `tests.yaml` gains a `state`
  block: every table and column a test's setup writes, fixed before the tests are written.
  `architecture.py` checks its form. In S18-1 the architecture named the history table but not
  its columns, and the test writer guessed them from the schema and the page for three rounds.

- **A resumed tests round no longer applies the answer twice (rc.19).** The amendment's commit
  wrote `bdd-amendment:` where the record looks for `bdd-tests-amendment:`.


- **The pack's own records live under `docs/pack/` (rc.18, A).** `frozen.json`, `foundation.json`
  and `deploy.json` are written only by the pack's scripts; they moved from `docs/` to
  `docs/pack/`. The history rule (`tests.py kind()`) no longer counts `docs/pack/` as
  requirements, except the files the frozen set names, so the ship's own `seal` commit after the
  code passes: in S17-2 the first feature sprint that unsealed `ops/` scripts stopped at the merge
  on exactly that. `frozen.py check` still fails a hand edit of the record. `sprint.py` refuses a
  product whose records are at the old paths instead of filing a second foundation. Every gate,
  deploy script, workflow and text names the new paths.
  To continue an rc.17 product: `git mv` its `docs/frozen.json`, `docs/foundation.json` and
  `docs/deploy.json` into `docs/pack/`, run `frozen.py record`, commit and push.

- **An answer during delivery that changes no text passes the history (rc.18, B).** `amend.py`
  wrote an amendment commit with no `requirements:` line in `tests/changes.md`, so every later
  history check failed.

- **A transient forge failure is tried again (rc.18, C).** One wrapper, `.shared/forge.ts`, that
  every pack script but the ticket and label helpers imports: up to three attempts, after 30 s and 60 s, for `unavailable`,
  `timeout` or a status of 500 and above, never a 4xx. Reads and marker-keyed writes are
  repeated; `pr.create` and a thread reply are read back first after an unknown outcome;
  `pr.merge` is never repeated. A lint rule keeps new call sites inside the wrapper. In S17-2 a
  504 on the review report's `comment.upsert` failed the run though the comment had been written.

- **The sprint reviewer no longer tries a browser without JavaScript (rc.18, D).** Its first
  principle named it among the things to try; with JavaScript on as the norm, it cost two rounds
  in S17-2 for a requirement the owner never set.

- **`bdd-mutate` is an entry point (rc.18, E).** It can be run by hand on a product, as the
  mutation replays need; `bdd-deliver` still includes it in a coding sprint.


- **The tests lens may ask how a test sets up its state (rc.17, Q).** In T12c the tests lens of
  the architecture interview was told never to ask about state between examples, while T1 needs
  a way named; it asked anyway and proposed the app's own presses, which cannot empty data that
  is only ever added to. The lens now says every test setting up its own state is the standard,
  and that the way is asked once, when the sprint adds data a test can change and `tests.yaml`
  names none; its default keeps every clause of T1 for every state a `given` can name. No
  mechanism is named.

- **The snapshot only deploys; no kept copy, no deploy repair (rc.17, K and L4).** The local
  kept copy is removed: `live.py` is deleted, the reservation moved into `snapshot.py`, the
  snapshot's `local` step, its state keys and Tailscale mentions are gone; running the merged
  product locally is the operator's job. The snapshot's attempts loop and its repairer
  (`repair`, `scope`, `review`, `commit`) are removed: the files it deploys passed the same
  deploy in the delivery's last round, so a failure there is the provider's or does not repeat.
  It is now target → reserve → provision → begin → remote → cutover → evidence → publish →
  report; a failed deploy stops the run, and a resume opens the next attempt (a new deployment,
  at most three in a run); `begin` runs again on every resume. A deploy file a feature sprint
  must change is one question to a person. The snapshot fake is rewritten once for both.

- **A late failure is a round's failure (rc.17, L1 to L3).** Every delivery round with a deploy
  target rehearses on the test environment after its gates pass, a feature sprint's as a
  foundation's (`deliver_check.py` → `author_check.py --mode`), so a build, deploy or check that
  fails in the code goes back to the writer in the next round instead of stopping the run.
  Only what a change of code can mend goes to the writer: 400 and 422 are `script`, any other
  4xx `config`; a deployment that ends CANCELED, or stays queued past the limit, is `provider`;
  one still building at the limit stays `build`. The writer gets the whole error: the build log
  up to 10000 characters with its `errorCode`, the rehearsal's reason up to 12000 into
  `validation.txt`. A canceled deployment is not reused when the same files are deployed again.

- **The foundation has a placeholder page and its one test (rc.17, F).** The foundation makes a
  page of its own at the home address that says "Coming soon", one UI test on it, and the whole
  tests folder (runner, configuration, dependencies), so the product holds tests from the
  foundation on. `foundation_history.py` allows `tests/`; `tests.py static --foundation` requires
  at least one test and accepts one without an example; `validate.sh foundation` runs it and
  `final`. The first feature is the page at `/`; the first feature sprint's tests remove the
  placeholder's test and its code replaces the page; `launch.py local --no-placeholder`, in a
  feature sprint's full validation, fails while `/` still says "Coming soon". The foundation's
  writer and reviewer are given the tests format. Texts: `foundation.md`, `tests-format.md` ("The
  foundation's test"), D5, the foundation principles, `engineering.md`, `coding.md`, the split's
  principle 2, `bdd-tests`.

- **The runner's output stays out of the checkout (rc.17, P).** The gates' runs of the tests
  (`tests.py`, `serve.py test`) pass `--output` into a folder of their own, so a formatter never
  meets `tests/test-results/`. The tests format asks for the repository's root `.gitignore` for a
  run by hand; an ignore file inside `tests/` is not read by every tool.

- **The launch check builds from the files a commit would hold (rc.17, G).** Stage 4 passed every
  gate and then could not be built from a clean commit, because the build read `tests/` and its
  modules existed only in the working checkout. `projects.export_tree` copies the tree a commit
  made now would hold (tracked and new files, nothing ignored) through a temporary index, and
  copies A and B are built there. A failed build keeps its last 8000 characters, not 600.

- **A mutant whose test fails is killed (rc.17, M).** Each mutant runs with `--max-failures=1`,
  and Playwright then reports that it stopped early among the run's own errors; the mutation step
  read that as a broken run, so in stage 4 22 of 25 caught mutants were "not judged". The notice
  is dropped when a test failed; a first failure on the harness still runs again without the
  flag.

- **The texts say what the tests are given (rc.16).** Fable's check of rc.15
  (`rc15-prompt-check.md` section 5, F1 to F3); texts only, no gate change. F1:
  `tests-format.md` Layout says that, run against the work's own copy, `tests/run.sh` and its
  tests are also given that copy's own values (`NAME`, `COMPOSE_PROJECT_NAME`, `COMPOSE_FILE`,
  `BDD_COMPOSE_OVERRIDE`; an older product `PORT`, `NAME`, `COMPOSE_PROJECT_NAME`) and the same
  Docker endpoint, and that a listing (`--list`) and a run against the reference get `BASE_URL`
  alone; `architecture-format.md` points to it ("`tests/run.sh` is given the copy's values for
  that"). F2: T1 adds that the way a test sets its state up works on the foundation the sprint
  starts from (the tests are written before the code and fail first on a check, never in their
  setup). F3: "That is the gates' own: no test relies on it" becomes "That run is the gates' own:
  no test relies on its having happened", so it cannot be read as forbidding a test the command.

- **The tests are given the copy under test (rc.15).** Every UI test must set up the data it
  needs itself, so that it passes alone and in any order; test order is never a rule. The pack
  builds no way to do it; it only stops preventing it: the gates started `tests/run.sh` with
  `BASE_URL` alone, so a test could not reach the copy it runs against. Now `tests/run.sh` also
  gets the copy's own values, as its commands in `app.yaml` get them (`serve.App.test_values`:
  `NAME`, `COMPOSE_PROJECT_NAME`, `COMPOSE_FILE`, `BDD_COMPOSE_OVERRIDE` for a Compose project;
  `PORT`, `NAME`, `COMPOSE_PROJECT_NAME` otherwise; never the mutation step's switch), wherever
  the gates run the tests against a copy: `test.sh` (`serve.py test`), `tests.py red` and
  `final` (behind the proxy too), and every run of `mutate.py` (`run_tests`, `baseline`, through
  the proxy). A listing, the reference and a blank page get none. The gates keep their own
  `reset` before each run. `tests-format.md`: what the runner writes (`tests/test-results/`, a
  report folder) is listed in `.gitignore` by the commit that adds `tests/run.sh`. Fakes:
  `lifecycle` checks the runner sees no copy without an app, the copy's values with one, and
  never the caller's switch; `coding`'s runner sets up its data through the app's reset before
  each test (two resets per run, on the gates' project) and a test whose own setup fails fails
  on its own code; `mutate-docker`'s runner does it with real Docker through the proxy, its
  `ops/reset.sh` a real `docker compose … exec -T web true`, verdicts unchanged.
  The texts (Fable's wording, `test-state-wording.md`; none names a mechanism):
  `tests-format.md` "Each test" gains "It sets up the state it starts from" (before it acts,
  the test puts the data into its example's `given`; set up before, never tidied after; tests on
  data all share run with no other beside them), and a new section "Signs that a test depends on
  another" (eight signs), read by the writer and both reviewers. T1 is rewritten (each test sets
  up its `given` and relies on nothing else; the decision names how, a way that reaches all data,
  is fast, restarts no service and is not on the deployment); T5 counts what each test does to
  set up its state; T6's `write` loses "run alone". `architecture-format.md`: the gates' own
  `reset` is theirs, no test relies on it; `reset`'s comment says "back to the seeded state".
  `bdd-tests`: the reviewer's question 4 (can a test depend on another, on their order or on what
  a run left behind), its decline rule and "Not a finding"; the writer's prompt no longer says
  the data is reset for it. `principles/sprint.md` principle 4: the sprint reviewer looks for the
  same signs and may show one by running a test alone, twice, or after the one it leans on.

- **No Tailscale (rc.14).** The pack runs only in the bdd Archon container, which has no
  `tailscale`, and what people look at is the product's test address on Vercel; stage 4's base
  check failed at "A: through this machine's Tailscale address: tailscale is not installed". The
  pack no longer maps or checks anything through Tailscale; a kept copy answers on `127.0.0.1`
  only, and opening one from another device is the operator's job, by hand, outside the pack.
  Gone: `settings.yaml`'s `launch.tailscale` and `deploy.tailscale`; the launch check's Tailscale
  step and `--no-tailscale` (`launch.py local`, `launch.py base`); `projects.Tailscale`, the
  `tailscale` field of a gate's record and the janitor's ending of its session; the kept copy's
  mapping (`live.py`'s `switch_tailscale`, `tailscale.log`), the `tailscale` field of the
  product's `state.json`, of the cutover's output (`bdd-snapshot.yaml`) and of the evidence; the
  snapshot comment names the kept copy by its `127.0.0.1` address. A `state.json` written before
  keeps its old `tailscale` record unread; a session it names that still runs is the operator's
  to end. Docs: D3 (`architecture-standards.md`), `architecture-format.md`, `safety.md`,
  `README.md`. Fakes: `fakes/lib/tailscale-shim.py` deleted; `launch` loses its foreign-mapping
  case (17) and checks that no step goes through Tailscale, as `coding`'s base check does;
  `snapshot` checks that the state and the evidence hold nothing of Tailscale; `launch-docker`
  always runs without it. Still 19 fakes.

- **An answer may be `Qn: none` (rc.12).** T12 turned every interview default into a frozen
  rule or decision and a review id (42 rules, 40 review ids for a two-page counter). The feature
  and architecture interviews now offer `Qn: none` in their asks. In a feature, an answer that
  adds nothing (`Qn: none`, nothing is added or it is not part of the feature, or the browser's
  or the framework's own default is kept) says so in `no_rule` and makes no rule
  (`requirements-format.md`; the gate already allowed it). In the architecture, `Qn: none` goes to
  `interview/no-decision.yaml` with the architect's words and makes no decision
  (`architecture-format.md`; the writer's "what the architect answered is always a decision" and
  the review's principle 4 make room for it). No gate changed.

- **The protections are removed (rc.11).** The pack runs only in the bdd Archon container (the
  workshop's `docker/archon`, through `docker compose`), and that is the answer to the loss of
  7 December; walls inside it only got in the way. Gone: the macOS `sandbox-exec` profile and
  everything that fed it (own `HOME` and `TMPDIR`, per-product caches, private Docker config,
  the `.git` protection, `--write`, `--caches`, `--docker`), the container flag, the scan of bash
  scripts for variables they are not given and the refusals of `-c`, `env`, other shells and a
  script outside the checkout, the credential-name refusal, the guarded deleter (allocation
  records, adoption, descriptor walks, quarantine; `.shared/safe.ts`), the lint's delete rules,
  the deploy-token file's link, owner and mode checks and the refusal of a run with
  `VERCEL_TOKEN` in its environment, the file-by-file export of the kept copy and `state.py`'s
  folder checks. Fakes: `confine` and `safety` deleted (its old-command-string cases moved to
  `lifecycle`), `fakes/run` keeps only its disposable root and gains `--all`; 19 fakes.
  Kept, because they are function: argument lists and the command format, `bash -euo pipefail`,
  the short environment (now with the real `HOME` and `TMPDIR`; it keeps Archon's `PORT` and
  `HOST` out of a product), process groups and deadlines, Compose project names with their
  records, removal by exact label and the janitor, the kept copy, the frozen record's link checks,
  the lint's strict-bash and no-retry rules, and the token as a file sent only in a header, no
  redirect followed, everything printed redacted. `run.py` and `fakes/run` stop on a system that
  is not Linux. `.shared/docs/safety.md` is now "how the pack runs product code".

- **v4: the chain forks at the split, and each kind of sprint has its own requirements, ship and
  reviewer.** Needs Archon 0.18 (`compatibility >=0.18.0 <0.19.0`). Eighteen workflows, each in
  the folder of its name (`.shared/docs/workflows.md`).
  - `bdd-split` ends `foundation`, `sprint` or `complete`; `bdd-foundation-requirements` and
    `bdd-sprint-requirements` (the same steps) end by writing the **sprint order**
    (`docs/order.yaml`, `.shared/gates/order.py`): the files the sprint adds or changes, whole
    with their hashes, the ids held by review and by a person after deployment (only this
    sprint's), the validation mode, and the sealed files the sprint's data needs changed
    (`unseal`). `final_check`, `scopes` and `todo` are gone.
  - Three interviews of one shape (write → check → review → ask, the answer recorded and saved
    first): `bdd-interview-product` (new, from `bdd-requirements`' inline loop),
    `bdd-interview-architecture` (renamed from `bdd-architecture`; `subject: skeleton |
    additions`; its gate merged into the loop; its review judges only this sprint's decisions;
    `verify.operator`), `bdd-interview-feature` (renamed from `bdd-requirements-feature`; its
    gate merged). A review's finding for a person goes to that person in the round's one ask.
  - A task text per kind (`.shared/tasks/foundation.md`, `coding.md`), given word for word to the
    writer and the reviewer; `engineering.md` holds only conventions.
  - Two reviewers (`bdd-review-foundation`, `bdd-review-sprint`) with their own principles
    (`.shared/principles/`): pin → review (the foundation reviewer runs the skeleton,
    `.shared/gates/skeleton.py`) or use ∥ break → verify → settle (a script computes the verdict
    from the findings) → publish.
  - `bdd-deliver`: one loop of rounds for both kinds (an answer's amendment, `amend.py`;
    `archon-implement`; `bdd-mutate` for a feature sprint; the validation of the order's `done`,
    with the rehearsal for a foundation; `archon-pr`; the reviewer of the kind; ask last; at most
    six rounds).
  - `bdd-foundation-ship` (renamed from `bdd-foundation`) and `bdd-sprint-ship` (renamed from
    `bdd-ship`) share their steps: take the order → freeze → draft pull request → base check →
    provision → `bdd-tests` (new include) → `bdd-deliver` → seal → `bdd-snapshot` → merge, each
    step "none" where the kind has no use for it.
  - Removed: archon-build, archon-deliver, archon-review, archon-simplify, archon-triage-block,
    archon-investigate, archon-plan, their policies, and the pack setting `ci` (ORIGIN.md).
  - Fakes and lints: `review`, `skeleton`, `deliver`, `ships`, `lint-principles`, `lint-shape`
    (no orphan workflow; the two requirements workflows and the two ships have the same steps;
    every wait is a loop's last step).

- The foundation's build and the snapshot before every merge (plan steps 6-7).
  **`bdd-foundation`** replaces the placeholder: claim (the foundation only), the ticket's deltas
  applied, the forms, the architecture committed first (`docs/foundation.json`; the frozen set
  recorded with `--unsealed`: the lifecycle scripts, the Compose file, the deploy files and
  `docs/deploy.json` stay out until the seal), the draft pull request, the test environment
  provisioned, an author loop of at most three rounds (an agent writes the skeleton; a script,
  `author_check.py`, runs `validate.sh foundation` and then rehearses the working tree on the test
  environment), the foundation committed, the delivery's rounds with the route and work order
  given (an architect's answer applied and committed), `freeze_deploy` (the seal), the snapshot,
  merge, labels. The shared parts moved to `.shared/scripts/`: `sprint-claim` (a `kind`; the
  other kind and a run holding the deploy token refused; the claimed base emitted),
  `sprint-open-pr`, `sprint-merge`, `sprint-labels`. **`bdd-snapshot`**, included by both builds
  before the merge: the target (the pull request at HEAD, clean, published, the base pinned),
  the product's reservation, provision read back, at most three attempts (a candidate copy
  staged beside the one serving, `live.py`; the deploy, revision, seed and content on Vercel;
  a failure classified, repairable ones repaired by an agent limited to the deploy files, the
  whole diff scoped, reviewed by the other provider, committed with its `requirements:` line and
  the frozen record, validated), the cutover (the permanent address, then the Tailscale session,
  then the previous copy retired), the evidence, the links on the issue and the pull request, and
  the report (the reason on the issue; no merge). **`sprint-merge`** requires the evidence for
  exactly the head and base, re-reads both copies and the pull request right before the merge,
  merges on the head condition, reconciles a merge whose answer was lost from the forge's own
  record, and releases the reservation. **`.shared/deploy/vercel.py`**: the only holder of the
  deploy token (`~/.bdd-pack/deploy.env`, checked; the REST API over urllib, no redirect; no
  delete; every output redacted); `provision` (created only when missing, never a name the pack
  did not create, no Git link, intents before creates), `deploy` (one per attempt, found again
  after a crash), `revision`, `seed` (after the revision), `alias`, `status`.
  **`.shared/deploy/live.py`**: the kept copy under `~/.bdd-pack/live/<owner>__<name>/`.
  `app.yaml`'s deploy section names its `files`. `validate.sh` with no mode tells a foundation
  from its base. `run.py` lets a kept copy's commands read their own tree. The fake host is
  faithful on comment markers, pull requests backed by real refs and merges (head only, the
  item recorded from the forge's answer). Fakes: `snapshot` (a Vercel stand-in on this machine),
  `foundation` (the shared scripts, the seal, the author's check, the graphs in Archon's dry run).

- Coding sprints on the real foundation (plan step 8). `tests.py red` meets the working
  foundation: for a product with a foundation (app.yaml version 2, or `docs/foundation.json`) a
  missing or failed start, a failed reset (the seed) and a failed stop each fail the gate by
  name, never a blank page (still there for an older product without its app); a test is red
  only on a check: not when the runner reports an error of its own or exits otherwise, not on
  the harness, a server error (5xx) or its own code, not when the app is not well after the
  tests. `tests.py final` fails a foundation's failed stop or reset. `bdd-ship`'s
  `foundation_check` (strict now) runs `launch.py base`: the pinned base holds
  `docs/foundation.json` and passes the launch check in a checkout apart (a worktree in a
  safe.py root, removed after), and the base is recorded for the steps after;
  `provision_request` (`launch.py deploy-delta`) says when the sprint's architecture adds a
  deploy target, resource or secret name, for the snapshot's provision operation. `write_tests`
  says the tests fail first on the working foundation, on a check. The gates' Compose override
  (`$BDD_COMPOSE_OVERRIDE`, passed by every `docker compose` call after the declared file;
  the launch check fails a service started without it) labels the containers and, in the
  mutation step, mounts the switch into every service (control read-only, out writable,
  `BDD_MUTANT_FILE`, `BDD_MUTANT_OUT` and the `NODE_OPTIONS` preload by container paths);
  `switch.cjs` keys its reports by process and a random part (containers share process 1). A
  version 2 build gets the tree's own key as `$BDD_REVISION` when the tree differs from its
  commit (`serve.tree_key`), and `serve.App` refuses a running app that does not answer it: no
  stale image is tested or judged; a patch mutant records the key it was judged at. Fakes:
  `coding` (stand-ins), `mutate-docker` (real Docker, node:22-alpine, its own wall: a patch and a
  logic mutant inside Docker, each killed, the logic one recording its hit from the container).
- The architecture describes both deployments, and a launch check holds the local one.
  `docs/architecture/app.yaml` version 2 (version 1 still read for older products): every
  command a list of words; the app's services in Docker (a Compose file, the web service and its
  port inside); `build`, a detached `start`, `stop` (the only teardown), `reset`, `dirty`,
  `fingerprint`, `ready`, `revision`, probes with the text each answer holds and the service each
  `needs`; an optional `deploy` target (provider, wished project name, resources, secret names,
  seed endpoint, probes; never an id, address or value). `appform.py` checks its form for
  `architecture.py` and `launch.py form`; `bdd-architecture` writes it (a `kind` input; the gate
  runs `launch.py form`). `.shared/gates/launch.py local` builds and starts two copies side by
  side with real Docker, checks services, health, ports (127.0.0.1, chosen by Docker), the
  revision, every probe and what it needs, the reset, the copies' isolation and the Tailscale
  address, then stops them and leaves nothing; `remote <sha>` checks the deployment's revision
  and probes. Docker projects are allocated and recorded first and removed only by their exact
  label; a janitor reconciles records whose owner is gone (`projects.py`); the Tailscale mapping
  is owned by its port, never reset. `serve.App` runs version 2 the same way for the test gates.
  `validate.sh` takes the sprint's kind: `foundation` (architecture, form, alint, lint, the
  foundation's history, the launch check, the frozen set with `--allow`) beside the coding
  modes, whose `all` now also refuses fewer recorded features than the base and runs the launch
  check when the base has a version 2 foundation; `--base` pins the base; `bdd-validate` takes
  `kind` and `base`. `foundation_history.py`: the architecture commit first, no feature, no test.
  `frozen.py` freezes the files app.yaml names (and what their scripts source),
  `docs/foundation.json` and `docs/deploy.json`, refuses links and missing named files, and
  lists them for the history's order (`paths`). Standards: a deployment section (D1-D8). Fakes:
  `archform`, `launch` (Docker and Tailscale stand-ins), `launch-docker` (real Docker, its own
  wall).
- Two kinds of sprint (plan step 5, routing). The **foundation**, a product's first sprint, carries
  no feature (`<!-- bdd:sprint <product> @foundation -->`); a **coding** sprint carries one to
  three (a marker filed before, with features, reads as coding). One parser, `sprintMarker` in
  `.bdd/tickets.ts`, replaces the two regular expressions. `sprint.py choose` files the
  foundation while the default branch lacks `docs/foundation.json` (no longer `docs/frozen.json`,
  and no longer with the first feature); `sections` takes `--kind foundation|coding --pack
  product|features` instead of `--foundation`, zero features only for a foundation. bdd-split
  finishes a sprint it filed only in part (marker, manifest, both links) instead of refusing it,
  and never files a closed one again. bdd-sprint-requirements carries the kind: for the
  foundation the architect sees every feature's scope, the feature fan-out completes on `[]`,
  `final_check` is an explicit join (the full architecture gate, and `launch.py form` when the
  pack has it), and publish ends `foundation`, which starts `bdd-foundation`; `ready` still starts
  `bdd-ship`, whose claim refuses the foundation. `bdd-foundation` merged starts bdd-split.
  `bdd-foundation` itself is a placeholder that fails at once (step 6 builds it). The split
  prompt: the first feature is the first page a visitor sees working, built on the foundation.
  bdd-split's recovery: a sprint without its manifest or `depends_on` link, or holding nothing but
  `filed` (stopped before its outcome), is filed again the same way and writes nothing; `partial`
  is addressed by number, never created again; nothing is filed on a run with no item.
  bdd-sprint-requirements' publish checks the live marker against its kind and features, and
  refuses a link or other non-regular file; bdd-ship's labels node leaves a non-coding ticket
  alone. Fake: `routing` (104 checks: sprint.py, the scripts on the fake host with stops between
  writes, Archon's dry run, `pack bindings`, final_check's gates).
  Known limits (Codex review, `tasks/foundation/step5-review-codex.md`):
  - A requirements run stopped after publishing and before its outcome is recovered by resuming
    that run (its publish rewrites the same and ends the same); a new run refuses, because it
    cannot tell whether the build already started and would start a second one.
  - A bdd-split run stopped before its first link is recovered by the forge's exact-marker lookup,
    which assumes the product ticket and default branch did not change in between (nothing in
    the chain changes them then).
  - The final requirements publish replaces same-path comments before switching the manifest
    (unslotted, as before this step): a stop in between leaves the ticket unreadable until the
    run is resumed. Slotting the final publish is left to a change of `.bdd/tickets.ts` alone.
  - `sprint.py` treats a product file no current feature owns as a product file (a feature
    removed from the plan leaves its files to every sprint), and `choose` tests the checkout's
    files, not the fetched commit's (the worktree is fresh; nothing untracked is there).
  - Runs on the `number` input with no item publish requirements but start no build (Archon
    starts run-ended bindings only on items); that is the manual mode.
  - `final_check` runs `launch.py form` only when the pack has it (built on another branch);
    before steps 3-8 ship together it must become unconditional for a foundation.

- Every commit of a sprint is pushed at once by a direct command, not a git hook: `push_on_commit`,
  `unhook` and `bdd-ship/scripts/push-on-commit.ts` are gone. `.shared/gates/publish.py` commits
  (named paths, or what is staged), pushes the commit to the sprint's repository (`claim` gives
  `repo`), never forces, reads it back, and reconciles a commit a stopped run left; with no hooks.
  `commit_requirements`, `commit_tests`, the clarification recorder, the mutation step's records
  and the implementer commit through it; a `published` node after the implementer pushes what it
  left. Fakes: `push` (15 cases, the real commit nodes against a bare repository), `host` (a fake
  Archon host for running the pack's scripts).

- Product code runs only through one runner, and folders are deleted only through one deleter
  (`.shared/docs/safety.md`). `.shared/gates/run.py` starts the app's lifecycle commands,
  `tests/run.sh`, the linter, the standard checks and reference scripts: argument lists (an old
  string only as a plain command line), no other shell, a bash script scanned for variables it
  is not given and run with `-euo pipefail`, an environment from nothing with a home of its own,
  under macOS `sandbox-exec` (writes only in the checkout, never its `.git`; no credentials,
  Archon's home or other `.env` read; Docker only for the app's lifecycle). `.shared/gates/safe.py`
  deletes only below a root it allocated or this run's adopted `$ARTIFACTS_DIR`, checked at the
  moment of deletion. Mutation keeps its control files where the app cannot write; ticket paths
  are checked (case-insensitive `.git`/`.archon`, no links, no collisions) before any write.
  `fakes/run` runs fakes behind a proven wall; `fakes/lint-pack.py` keeps new recursive deletes,
  retries on deterministic nodes and non-strict bash blocks out. Fakes: `safety`, `confine`,
  `lifecycle`, `tickets`, `lint`. Known limits: `.shared/docs/safety.md`.

- `tests.py red` takes the app as not written yet (a blank page at every address) also when
  the file its start command runs is not in the tree: an app at the repository root (`cwd: .`)
  whose `start` runs `bash scripts/app/start.sh` had its folder there from the start, so the
  tests of the first sprint, before any code, were refused as "the app is there and does not
  start" three rounds running, and the delivery failed. A start script that is there and fails
  is still a failure, never a blank. Fake: `fakes/gates/appblank.py` (5 cases).

- The feature requirements know the source the work copies and look at it. In a real sprint the
  requirements writer wrote an example marked `on_reference` that said the hero's side text was
  "level with the heading": nobody had measured that (the parts held only its horizontal span);
  the delivery's reference gate then saw the test fail on the live site (-48 px), the test writer
  loosened the test, the tests review refused it, the owner's question carried the review's words
  but not the gate's result, and the tests loop ran out of rounds. Now, only when
  `docs/architecture/app.yaml` names a `reference` (a url, or a local app the gates start; the one
  place it is read from):
  - `look.py`, the pack's own look at the reference in its own Playwright (installed apart from
    the project under `~/.cache/bdd-pack/`, so `tests/` need not exist): `kind`; `page`, every
    visible landmark, heading, control, picture and block of text with its box at each size
    (hidden, transparent, clipped-away and one-pixel parts left out, `clipped` where an ancestor
    cuts one), read twice, `moving`, `truncated` and `cut` said, `--out` to a file, viewport only
    unless `--touch`; a page that does not come back as itself (not 2xx, another address or
    origin, a bot check in its place) is not seen, never measured, and a 403, 429 or 503 is tried
    once more in a visible browser; a local reference is reset first as the reference gate does;
    `run`, your own script against it for what a page shows after an action; `record`, a source
    check into the parts after what earlier checks wrote (nothing measured is dropped), the counts
    its own, an example the check left out recorded not seen; `marked`, the fingerprint of the
    examples marked `on_reference`; `unmarked`, an unmarked example's ground found word for word;
  - `bdd-requirements-feature`: a `reference` node; `learn` measures the feature's pages on the
    reference (boxes, every number with its unit, each relation as a fact of its own); the writer
    writes of the source only what the parts record; the review asks whether an `on_reference`
    example says what the parts do not; after the interview, if the pack's browser opens the
    reference's first page (`source_ready`, outside any model), the source check: the checker of
    the other provider looks at every `on_reference` example on the source, a script records it
    and counts what differs, the writer corrects an example the source contradicts from that
    record, asking no one (rewritten to the source, with its rule and promises, when its answers
    keep the source; `on_reference` removed, with a ground a script finds word for word, when an
    answer or a rule gives another behaviour); at most two rounds; kept with the fingerprint of
    the examples it leaves (a resumed run looks again only at changed words), and not kept when
    it saw nothing;
  - `bdd-ship`: the reference gate's line carries the examples and the whole error on one line;
    right after a round's gates, an example whose test failed on the reference is looked at on
    the source by the checker, recorded by script and corrected by the writer from that record
    (`source_recheck`, `source_record`, `amend_from_source`, `source_unmarked`), before the
    review and before any question; a finding about an example so corrected waits for the next
    round; a finding put to the owner about an example whose test failed there carries the gate's
    line; a test is never loosened below its example;
  - `requirements.py` refuses an `on_reference` example when `app.yaml` names no reference.
  With no reference, nothing of this runs or is asked. Reviewed by Codex and Fable (28 findings,
  fixed). Fakes: `fakes/reference/lookcheck.sh` (a real browser, 19 cases, and bdd-ship's parts
  that read the gate, 7), dry runs of the source check's four routes (no reference, a reference,
  one the browser cannot open, already checked), the ship and mutation fakes.

- Mutants are made after the code, not before it. The requirements writer wrote one to three
  mutants per rule (HTML injected into every page); in the first real sprint none of 50 found a
  gap, React's hydration undid one-shot ones (three delivery rounds and two and a half owner
  asks), and the code was shaped to let them reach the page. In a blind experiment on that
  sprint (13 hidden gaps the tests missed) the sprint's own mutants, made sturdy, were all
  killed by tests that miss all 13; mutants a model writes into the real code after it, and
  Stryker's logic mutants, revealed what the tests miss. Now:
  - requirements have no `mutants` (the writer writes none; an old block is ignored);
    `tests.py final` runs none; `probe.mjs` and `mutant-helpers.html` are gone;
  - `archon-deliver` (when `bdd-ship` passes `mutate`, the sprint's heading) includes the new
    `bdd-mutate` once per sprint after the first green implementation: a model writes code
    patches (any language, styles included) and JavaScript/TypeScript logic ranges;
    `mutate.py` runs the patches each from a fresh start after one run on the code as it is,
    and the Stryker instrumenter's logic mutants (conditions, booleans, and/or, equality) from
    one start, switched at run time on the server (`switch.cjs`, preloaded into the app's Node
    processes) and in the browser (a script the proxy puts at the top of every page); which
    mutants the tests run at all comes from the instrumented code itself, so code no test
    runs, or a server that does not take the switch, gives `not reached`, never a survivor;
    code that runs only at the build or start gets a start of its own; a hit limit ends a
    looping mutant; a journal in the git folder puts the code back after a run stopped by
    force; time and count limits in `settings.yaml`;
  - the test writer strengthens a test against each survivor or declines it with its reason in
    `tests/mutations.md` (kept out of the history gate, like `tests/changes.md`); the step
    commits once every survivor has its line; nothing goes to a person.
- The pack's standard checks: `tests.py final` refuses text cut off by its own box (W3C ACT
  59br37; `clipped.js`: a text partly inside and partly beyond the edge it clips), in the
  tests' own pages as they leave them (`page-report.js`, put in by the proxy, which keeps the
  page's Content-Security-Policy with the script's hash added) and in each page they opened,
  loaded afresh at eight main screen sizes (`standard.mjs`); `tests.yaml` `standard_skip`
  leaves out a vendor's admin (architecture standards T9). In the experiment it caught the
  four clipped-text gaps, two of which the sprint's final tests still missed; on the real site
  it read 7 pages at 8 sizes, the admin included, with no false alarm.
- Fakes: `fakes/mutate/mutatecheck.sh` (a real browser: check, patches with a baseline, logic
  switched in the browser, report, a stronger test killing survivors, malformed entries, a
  journal put back, the standard check, requirements without mutants).
- The mutation step after a second review (Codex and Fable, 25 findings):
  - a failed stage, test writer or record no longer lets the delivery go on: the include's
    result needs every node done without failure, so its pull request step does not run and
    nothing half-made is committed; a resumed run discards what the failed attempt left in
    `tests/` and runs the step again; the step counts as done only when its heading is in the
    committed `tests/mutations.md`; a run that judged none of the mutants written (none written is recorded as such), or whose tests cannot run on
    the code as it is (no browser, an error of the whole run, no example passing), records
    nothing and fails;
  - a mutant survives only when its own tests ran its mutated code while it was on (the
    switch reports each mutant's first run, in the app's Node processes and in the page); one
    that passed without running gets a start of its own, and is `not reached` when it still
    does not run; a kill without the mutated code running is `not judged`;
  - the data are reset with no mutant on; the closing run with none on restarts the app
    before it concludes, and only then calls the run untrusted (kills in an app an earlier
    mutant left state in are `not judged`); an instrumented app that does not start judges no
    logic mutant (`does not start`) instead of failing the step;
  - the code is put back fully: paths git quotes, symbolic links and files git does not track
    are refused as mutant targets, git's own reading of a patch must match the gate's, only
    files a patch created are removed, and any other committed file that changed while the
    app ran with a mutant (a generated file a start rewrote) is put back too; every mode puts
    back what a run stopped by force left first;
  - an entry over a limit, or with a bad id, is `malformed` and the others run;
  - the test writer's `code_fails` (stronger tests that fail on the code) reach the delivery's
    round, which goes again so the implementer fixes the code;
  - the proxy passes an answer it does not change as it comes (an event stream reaches the
    browser at once) and lets the page's reports through a strict `connect-src`;
  - the clipped-text check counts only visible text, and only on an axis the element itself
    clips (not text a nearer box scrolls or hides, nor text positioned out of it); the size
    check reads six pages at once, with a time limit that grows with the pages.
  - Known limit: a page behind a sign-in is checked for clipped text only in the tests' own
    state, at their size (it does not open afresh at the other sizes).

- The push-on-commit hook repairs a run's own rewritten commits and nothing else. A real run
  showed an agent resetting a commit the hook had pushed and committing again: the remote then
  diverged, and the delivery's push (which never forces) would refuse. The hook records every
  commit it publishes (only when its push moved the remote), and pushes over the remote with a
  lease only when every commit it would drop is one of those and the history keeps the sprint's
  requirements and tests (the floor `push_tests` records); a commit someone else pushed is
  never dropped. It never calls itself through a shared hooksPath, matches the remote branch
  exactly and reports the real error. Tested by hand on throwaway repositories (own rewrite
  repaired, a pulled foreign commit kept, a rewrite below the tests refused); reviewed by Codex
  and Fable; fakes/router/run.py 8/8.

- Everything bdd-ship commits is on GitHub at once, and the sprint's pull request opens at
  its first commit (the owner's rule). `push_on_commit` gives the run's checkout (never a
  repository's own checkout, nor one whose shared config sets `core.bare`/`core.worktree`) a
  worktree-level hook that runs the repository's own hook of each name first, then pushes the
  branch to the sprint's repository (found by URL) after every commit and merge, whoever makes
  it; `unhook` takes it away when the run ends. `open_pr` opens a draft pull request after the
  requirements commit (the delivery continues it: publish-pr reuses an open pull request with
  the same head), `push_tests` proves the tests' commit landed; the delivery is told never to
  amend, rebase or reset. Proven by `fakes/router/run.py` (each ship: branch on GitHub, one
  pull request).

- A feature's requirements ask what a user would notice and nothing else settles. The 13
  lenses (up to 8 each) asked 102 questions, 67 after grouping, on a clone's foundation
  feature, many settled by the architecture, the product's rules or the live site the clone
  copies. Now five lenses (behaviour, six questions, always; content, look, accessibility,
  editing, four each): never what the parts show of a copied source, what `plan/rules.md` or
  the architecture states, how the feature is tested, or what another feature owns; the
  default is the source's behaviour (the fixed one for a fault the rules say to fix; none
  where two sources differ). The catalogue opens, by script, with two questions that
  authorise the rules no lens asks: the copied source kept as the parts record it, and the
  product's rules held; the requirements gate takes `plan/rules.md` as a source of values.
  Same input: 19 lens questions, 12 asked. The review never drops a catalogue question.
- A reset of a sprint ticket keeps what `bdd-split` filed: it set aside the feature list's
  delta with the saved drafts of the same path (`publish` removed by path). Reset now uses
  `removeSaved` (only entries saved as the work went) and puts a tracked path back to the
  default branch's file. Proven by `fakes/router/run.py` step 3r.
- The architecture asks about architecture only. On a real product (a Payload + Next.js
  site's foundation) the block asked 58 questions (10 lenses x 8 = 80, grouped) and wrote 279
  decisions, 114 alint rules and 163 review checks; about 23 of the questions were
  architecture, the rest how to check, operations, tooling trivia, platform defaults and later
  features. Now: six lenses (system, code, tests, data, security, performance; operations,
  integration, delivery and parity folded in or left out), each asking at most four questions
  (data six), only about how the code of the sprint's features is built, and never what the
  platform decides by default, how a number is checked, how the product is operated, a
  convention, or what only a later feature needs (unless deciding it later would rework this
  sprint). The test policy, linter, types, generated code, packages and secrets come from the
  pack's standards (`.shared/docs/architecture-standards.md`), written without asking. The
  writer writes one decision per question and holds by alint only what a rule really guards;
  the review no longer pushes for atomic decisions and moves what is not architecture to
  `no-decision.yaml`. The catalogue is the workflow's own: a change an agent makes to it is put
  back. Same product, all answers "standard": 20 lens questions, 14-16 asked, 38 decisions,
  10 alint rules, 30 KB, 27 min (the old block: 80, 58, still writing after 45 min).

- Two levels of requirements and a router. `bdd-requirements` is level 1, once per product and
  short: it learns what the brief points to and splits the product into features by the split
  principles (chosen by a blind comparison of four ways to split), with the rules every
  feature holds in `plan/rules.md`; no architecture, no feature's requirements. `bdd-split` is
  the router: the foundation with the first feature, then up to three features a sprint in the
  list's order (dependencies inside a sprint allowed; no fitting by measured size). A new
  stage, `bdd-sprint-requirements`, gathers on each sprint ticket, just before it is built, the
  architecture the sprint needs (the whole foundation first; later only what is not decided,
  no interview when nothing is open) and its features' requirements, and publishes them into
  the sprint ticket in the form `bdd-ship` takes. Bindings: label -> requirements -> split ->
  sprint requirements -> ship -> split. `bdd-ship` refuses a sprint whose requirements are not
  published. Saving and continuing work on both tickets; restore applies a sprint ticket's
  deltas. Proven model-free by `fakes/router/run.py` (the whole chain, two sprints).
- A stopped `bdd-requirements` run is continued, not started over (spec: `.shared/docs/README.md`,
  "Saving as it goes"). Each piece is saved into the product ticket as soon as it exists (the
  learnt parts, the approved feature list, the architecture's and each feature's catalogue,
  every owner's answer, the drafts after each review, the end of each interview, each feature
  as done) by `.shared/scripts/checkpoint.ts`; `restore` writes them back at the next start and
  the stages saved as done are skipped. Saves are cumulative and atomic (two slots per file, the
  manifest switched last); the manifest says `complete: false` and lists `progress` until the
  final publish, whose last write marks it complete; only a complete manifest is published
  requirements for `facts`, `labels` and `bdd-split`. A changed brief stops the run with what
  to do on the ticket (`reset=true` starts over); `redo` names stages to do again; a feature
  saved as done that fails its gates is done again. Proven model-free (`fakes/req/resume.py`).
- First version as an installable pack: the workflows, the gates (`.shared/gates/`), the
  formats and engineering rules (`.shared/docs/`) and the review policies in one pack; a
  project holds only its product. `bdd-validate` runs the gates on a project by hand.
- The chain's bindings in the pack's manifest: label → bdd-requirements → bdd-split →
  bdd-ship → bdd-split.
- A run never names the pack by a path of that run in `docs/` (requirements.py refuses it).
- Model references are portable: every bdd alias is named in a list ending in a tier
  (`['@bdd-writer', large]`, `['@bdd-checker', medium]`, …), so `archon validate workflows`
  accepts the installed pack. On a server that defines the aliases nothing changes.
- The code is checked by another provider too: the README's alias block pins the delivery's
  writer (`@implementer`, Claude) and puts every node that judges it on Codex at the effort the
  review rates it (code and ux lenses and the verifiers high; scope, synthesis, other lenses,
  `settle-threads`, `ci` medium; the lens router low). The verifiers name their own alias first,
  `['@review-verify', '@reviewer', large]`. Without these server aliases the delivery falls back
  to the tiers, Claude on a Claude server.
- requirements.py counts a question as asked in an owner's log only where a line opens with a bold
  label made only of its id(s) (`**Q9** …`, `- **X7** …`, `1. **Q4, Q5** …`); an id cited in a
  question's text, a bold lead or a wrapped line ("the architect's Q22") no longer makes the gate
  call a question dropped (found by the real chain on bdd-t20).
