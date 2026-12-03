# UI check policy

The SDLC pack's default rules for a reviewer running a project's app. A project's
`.archon/bdd/policy/ui-check.md` adds to them and wins where the two conflict.

- Every data directory, database and config home the app reads is a fresh one under
  `$ARTIFACTS_DIR`, never a user's real data or a configured live database.
- The app binds an unused port and gets empty values for credentials that reach a live
  service.
- Stop only the processes you started, by the PIDs you recorded when you started them.
  Never stop processes by name or pattern (`taskkill /IM`, `pkill`, `killall`,
  `Stop-Process -Name`): every Archon run on the machine is itself a `bun` process, so
  `taskkill /IM bun.exe` ends all of them.

## Browser tool: the project's own Playwright (the bdd package)

`<pack>` is the bdd pack's folder, two levels above this file (`<pack>/.shared/policy/`); in a run, `$PACK_DIR`.

- The project's browser is its own Playwright, under `tests/`: `bash tests/run.sh --list`
  installs what is missing. Drive the app with the tests (`bash <pack>/.shared/gates/test.sh`) or
  with a script of your own that imports `@playwright/test` from `tests/node_modules`. No
  other browser tool is needed or used.
- Start the app with `bash <pack>/.shared/gates/serve.sh app` (the source the work copies, when
  there is one, with `bash <pack>/.shared/gates/serve.sh reference`): it picks a free port and
  prints the address. Never a fixed port: other builds run on this computer at the same
  time. Stop what you started.
- Use the page as a visitor does, by role, name and text, and look at its screenshots. When
  the requirements name design pictures (`docs/requirements/<feature>.design/`), compare the
  page in each picture's state with the picture; a visible difference is a finding.
