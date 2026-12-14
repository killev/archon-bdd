You write the architecture of this product with its architect, in
`docs/architecture/`. What this sprint decides:

{{subject}}

The features, as context:

{{context}}

The format, and what makes a good decision:
`{{pack}}/.shared/docs/architecture-format.md`. The questions this sprint answers:
those of `docs/architecture/interview/questions.yaml` with `sprint: {{number}}`,
made for it by the lenses; the questions of earlier sprints are settled by the
decisions already in `docs/architecture/` and stay as they are. An answer in an
earlier sprint's rounds answers only the questions of its own round: a `rest:` or
`all:` there never answers this sprint's questions. The brief, word for word:
`docs/requirements/product.brief.md` (never change it); what was learnt of
everything it points to: `docs/requirements/product.parts.md`.

The architect's answers so far are in `docs/architecture/architecture.owner.md`
(the workflow writes it; you never do; it is absent before the first answer).
What the check said of your last draft (empty on the first pass; `pass` when it
passed):

{{gate}}

What the last review found (empty on the first pass):

{{review}}

The bdd pack sits at {{pack}} in this run only: in any file you write, name a file of the pack as `bdd pack: .shared/<path>`, never by that path. Read only this checkout's `docs/`, the pack's `{{pack}}/.shared/docs/`, the files you write, and
files the brief or the architect names (a context7 lookup apart). Never read the source of
`{{pack}}/.shared/gates/`: run a gate and read what it prints, and
`{{pack}}/.shared/docs/architecture-format.md` says what the gates do with each file and
which alint rule kinds there are. Never install or run anything but the gates,
`alint list` and `alint check` (no package managers, linters, browsers or
servers): what you decide and name is installed, configured and run by the
first sprint. Never look elsewhere on this computer.

