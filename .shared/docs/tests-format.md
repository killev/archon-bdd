# UI tests

The UI tests check the examples of `docs/requirements/*.yaml` in a browser, through what a
visitor meets. They are written and committed before the code and fail first; the code
may correct a wrong test only as "After the code" says. The one test a product's foundation
writes is apart from this: "The foundation's test" below. The package runs them with
Playwright; the app under test can be built with anything. `<pack>/.shared/gates/tests.py` checks
them; its source is not to be read: what it checks is here.

## Layout

- Everything is under `tests/`. `tests/run.sh` installs what the tests need and runs them,
  passing its arguments to the test runner (the gates call
  `bash tests/run.sh --reporter=json …`). The tests' own manifest and lock file live in
  `tests/`, apart from the app's.
- The address of the app comes from the environment variable `BASE_URL`. The tests never
  start a server of their own (no `webServer`): the gates start the app as
  `docs/architecture/app.yaml` says, on a free port, and set `BASE_URL`. Run against the work's
  own copy, `tests/run.sh` and the tests it starts are also given that copy's own values, the
  ones its commands in `docs/architecture/app.yaml` get (`NAME`, `COMPOSE_PROJECT_NAME`,
  `COMPOSE_FILE`, `BDD_COMPOSE_OVERRIDE`; an older product: `PORT`, `NAME`,
  `COMPOSE_PROJECT_NAME`), and the same Docker endpoint, so a test's setup reaches the data of
  the copy it runs against and of no other. A listing (`--list`) and a run against the
  reference are given `BASE_URL` alone: nothing reads the other values before a test starts,
  and a setup that does not find them leaves the data as it is.
- The browsers and the window sizes are the ones the architecture decided (`tests.yaml`).
- What `tests/run.sh` installs and what the runner writes when it is run by hand (its results
  folder, a report folder) are listed in the `.gitignore` at the repository's root, by the
  commit that adds `tests/run.sh`. An ignore file inside `tests/` is not enough: not every tool
  reads one. The gates give the runner an output folder outside the checkout, so their own runs
  write nothing under `tests/`.

## Each test

- Its title names the examples it checks: `@R3.a` (several may share one test only when
  one run checks them all).
- Every browser-checked example has a test; a test names no example that does not exist.
- It sets up the state it starts from. Before it acts, the test (in its own steps, or in a
  setup every test goes through) puts the data into the state its example's `given` says,
  whatever state the data was in. "The seeded state" is a state like any other: the test sets
  it up too. It relies on nothing another test, an earlier run or the gates left behind, and
  it checks only what it set up or did. So it passes alone, twice in a row, in any order, and
  while other tests run. A test that needs data all tests share in one exact state (a single
  counter, a list every write reaches) is marked to run with no other test beside it, and
  still sets its state up first; where a test can use data of its own instead (a record or a
  name only it uses), it does. The state is set up before the test, never by tidying up after
  one: a tidy-up that did not run breaks the next test. Setting the state up is not meeting
  the page: it uses the way `docs/architecture/tests.yaml` names and, where that way writes a
  store, only the tables and columns its `state` lists, by those names: it reads no schema and
  no page to find one, and a name it needs and does not find there is reported, never guessed;
  and what the example's `when` and `then` say is still met only as a visitor does.
- It meets the page only as a visitor does: by role, accessible name and text
  (`getByRole`, `getByText`, `getByLabel`), by keyboard and pointer. Where an element sits
  comes from its box (`boundingBox`); its colours, sizes and fonts from the style the
  browser computed for it (`toHaveCSS` on an element found as above); the pixels of a
  screenshot only for what neither can tell. Never: a CSS or XPath selector, a test id, a
  class, style or id attribute, the page's source or HTML, code run inside the page, the
  devtools protocol's CSS, DOM, DOMSnapshot, Runtime or Debugger calls (its accessibility
  tree and storage are a visitor's), a changed or intercepted request, a file read, or a
  fixed wait (wait for what the example expects instead).
- A check read from pixels compares a part with the ground right beside it, never with one
  value taken for a whole region: a ground may be graded, grained or a picture, and a line or
  a fill may be a gradient itself.
- A place, a size or a colour that an example gives for a part at rest is read once the part
  rests: after its entrance and any fade have ended. A test that reads it while the part still
  moves checks the motion, which is another example's.
- An example whose `given` is a page of someone else's (another site that frames or links
  the app) may have the test build that page itself (`setContent`); the test never changes
  the app, and shows that its page works (it shows what it may show).
- It checks what the example's `then` says, at the boundaries the example states, with an
  assertion that fails on a check (`expect(...)`), not by timing out. It asks for nothing
  the example does not say: a page that keeps every example passes it. A screen the product
  does not write (a platform's own admin) is met the same way, and its sentences are not the
  example's: the test checks what the example states (the list has no row), never the
  platform's own words for it (an empty list's message, a notice), which differ from release
  to release. Where a test must name such a control to use it, it says in its reply which
  release's wording it took and from where; a name it could not find for the release the
  repository pins is reported, never guessed.
