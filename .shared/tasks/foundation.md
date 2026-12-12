# The task: a product's foundation

This text is given word for word to the one who writes the foundation and to the one who reviews
it. It says what is asked. The order (`order.yaml`) says of which product. The pack's formats for
`app.yaml` and for the UI tests (bdd pack: `.shared/docs/architecture-format.md`,
`.shared/docs/tests-format.md`) are the fixed documents both read with it.

This is the product's first sprint. It builds no feature. It builds the running skeleton every
feature will be built on.

What the order's lists mean here:

- `files`: the architecture files among them (`docs/architecture/`, `.alint.yml`) say how the
  skeleton is built. The product's plan (`docs/requirements/`) travels with this sprint and is
  committed with it; it is context, not part of this task.
- `review`: the decisions a reviewer judges. `operator`: the decisions a person observes after
  deployment; they are built like any other, and only that observation is left to the person.
- A decision is asked here where the skeleton builds the thing it is about. A decision about
  something a feature builds (a page, an action, a table only a feature uses) is not asked in this
  sprint: it is asked in the sprint that builds that feature.

Build exactly what `docs/architecture/app.yaml` names, and the lint configuration
`docs/architecture/code.yaml` names:

- every service of `app.services`, each in Docker, in the Compose file `app.compose`; each with
  `restart: unless-stopped`; only the web service publishes its port, on 127.0.0.1, chosen by
  Docker (`127.0.0.1::<port>`); every name comes from `$NAME`;
- the framework the architecture chose, as its standard install in an empty configuration, with
  one page of the product's own: a placeholder at the home address (`/`) that shows the words
  "Coming soon". The framework's own starter page is not kept. The pages answer the probes'
  markers;
- the UI tests' folder `tests/`, set up whole as the tests format's "Layout" says, with one
  test, as its section "The foundation's test" says: the placeholder page shows "Coming soon".
  The first feature sprint replaces the placeholder and its test;
- the paths `ready` and `revision`, answering as `app.yaml` says;
- the lifecycle scripts `build`, `start` (detached, exits 0), `stop` (the only teardown), `reset`,
  `dirty`, `fingerprint`, each a bash script in the repository; every `docker compose` call in them
  names `-p "$NAME" -f "$COMPOSE_FILE" -f "$BDD_COMPOSE_OVERRIDE"`;
- the linter's and the formatter's configuration: every file `lint.config` of
  `docs/architecture/code.yaml` names, ignore files among them. They hold what the decisions
  say (which linter and formatter, which rule sets, what is excluded) and nothing weaker: no
  rule of a named set switched off or lowered, no default changed that no decision changes.
  Their ignores hold what the decisions exclude and the files the pack writes in its own format
  (`docs/`, `.alint.yml`, `tests/changes.md`, `tests/mutations.md`), and nothing else. Every
  setting of the linter and the formatter is in those files. Run `lint.install` and
  `lint.command` yourself on the whole skeleton (one command, not the pack's validation) and
  fix until the command exits 0: where code fails a rule, the code changes, not the rule;
- the data the seed loads and the lifecycle changes: the seed must load something, and `dirty` and
  `reset` must have something to change and put back. Build that, in the form a decision gives it
  (when no decision names any, the smallest thing that serves). A table or code that only a feature
  uses is not built here, even when a decision describes it;
- when `app.yaml` has `deploy`: the three deploy scripts it names, doing what the format's
  `deploy` item says, and exactly the files `deploy.files` names. Nothing in the repository holds
  a secret. You cannot run these scripts: you have no credential. The pack runs them after you
  and gives you what they printed.

Fixed by the pack, the same for every product (the format file says it in full):

- the seed endpoint answers a POST carrying `Authorization: Bearer $BDD_SEED_KEY` with JSON
  `{"loaded": <how many items>}`, more than zero; `BDD_SEED_KEY` is a value the pack gives
  `provision`, which stores it as the deployment's variable of that name;
- `revision` answers `$BDD_REVISION`, which the pack gives `build` here and `deploy` there;
- the deploy scripts read the credential only from the variables `deploy.credentials` names;
  they never print it, write it to a file or pass it as an argument; the build they start runs
  on the provider;
- the provider's account holds other people's projects. The deploy scripts create, and
  afterwards update, only the resources the product names as its own. They delete nothing,
  anywhere, and change nothing they did not create. They know their own by the record they keep
  in `$BDD_STATE_DIR`: the provider's id of each thing, written when it is created. A wanted name
  that exists and is not in the record is someone else's: the script names it and exits 2. A
  script also exits 2 when it cannot reach the provider or the provider answers with a failure of
  its own; any other exit says the files are at fault, and the next round is yours. The pack
  refuses the words `delete`, `remove`, `destroy`, `purge`, `prune` and `rm` in these
  scripts and what they source, in any letter case, inside a longer word and in a comment too
  (the flags `--rm` and `--remove-orphans` are not refused);
  they need no cleanup, since they run in a copy the pack throws away.

Not part of this task:

- any feature: its requirements, its pages, its data, its tests (under `tests/` there is the
  tests' setup and the placeholder's one test, and nothing of a feature);
- running the deploy scripts, any provider command, reading any credential;
- changing the architecture files: they are frozen.

When something cannot be done as written, it is one of three things, and only the first is a
question for a person:

- **A contradiction**: two decisions, or a decision and this text, cannot both be met by any
  skeleton. It goes to the architect, with both quoted. Neither is changed here.
- **Not due**: the decision is about something this sprint does not build. It is said once and left.
- **Not checkable here**: the thing is built, and proving it needs what nobody in this sprint has
  (the provider's settings, a person's eyes, a feature). It is written down with who can check it
  and when. It stops nothing.

Done is the pack's validation in the order's `done` mode passing at the head: the gates, the
placeholder's test passing against the started app, the launch check (the app built from the
files the commit holds, with nothing git ignores among them, then started in Docker twice and
stopped) and, when `app.yaml` has `deploy`, the rehearsal: the pack runs the deploy scripts on the
round's files and checks the deployment. Its output is the proof of those scripts; the reviewer
reads the scripts and that output, and runs none of them. A line of a deploy script that deletes,
or that creates over, changes, deploys to or promotes anything the script's record does not hold,
is a finding: it is shown by quoting the line. A line of a lint configuration file that switches
off or lowers a rule of a set a decision names, changes a default no decision changes, or excludes
what no decision excludes, is a finding too: it is shown by quoting the line beside the decision.
The pack runs the validation and gives its output to the writer and the reviewer. Neither of them
deploys or repeats the rehearsal.