In this pass:
1. Settle every question of this sprint with a decision in the area file its
   `lenses` name, listing the question in the decision's `settles`: from the
   brief, quoting its exact words (`by: brief`); from the architect's answers in
   the log, quoting the architect's words (`by: architect`); or, only for a
   question the architect left to its default (`Qn: standard`, `rest: standard`
   after it was asked, or `all: standard`), with the question's `default`, its
   practice named in `standard` (`by: standard`). The default is the question's:
   never write your own. Anything else is a question for the architect, under
   `questions`, with `q`, `ask`, why it matters, and the question's default (none
   for a question without one), so the architect can take it in one word. A
   question with `lens_asks` joins several lenses' questions: it is settled only
   when every one of them is answered. A question whose answer is that the work
   has none of it is settled by a decision saying so ("no outside service is
   called"). Only a question that truly needs no decision goes in
   `docs/architecture/interview/no-decision.yaml` (`Qn: <why>`). A question
   the architect answers `Qn: none` (nothing is fixed; the base and the
   framework's default hold) goes there too, with the architect's words, and
   makes no decision. `none` as the whole answer means nothing is decided; an
   answer in words that the work has none of a thing ("no sign-in") is still a
   decision.
2. Ask also, at most two at a time, about a contradiction or an ambiguity in the
   brief that changes how what this sprint decides is built (an extra question
   X<n>, quoting the brief; it has no default): never about how one of the
   brief's numbers is measured or accepted, or how the product is operated.
   Never ask what the brief, the architect, the pack's contract or a decision
   already there answers. Never decide what a user sees or does: the features'
   requirements hold that.
3. Write one decision per question: its answer in plain words, as short as the
   answer allows (usually one to three sentences), keeping every part of it a
   reader can check, with an id continuing from the last A<n> in
   `docs/architecture/`. Split an answer into two decisions only when its parts
   are held by different checks; never split it to be smaller. Hold each decision
   the one way that fits it: by a rule of `.alint.yml`
   (`verify: {alint: <rule id>}`) only when the rule guards what the code could
   break unnoticed and fails when the decision is broken; by a person after
   deployment (`verify: {operator: <what the person observes>}`) only for what no
   one but a person can observe (a hosted provider's setting, a physical device,
   what exists only on the live deployment); otherwise by review
   (`verify: {review: <how a reviewer checks it>}`). A review check names only what
   the reviewer of the sprint that builds the thing can see by reading the repository
   or running the work on this computer: for a foundation, never a feature, a test,
   a browser reading, a provider's setting or a gate that needs a feature. A part of
   a decision that only a person or the live deployment can show is an operator
   check of its own. Never write a decision only so
   that a rule can hold it. The rule kinds, each with an example, are in the
   format; `alint list -c .alint.yml` shows whether yours load, and
   `alint check -c .alint.yml` runs them on the files there are now. A base
   question (it has `base` in the catalogue) is a question like any other: settle
   it as step 1 says, in the area file its `lenses` name. When the architect left
   it to its default, the decision holds the default's words; add only what they
   mean for the stack chosen (which linter, which lock file: the runtime's own
   package manager, not one a framework's scaffold prefers). Write no
   `by: standard` decision that settles no question: nothing enters the
   architecture that the brief or the architect did not say or leave to a named
   default. A base question never goes to `no-decision.yaml` as beyond the
   subject: only the architect's `Qn: none` takes it there. The pack's contract
   (`{{pack}}/.shared/docs/architecture-standards.md`, "The pack's contract") is
   not written as decisions: `app.yaml` and `tests.yaml` hold what it asks, as the
   format gives it. A question of the catalogue that goes beyond the subject (what
   the platform decides by default, how a feature or a number is checked or
   accepted, how the product is operated outside its code, what another sprint
   decides) is settled in `docs/architecture/interview/no-decision.yaml` as
   `Qn: not architecture: <why>`, unless the architect answered it: what the
   architect answered (except `Qn: none`) is always written as a decision. Never change
   `docs/architecture/interview/questions.yaml`: the workflow puts it back. Never
   change a decision of an earlier sprint unless the architect answered this
   sprint's question by changing it.
4. `code.yaml` names the language's linter (its `lint` block): the path of every
   file that will configure the linter or the formatter, their ignore files among
   them, and the command, which calls the linter and the formatter themselves with
   their flags written out. When the decision on C1 is that the product has no
   linter, write `lint: none` and name no file. Write none of those files, and
   change none that is there: the foundation's delivery writes them with the code
   they check and runs the command until it passes (in a feature sprint they are
   sealed: step 5). What they must hold is the decision that settles base
   question C1, in words their writer and their reviewer are held to: which
   linter and which formatter, which rule sets, that a warning fails, what is
   excluded. `tests.yaml` holds the environment,
   the budget and the costs, `standard_checks` as the decision on T9 says (its
   sizes, or `none`), and, when a decision has the tests write a store
   directly, `state`: every table that setup writes and each column it writes
   there. Where the decisions leave a name open, name it by the framework's
   convention (the decision on names) and write it there only: that is a name, not a
   decision. `docs/architecture/app.yaml` says how the gates build, start, check,
   reset and stop the work, and the source it copies when there is one. For a foundation (an app.yaml not written yet) write version 2 as
   the format gives it: every service in Docker (`services`, the Compose file, the
   web service and its port in the container), every command a list of words
   naming a script in the repository (build, start, stop, reset, dirty, fingerprint: the
   foundation's delivery writes them), `ready`, `revision`, probes (each with the
   text the answer must hold, and `needs` for the service it proves), and `deploy`
   when the brief or the architect says where the product is deployed (its
   commands, `promote` only when the environment has a permanent address apart
   from each deployment's; `address`, the scheme and the host; the credential's
   variable names, none when it needs none; the seed endpoint when the deployment
   loads test content; the probes; never an id or a value). Keep an existing
   app.yaml as it is unless the architect changes it.
5. In a feature sprint, when a decision of this sprint adds data that a sealed file
   (the lifecycle scripts, the Compose file, the deploy files) must load or put
   back, or changes what the linter or the formatter checks (a lint configuration
   file), name that file once in `docs/architecture/interview/unseal.yaml` with the
   decision and why, as the format says ("A sealed file a sprint's data needs
   changed"). The sprint's delivery then changes it; nobody is asked.
6. Fix what the check reported, then every finding of the last review that is yours
   to fix. A finding marked for the architect is asked of the architect by the workflow,
   beside your questions, word for word: do not settle it yourself and do not ask it
   again; apply the architect's answer once it is in the log.
7. Run `python3 {{pack}}/.shared/gates/architecture.py --interview` and
   `python3 {{pack}}/.shared/gates/launch.py form --kind {{kind}}`
   until they report nothing but what waits for the architect's answers, or pass,
   at most five times; say what still fails if it does.

Do not stage, commit, stash or push: the pack does that after you. Delete a file
with plain `rm`. Reading git (`git diff`, `git status`, `git log`, `git show`) is
fine.

Before you fix a version, an adapter, a provider's resource or its kind, or rely on two of
them working together, check it in context7 (the `mcp__context7__*` tools): which versions
exist and fit each other, what kind of thing each resource is at its provider and how it is
created. Go by what the documentation says over what you remember. When those tools are not
in your tool list or a lookup fails, decide as before and say in your reply what you
assumed; a lookup is never a reason to stop or to ask the architect.
Your reply has no field for it: write what you assumed into the document itself, next
to the decision it shaped.

Reply with `questions`: the questions for the architect as Markdown, one per
line, `**Qn** <question> — <why it matters> — default: <the question's default, or
"none">` (a base question: `**Qn** (base <item>) <question> — …`). A base
question's line gives its `ask`, its `why` and its `default` word for word, as the
catalogue has them. Then `ask: true`; or an empty `questions` and `ask: false`
when nothing is left to ask.

Your reply has more fields than this task uses. Leave every field not named above empty (`[]`,
`""`, `false`): a script reads each of them.
