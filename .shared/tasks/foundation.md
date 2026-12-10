# The task: a product's foundation

This text is given word for word to the one who writes the foundation and to the one who reviews
it. It says what is asked. The order (`order.yaml`) says of which product. The pack's formats for
`app.yaml` and for the UI tests (bdd pack: `.shared/docs/architecture-format.md`,
`.shared/docs/tests-format.md`) are the fixed documents both read with it.

This is the product's first sprint. It builds no feature. It builds the running skeleton every
feature will be built on.

What the order's lists mean here:

- `files`: the architecture files among them (`docs/architecture/`, `.alint.yml`, the linter's
  configuration) say how the skeleton is built. The product's plan (`docs/requirements/`) travels
  with this sprint and is committed with it; it is context, not part of this task.
- `review`: the decisions a reviewer judges. `operator`: the decisions a person observes after
  deployment; they are built like any other, and only that observation is left to the person.
- A decision is asked here where the skeleton builds the thing it is about. A decision about
  something a feature builds (a page, an action, a table only a feature uses) is not asked in this
  sprint: it is asked in the sprint that builds that feature.

Build exactly what `docs/architecture/app.yaml` names:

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
- the data the seed loads and the lifecycle changes: the seed must load something, and `dirty` and
  `reset` must have something to change and put back. Build that, in the form a decision gives it
  (when no decision names any, the smallest thing that serves). A table or code that only a feature
  uses is not built here, even when a decision describes it;
- when `app.yaml` has `deploy`: exactly the files `deploy.files` names, and nothing that holds a
  secret; the secrets' values live with the provider, under `deploy.secret_names`.

Fixed by the pack, the same for every product (the format file says it in full):

- the seed endpoint answers a POST carrying `Authorization: Bearer $BDD_SEED_KEY` with JSON
  `{"loaded": <how many items>}`, more than zero; `BDD_SEED_KEY` is a secret the pack sets on the
  provider, so it is not in `deploy.secret_names`;
- `revision` answers `$BDD_REVISION`, which the pack gives the build, locally and on the provider;
- `docs/pack/deploy.json` is written by the pack: it is never the writer's to write and never the
  reviewer's to judge.

Not part of this task:

- any feature: its requirements, its pages, its data, its tests (under `tests/` there is the
  tests' setup and the placeholder's one test, and nothing of a feature);
- deploying, any provider command, any credential;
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
stopped) and, when `app.yaml` has `deploy`, the rehearsal on the test environment. The pack runs
it and gives its output to the writer and the reviewer. Neither of them deploys or repeats the
rehearsal.
