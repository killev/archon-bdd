# UI tests

The UI tests check the examples of `docs/requirements/*.yaml` in a browser, through what a
visitor meets. They are written and committed before the code and fail first; the code
may correct a wrong test only as "After the code" says. The package runs them with
Playwright; the app under test can be built with anything. `<pack>/.shared/gates/tests.py` checks
them; its source is not to be read: what it checks is here.

## Layout

- Everything is under `tests/`. `tests/run.sh` installs what the tests need and runs them,
  passing its arguments to the test runner (the gates call
  `bash tests/run.sh --reporter=json …`). The tests' own manifest and lock file live in
  `tests/`, apart from the app's.
- The address of the app comes from the environment variable `BASE_URL`. The tests never
  start a server of their own (no `webServer`): the gates start the app as
  `docs/architecture/app.yaml` says, on a free port, and set `BASE_URL`.
- One browser: Chromium, at the window size `docs/architecture/tests.yaml` names.
- What the runner writes (`tests/test-results/`, a report folder) is listed in `.gitignore` by
  the commit that adds `tests/run.sh`.

## Each test

- Its title names the examples it checks: `@R3.a` (several may share one test only when
  one run checks them all).
- Every browser-checked example has a test; a test names no example that does not exist.
- It meets the page only as a visitor does: by role, accessible name and text
  (`getByRole`, `getByText`, `getByLabel`), by keyboard and pointer. Where an element sits
  comes from its box (`boundingBox`); its colours, sizes and fonts from the style the
  browser computed for it (`toHaveCSS` on an element found as above); the pixels of a
  screenshot only for what neither can tell. Never: a CSS or XPath selector, a test id, a
  class, style or id attribute, the page's source or HTML, code run inside the page, the
  devtools protocol's CSS, DOM, DOMSnapshot, Runtime or Debugger calls (its accessibility
  tree and storage are a visitor's), a changed or intercepted request, a file read, or a
  fixed wait (wait for what the example expects instead).
- An example whose `given` is a page of someone else's (another site that frames or links
  the app) may have the test build that page itself (`setContent`); the test never changes
  the app, and shows that its page works (it shows what it may show).
- It checks what the example's `then` says, at the boundaries the example states, with an
  assertion that fails on a check (`expect(...)`), not by timing out. It asks for nothing
  the example does not say: a page that keeps every example passes it.
- An example a test cannot check as written (it states nothing a check could hold, or a
  visitor cannot meet it) is reported as such, never bent to fit.
- It stays within `test_seconds` of `docs/architecture/tests.yaml`, and the feature's suite
  within `suite_seconds`.

## After the code

A test found wrong once the code is there (it contradicts its example or the brief, asks
for what its example does not say, or checks less than its example says, as a mutant of
the mutation step shows) is corrected alone, never to get the tests green while its example still
asks for what failed. Every change to `tests/` after the last commit before code is given
its reason by a line added to `tests/changes.md` after that commit:

```
- `<the test's title, exactly as the gate prints it>`: <why>
- `<a path under tests/: a helper, setup, manifest, script or fixture>`: <why>
```

A title that holds a backtick is fenced by two: ``` - ``a `quoted` title``: <why> ```.

A change of the requirements after the code started has a line `requirements: <why>`
(the workflow writes it when the owner or the architect answered).

## The gates

- `bash <pack>/.shared/gates/validate.sh tests` runs, in order: the requirements and architecture
  forms; `tests.py static` (the rules above); `tests.py reference` (examples marked
  `on_reference` pass on the source the work copies; when one fails there, its example is
  looked at on the source again before the next round and corrected from it, as
  requirements-format.md says, and its test then follows the example: a test is never
  loosened below its example to pass there); `tests.py red` (every new or changed
  test fails on a check against the app as it is now). On a product with a foundation (its
  `app.yaml` version 2, or `docs/foundation.json`) that is the **working foundation**: the
  gates start the real app (every service), reset its data and stop it after, and a start, a
  reset (the seed) or a stop that fails fails the gate; there is never a blank page. Only an
  older product whose app is not there yet meets a blank page at every address. A test counts
  as failing first only on a check, an assertion of what its example says: not when the
  runner reports an error of its own or exits otherwise, not when the test's error is the
  harness's (a refused connection, a page that does not load, a browser that does not start),
  a server error (5xx), an action that found nothing (a click or a fill on what is not there:
  assert first that it is there, `await expect(...)`) or its own code, and not when the app is
  not well before or after the tests (a service down, restarted or replaced, `ready` not
  answering).
- `bash <pack>/.shared/gates/test.sh [args]` runs the tests against the app now, for a writer to
  see them run.
- Once the code passes the tests, the mutation step (`<pack>/.shared/docs/mutation.md`) puts
  realistic mistakes into it; for each the tests let through, a test is strengthened (as
  "After the code" says) or the mistake declined with its reason, in `tests/mutations.md`.
- The full validation also runs the pack's standard checks on every page the tests opened:
  no text is cut off by its own box (it hides what overflows it) at any main screen size.
  It also checks the history: tests before code, and every change to `tests/` after the
  code started given its reason as "After the code" says.