- An example a test cannot check as written (it states nothing a check could hold, or a
  visitor cannot meet it) is reported as such, never bent to fit.
- It stays within `test_seconds` of `docs/architecture/tests.yaml`, and the feature's suite
  within `suite_seconds`.

## Signs that a test depends on another

For each test ask: would it pass run alone on a copy that other tests have already used? Run
last? Twice in a row? While every other test runs? For each value it checks, find the line,
in the test or its setup, that made it so. A place where no such line exists is one of these:

1. **A check on data the test did not make**: a count, a total, "empty", "none yet", the
   first, the last or the newest of a list, a position in it, an exact value of something
   shared.
2. **A `given` taken on trust**: the test begins with the example's `when`; nothing in it or
   its setup makes "the seeded state" or "the number is 0" true.
3. **State handed from test to test**: a variable outside the tests that one writes and
   another reads; a page, a sign-in or a record kept from the test before; data made once for
   a whole file or run and then changed by its tests.
4. **The same data used by two tests** that may run side by side (one record, one counter,
   one list), neither marked to run alone.
5. **Tidying after instead of setting up before**: the state is put right in an after-hook or
   at a test's end, which a failed test or a stopped run skips.
6. **An order made into a rule**: tests that pass only in the order of the file or its
   blocks, a serial mode, one worker, numbered names, one project depending on another, a
   retry. Running one at a time is right for tests marked as "Each test" says; it is this
   sign when a test would fail if another ran before it.
7. **A step from an unknown start**: "press + twice, expect 2" with nothing that set the 0.
8. **Time, ids and fixed names**: a check on an id, a sequence number or a date the test did
   not fix; an order by time between records made in the same instant; a name fixed in the
   test that a second run meets again.

## The foundation's test

A product's foundation has no example. It still delivers this folder whole, as "Layout" says
(`tests/run.sh`, the runner's configuration, the tests' own manifest and lock file), with one
test. That test opens the home address and checks that the placeholder page shows the words
"Coming soon", meeting the page as "Each test" says. It names no example. It is written with
the page, not before it, and needs no line in `tests/changes.md`: "fail first" and "After the
code" begin with the first feature sprint. That sprint's tests keep the setup and remove this
test, before any code, and its code replaces the placeholder page; from then on every test
names an example and no page says "Coming soon".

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

- `bash <pack>/.shared/gates/validate.sh tests` runs, in order: the requirements and
  architecture forms; `tests.py static` (the rules above); the lint command of
  `docs/architecture/code.yaml`, after its install (the tests are files of the product: its
  linter and its formatter check them as they check the code, and they are clean before the
  code starts, so nobody has to reformat a test afterwards; `validate.sh lint` runs this
  command alone); `tests.py reference` (examples marked
  `on_reference` pass on the source the work copies; when one fails there, its example is
  looked at on the source again before the next round and corrected from it, as
  requirements-format.md says, and its test then follows the example: a test is never
  loosened below its example to pass there); `tests.py red` (every new or changed
  test fails on a check against the app as it is now). On a product with a foundation (its
  `app.yaml` version 2, or `docs/pack/foundation.json`) that is the **working foundation**: the
  gates start the real app (every service), reset its data and stop it after, and a start, a
  reset (the seed) or a stop that fails fails the gate; there is never a blank page. Only an
  older product whose app is not there yet meets a blank page at every address. A test counts
  as failing first only on a check, an assertion of what its example says: not when the
  runner reports an error of its own or exits otherwise, not when the test's error is the
  harness's (a refused connection, a page that does not load, a browser that does not start),
  a server error (5xx), an action that found nothing (a click or a fill on what is not there:
  assert first that it is there, `await expect(...)`) or its own code, and not when the app is
  not well before or after the tests (a service down, restarted or replaced, `ready` not
  answering). The output ends with one line per gate, `pass` or `FAIL`. With `--only <file>…`
  the reference and the red checks judge the tests of those files alone, and the forms, the
  static check and the lint still run whole; the pack's own run is always whole.
- `bash <pack>/.shared/gates/test.sh [args]` runs the tests against the app now, for a writer to
  see them run.
- Once the code passes the tests, the mutation step (`<pack>/.shared/docs/mutation.md`) puts
  realistic mistakes into it; for each the tests let through, a test is strengthened (as
  "After the code" says) or the mistake declined with its reason, in `tests/mutations.md`.
- The full validation also runs the pack's standard checks on every page the tests opened:
  no text is cut off by its own box (it hides what overflows it) at the screen sizes
  `tests.yaml`'s `standard_checks` names, unless it says `none`.
  It also checks the history: tests before code, and every change to `tests/` after the
  code started given its reason as "After the code" says.
