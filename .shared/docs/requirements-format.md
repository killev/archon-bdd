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
  word. Every answer names its `rules`, or says in `no_rule` why none is needed. An
  answer in which the owner adds nothing (the owner's `Qn: none`, or the owner's own words
  that nothing is added, that it is not part of the feature, or that the browser's or the
  framework's own default is kept) promises nothing: it says so in `no_rule` and makes no
  rule. A part of an answer that does ask for something keeps its rule. The
  catalogue opens with up to two questions every such work is asked: whether what
  `<feature>.parts.md` records of a copied source stays as the source has it, and whether
  the product's rules (`plan/rules.md`) that apply hold; their answers authorise those
  rules, and a value they promise may come from the parts or `plan/rules.md`.
- **Every answer splits into its promises.** Each promise `says` one checkable thing and
  names the examples (or the rules checked by review) that check it. Every example
  checks at least one promise: a promise nobody checks is lost, and an example no
  promise asks for is an invented check. The gate refuses both.
- **When the work copies something that exists** (a site, an app), the source is the
  reference: `docs/architecture/app.yaml` names it (`reference`, the one place it is read
  from) and starts it, and an example it also shows is marked `on_reference: true`. Such an
  example says of the source only what `<feature>.parts.md` records of it, measured there
  (each position, order, alignment, size, text and state): a relation nobody measured is
  not written. A place or a size that depends on how long a text is holds only with that
  text on the page: the example's `given` names the content, and the parts hold it whole, so
  a test can set it up. Where the parts do not hold it, the example states what does not
  depend on it (the gap from the part above, the alignment, the order), with the numbers the
  parts give. The feature's pages are measured on the reference before anyone asks
  anything (`<pack>/.shared/gates/look.py`; every number with its unit, each relation an
  example could state as a fact of its own), and after the interview the checker of the other
  provider looks at every such example on the source; a script writes what it saw into the
  parts, section "Examples checked on the source" (each check after the earlier ones, nothing
  measured ever dropped), and counts what differs. An example the source contradicts is
  corrected by the writer from that record, asking no one, with only numbers the parts hold:
  - when every promise naming it belongs to an answer that keeps the source as it is (the
    question whether what the parts record stays as the source has it, or an answer whose
    `standard` is the parts), its `given`, `when` and `then` are rewritten to what the source
    shows, and it stays `on_reference: true`;
  - when an answer from the brief or the owner, or a product rule, gives it another
    behaviour (a fault of the source that is fixed), its words stand and `on_reference` is
    removed, naming that answer or rule with its words, which a script finds word for word.
  A rule's words and a promise that state the same thing are corrected with the example. The
  check is kept with the fingerprint of the examples it leaves, so a continued run does not
  look again at the same words; when the source cannot be looked at here (the pack's browser,
  the reference's first page) or no example could be, nothing is kept and the delivery's
  reference gate decides.
  Its tests must pass on the source as well (`tests.py reference`), so a test asking for
  what the source does not do is caught before anyone writes code for it; when one fails
  there, its example is looked at on the source again and corrected the same way, and a test
  is never loosened below its example to pass. With no `reference`, nothing is looked at,
  and once `docs/architecture/app.yaml` exists the gate refuses an example marked
  `on_reference`.
- **Every sentence of the brief is traced**: quoted (an exact phrase of it) by a rule's
  `source`, an answer, an `excluded` entry or a question.
- **A rule is one promise a visitor can see**, in EARS: `[While <state>, ][When
  <trigger>, | If <condition>, then | Where <feature>, ]the <page> shall <response>`.
  It says what the visitor meets, never how the page is built.
- **Examples are concrete and sit at the boundaries.** A rule over a range lists its
  `boundaries`; an example is *given* each of them (the state the action starts
  from), and one more is given a value inside. Never one per value.
- **Ids are unique across all features** (R1, R2, … continue from the last file).
- **No mutants.** Realistic mistakes are put into the real code after it is written, by
  the mutation step (`<pack>/.shared/docs/mutation.md`); a rule has none here.
- **What a browser can check.** An example is one a UI test can run as
  `<pack>/.shared/docs/tests-format.md` allows ("Each test"): its `given` a state the test can
  set up, its `when` an action the test can take, and its `then` what the test can
  observe, at values or boundaries a check can hold. A promise no such test can hold is
  a rule checked by review: `verify: review` and `how` it is checked, with no examples. Such are what a visitor hears; looking like something with no values given
  ("as the browser draws its own buttons"); an absolute over time no test can watch
  ("not even for a moment"); and how the work is built, started, served or documented.
  Or it is restated, with the owner's words or a named standard as its source, as what a
  test observes. One answer may so make two rules: the part a test observes, with its
  examples, and the part review checks.
- **A rule holds of the product as a commit has it.** A test, a reviewer reading the
  repository or running the work on this computer, or a person looking at the deployment can
  hold it. Work to be carried out on a running copy or on the deployment (content entered,
  data moved, an account made) is no rule: a sprint's delivery carries out none. The brief's
  sentence for it is traced by an `excluded` entry that quotes the owner's word on who does it
  (the product's log, `Work outside the sprints`), or, where the owner has not said, by a
  question. What the product must offer for that work is a rule like any other.
- **A promise only a person can observe** (what a screen reader says when listened to, how
  it is on a physical device, a figure that exists only on the live deployment) is checked in
  two parts. What a test or the review can establish stays an example or a `verify: review`
  rule. Only the person's observation is an operator check after deployment: a rule with
  `verify: review`, no examples, and a `how` that begins `operator check after deployment:`
  and says what the person does, its source the owner's words or a named standard. Missing
  tools, a browser the gates do not run, or a test not written do not make a promise one: it
  stays an example or a review rule. The delivery builds what the rule needs and lists the
  person's check in its pull request; that observation never blocks the delivery. A rule
  written before this form, or one whose `how` mixes the two, keeps its words: a step of its
  `how` only a person can carry out (listening to a sound or a screen reader's speech, a physical device, what exists only on the
  live deployment) is that person's observation all the same.
- **A promise a test cannot hold has no example.** An example and a rule checked by review
  may both hold one promise only when each checks a part the other cannot (the test
  browser makes no request for a tab icon; the reviewer reads that the page names one
  held inside it, so a real browser makes none either).
- **Details no visitor would notice are not rules**, and not questions.
- **A sprint starts from its requirements**: its ship takes the sprint order (`docs/order.yaml`)
  and commits and freezes every file it names before any test is written.
- **The requirements are gathered with the owner before the build**, by
  `bdd-sprint-requirements` (one `bdd-interview-feature` run per feature); the build starts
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
