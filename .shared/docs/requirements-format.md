# Requirements format

What the project promises a visitor, one file per feature: `docs/requirements/<feature>.yaml`,
beside the brief it came from, `docs/requirements/<feature>.brief.md` (the task's text,
word for word). They live with the code and change with it: a change of behaviour
starts here. `<pack>/.shared/gates/requirements.py` checks their form; review checks what they mean.

```yaml
feature: counter
brief: counter.brief.md
catalogue: counter.questions.yaml # the questions this work answers (made by the lenses), or none
budget: {suite_seconds: 60, test_seconds: 15}   # this feature's share of the UI tests' time
rules:
  - id: R2
    source: ["a − button that takes one away", "the number never goes below 0"]
    rule: "When the visitor presses −, the page shall show the count less one, and 0 at 0."
    boundaries: [0]
    examples:
      - {id: R2.a, given: "the count is 2", when: "the visitor presses −", then: "the count is 1"}
      - {id: R2.b, given: "the count is 0", when: "the visitor presses −", then: "the count is 0", on_reference: true}
    mutants:
      - id: R2.m1
        breaks: R2.b
        class: boundary
        route: /                    # the page it changes; / when left out
        sees: "− at 0 shows -1"
        inject: |
          <script>M.afterPress('−', before => { if (before === '0') M.status().textContent = '-1'; });</script>
  - id: R9
    source: ["It runs locally"]
    rule: "The page shall be served from this computer only."
    verify: review
    how: "the start command binds 127.0.0.1"
answers:                          # one or more per question of the catalogue
  - q: Q4
    by: brief
    quote: "the number never goes below 0"
    answer: "0 is the lower limit: − at 0 leaves 0, and − still takes one away above it"
    promises:                       # each checkable thing the answer promises, and what checks it
      - {says: "− at 0 leaves 0", examples: [R2.b]}
      - {says: "− above 0 takes one away", examples: [R2.a]}
  - {q: Q9, by: standard, standard: "WCAG 2.2 SC 4.1.3 Status Messages", answer: "each new count is announced", promises: [{says: "each new count is announced", examples: [R5.a]}]}
  - {q: Q20, by: owner, owner: "Q20: nothing else changes", answer: "nothing outside counter/ and the README changes", promises: [{says: "only counter/ and the README change", examples: [R9]}]}
owner_log: counter.owner.md       # the owner's answers, word for word, written by the requirements workflow
excluded:
  - {quote: "…", why: "…"}
questions: []
```

## What makes a good file

