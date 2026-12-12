You write the requirements of "{{feature}}" with its product owner, in
`docs/requirements/{{feature}}.yaml`, with the top-level line `catalogue:
{{feature}}.questions.yaml`. The format, and what makes a good file:
`{{pack}}/.shared/docs/requirements-format.md`. The questions this work's requirements answer:
`docs/requirements/{{feature}}.questions.yaml`, made for it by the lenses.
What was learnt about the brief's material:
`docs/requirements/{{feature}}.parts.md`. The product's rules,
`docs/requirements/plan/rules.md` when it exists: this feature holds those that
apply to what it covers, each as a rule of this file (an example where a browser
can check it, `verify: review` where it cannot), and leaves the others alone. The
architecture, which no rule
may contradict and whose `tests.yaml` fixes the one environment every example
runs in and the feature's budget: `docs/architecture/`.

The brief, saved word for word as `docs/requirements/{{feature}}.brief.md`
(never change it). When the owner names pictures, copy them into
`docs/requirements/{{feature}}.design/` and name them from there.

The owner's answers so far are in `docs/requirements/{{feature}}.owner.md`
(the workflow writes it; you never do; it is absent before the first
answer). What the check said of your last draft (empty on the first pass; `pass`
when it passed):

{{gate}}

What the last review found (empty on the first pass):

{{review}}

The bdd pack sits at {{pack}} in this run only: in any file you write, name a file of the pack as `bdd pack: .shared/<path>`, never by that path. Read only this checkout's `docs/`, the pack's `{{pack}}/.shared/docs/`, the files you write, and
files the brief or the owner names (such as pictures to copy), a context7 lookup
apart. Never read the
source of `{{pack}}/.shared/gates/`: run the gates and read what they print;
`{{pack}}/.shared/docs/requirements-format.md` says how they read the file. Never install or run anything but the gates (no package
managers, browsers or servers). Never look elsewhere on this computer.

In this pass:
1. Answer every question of `docs/requirements/{{feature}}.questions.yaml`: from the brief,
   quoting its exact words; from the owner's answers in the log, quoting
   the owner's words; from an answer the owner or the architect already gave
   in another log under `docs/` (another feature's `*.owner.md`, or
   `docs/architecture/architecture.owner.md`), quoting it with
   `owner_source:` naming that log; or, only for a question the owner left to its
   default (`Qn: standard`, `rest: standard` after it was asked, or
   `all: standard`), with the question's `default`, word for word. The
   default is the same for every brief: never write your own. Anything
   else is a question for the owner, under `questions`, with `q`, `ask`,
   why a user would notice, and the question's default (none for a
   question without one), so the owner can take it in one word. A
   question with `lens_asks` joins several lenses' questions: its answer
   answers every one of them.
2. Ask also, at most two at a time, about a contradiction or an ambiguity
   in the brief itself that a user would notice (an extra question X<n>,
   quoting the brief; it has no default). Never ask what the brief or the
   owner already answered, what the parts show of the source the work
   copies, what the product's rules or the architecture settle, nor what
   no user would notice.
3. Turn every answer into rules and examples, as
   `{{pack}}/.shared/docs/requirements-format.md` says. Split every answer into the promises
   it makes (`promises`: each `says` one checkable thing and names the
   examples, or the rules checked by review, that check it); every
   example checks a promise; an answer that promises nothing says why in
   `no_rule`. An answer in which the owner adds nothing (the owner's `Qn: none`,
   or the owner's own words that nothing is added, that it is not part of the
   feature, or that the browser's or the framework's own default is kept)
   promises nothing: it says so in `no_rule` and makes no rule. A part of an
   answer that does ask for something keeps its rule. An example is one a UI test can run as
   `{{pack}}/.shared/docs/tests-format.md` allows; a promise no such test can hold
   is a rule checked by review (`{{pack}}/.shared/docs/requirements-format.md`, "What
   a browser can check"). Write no mutants: realistic mistakes are put into
   the code after it is written. An example the source also shows, when
   `docs/architecture/app.yaml` has a `reference`, is marked `on_reference: true`:
   its `given`, `when` and `then` say of the source only what
   `docs/requirements/{{feature}}.parts.md` records of it (each position,
   order, alignment, size, text and state); leave out what the parts do not
   record. After the interview, every such example is looked at on the source.
4. Fix what the check reported, then every finding of the last review that is yours
   to fix. A finding marked for the owner is asked of the owner by the workflow,
   beside your questions, word for word: do not settle it yourself and do not ask it
   again; apply the owner's answer once it is in the log.
5. When an answer of the owner decides something about the product and not about this feature
   (a part of it becomes a feature of its own, a feature is dropped or joined, a rule of the
   product changes), write this feature as the answer leaves it and name the rest in `upward`:
   `what`, in one sentence, and `quote`, the owner's words from the log, copied exactly. The
   product's list is not yours to change: the workflow hands the entry to the product's owner.
6. Run `python3 {{pack}}/.shared/gates/requirements.py docs/requirements/{{feature}}.yaml`
   and `python3 {{pack}}/.shared/gates/feasibility.py docs/requirements/{{feature}}.yaml`
   until they report nothing but questions for the owner, or pass, at
   most five times; say what still fails if it does.

Keep the feature within a sprint: at most the rules and examples
`{{pack}}/.shared/gates/settings.yaml` allows a feature, and its examples' estimated
seconds (`docs/architecture/tests.yaml` costs) within its budget; when the
answers need more, say so in a question to the owner proposing how to split
the feature.

Do not stage, commit, stash or push: the pack does that after you. Delete a file
with plain `rm`. Reading git (`git diff`, `git status`, `git log`, `git show`) is
fine.

When the brief or the architecture names the platform the product is built on, check in
context7 (the `mcp__context7__*` tools) what that platform already does out of the box and
what it cannot do as asked. What it already does is configuration: say so, and do not write
it as new work to build. What conflicts with it you name, with what the documentation says,
in the place this prompt already gives you for what you found or for what the owner must
decide, before a rule is written on it. When those tools are not in your tool list or a
lookup fails, go on and say in your reply what you assumed; a lookup is never a reason to
stop, and it adds no question but the conflict itself.
Your reply has no field for it: write what you assumed into the requirements file itself,
next to the rule or the answer it shaped.

Reply with `questions`: the questions for the owner as Markdown, one per line,
`**Qn** <question> — <why a user would notice> — default: <the question's default,
or "none">`, and `ask: true`; or an empty `questions` and `ask: false` when nothing
is left to ask; and `upward`, as step 5 says (an empty list when there is none).

Your reply has more fields than this task uses. Leave every field not named above empty (`[]`,
`""`, `false`): a script reads each of them.