- **Every question of `questions.yaml` is answered**, whatever the brief says, so a short
  brief and a long one end in the same requirements. An answer comes from the brief
  (`by: brief`, its exact words in `quote`), from the product owner (`by: owner`, the
  owner's words as they stand in `owner_log`), or from standard practice (`by:
  standard`, the practice named in `standard`), which only the owner can choose: by
  answering `Qn: standard`, or `rest: standard` / `all: standard`. Until then the
  question is asked: it stands under `questions` with `q`, `ask`, why a visitor would
  notice, and the standard answer (`default`, `standard`) the owner can take in one
  word. Every answer names its `rules`, or says in `no_rule` why none is needed. The
  catalogue opens with up to two questions every such work is asked: whether what
  `<feature>.parts.md` records of a copied source stays as the source has it, and whether
  the product's rules (`plan/rules.md`) that apply hold; their answers authorise those
  rules, and a value they promise may come from the parts or `plan/rules.md`.
- **Every answer splits into its promises.** Each promise `says` one checkable thing and
  names the examples (or the rules checked by review) that check it. Every example
  checks at least one promise: a promise nobody checks is lost, and an example no
  promise asks for is an invented check. The gate refuses both.
- **When the work copies something that exists** (a site, an app), the source is the
  reference: `docs/architecture/app.yaml` starts it, and an example it also shows is marked
  `on_reference: true`. Its tests must pass on the source as well, so a test asking
  for what the source does not do is caught before anyone writes code for it.
- **Every sentence of the brief is traced**: quoted (an exact phrase of it) by a rule's
  `source`, an answer, an `excluded` entry or a question.
- **A rule is one promise a visitor can see**, in EARS: `[While <state>, ][When
  <trigger>, | If <condition>, then | Where <feature>, ]the <page> shall <response>`.
  It says what the visitor meets, never how the page is built.
- **Examples are concrete and sit at the boundaries.** A rule over a range lists its
  `boundaries`; an example is *given* each of them (the state the action starts
  from), and one more is given a value inside. Never one per value.
- **Ids are unique across all features** (R1, R2, … continue from the last file).
- **A mutant is a realistic mistake a visitor would notice**, one to three per rule,
  each breaking one of the rule's own examples. Its `inject` is HTML that the gates add
  before `</body>` of every page the app serves (through a proxy, whatever the app is
  built with): a `<script>` or a `<style>`; `route` names the page it is about (/ when
  left out). Scripts use `M` (<pack>/.shared/gates/mutant-helpers.html)
  to find the page's parts by role, name and text. One element (or undefined):
  `M.button('+')` (the button with that accessible name), `M.status()`, `M.heading()`.
  Every match, as an array: `M.role('main')`, `M.all('css selector')`. About an element:
  `M.name(el)` (its accessible name), `M.text(el)` (what it shows). When: `M.ready(fn)`
  (after load), `M.afterPress(name, before => …)` (after the page handled a press;
  `before` is what the status showed before it). A mutant never needs one value of
  many (no "wrong at 5" unless 5 is an example). A mutant of a class a visitor sees at
  load (initial-state, layout, style, text, accessibility, health) must change what the
  page shows half a second after it loads; one that changes nothing then is refused as
  not firing.
- **Classes of mutants:** boundary, initial-state, wrong-step, ignored-input,
  extra-input, persistence, layout, style, accessibility, text, health.
- **What a browser can check.** An example is one a UI test can run as
  `<pack>/.shared/docs/tests-format.md` allows ("Each test"): its `given` a state the test can
  set up, its `when` an action the test can take, and its `then` what the test can
  observe, at values or boundaries a check can hold. A promise no such test can hold is
  a rule checked by review: `verify: review` and `how` it is checked, with no examples or
  mutants. Such are what a visitor hears; looking like something with no values given
  ("as the browser draws its own buttons"); an absolute over time no test can watch
  ("not even for a moment"); and how the work is built, started, served or documented.
  Or it is restated, with the owner's words or a named standard as its source, as what a
  test observes. One answer may so make two rules: the part a test observes, with its
  examples and mutants, and the part review checks.
- **A promise a test cannot hold has no example.** An example and a rule checked by review
  may both hold one promise only when each checks a part the other cannot (the test
  browser makes no request for a tab icon; the reviewer reads that the page names one
  held inside it, so a real browser makes none either).
- **Details no visitor would notice are not rules**, and not questions.
- **A feature gathered now and built later** says `status: deferred`; the gates hold
  its tests and mutants back until the work that builds it sets it `active`.
- **A sprint starts from its requirements**: `bdd-ship` merges the sprint ticket's
  deltas into `docs/requirements/`, sets its features `active`, and commits them before
  any test is written.
- **The requirements are gathered with the owner before the build**, by
  `bdd-requirements` (one `bdd-requirements-feature` run per feature); the build starts
  from them and never decides for the owner.
- **An answer given elsewhere counts.** An answer the owner or the architect already gave
  for another feature or the architecture is quoted from that log with `owner_source:
  <path of that log, relative to this file>` beside `owner:`; it is not asked again.


## How the gates read it

Everything a writer needs from the gates is here; their source is not to be read.

- **Quotes** are compared after normalising both sides: every run of whitespace becomes
  one space, `**` and backticks are dropped, case is ignored, ends are trimmed.
- **Ids** of rules and examples are unique across every `docs/requirements/*.yaml`: continue
  from the highest one any feature uses.
- **Cost.** An example may name its `kind:`, one of the `costs` of
  `docs/architecture/tests.yaml`; without one it costs `default`. `feasibility.py` adds a
  feature's browser-checked examples up and refuses a total over its budget.
- **One environment.** An example whose `given` speaks of an environment or environment
  variable, a key being set or missing, a secret, a variable, or the app (re)started with
  something is refused unless its rule is checked by review (`verify: review`).
