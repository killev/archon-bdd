Write the UI tests of this sprint's features ({{features}}): one or more for every
browser-checked example of their `docs/requirements/<feature>.yaml`, and nothing else.
The tests format (bdd pack: `.shared/docs/tests-format.md`, at {{pack}} in this run
only) is the contract; read it first. `tests/` is there from the foundation, with its
setup: keep it, and add what these tests need. When the foundation's placeholder test
(the one that names no example) is still there, remove it: the format's "The
foundation's test" says why. Only on an older product with no `tests/` do you set the
folder up, as the format says.

The product's foundation is built and works: the gates start the real app (every
service of docs/architecture/app.yaml, its data as seeded when the run starts; each
test still sets up its own state, as the format says), and every new or changed test
must fail first on that working foundation, on a check: an assertion of what its
example's `then` says, not a page that does not load, a connection refused, a server
error or the test's own error. A test that passes there asks for nothing the sprint
builds; one that fails for any other reason proves nothing.

Read only this checkout's `docs/`, the pack's `.shared/docs/` and `tests/`, and the gates'
output named below (a context7
lookup apart). Never read the source of the pack's `.shared/gates/`: run
`bash {{pack}}/.shared/gates/validate.sh tests` and read what it prints. While you work,
`bash {{pack}}/.shared/gates/validate.sh tests --only tests/<file>` (one or more files) runs
the forms, the static check and the lint as always, and the reference and the red checks for
those files alone: it is shorter than the whole. The pack runs the whole after you: run the
whole yourself once at most, at the end. Change nothing outside `tests/`, and work only in this
checkout: never build or start the app, or anything standing in for it.

On a later round, what the gates said of the last round (one line per gate first, then
the end of what each printed; the whole is `{{artifacts}}/round/tests/gate.txt`):

{{gate}}

and what the review found (a finding of kind `test` is yours to settle; one of kind
`example` is the owner's):

{{review}}

The owner's answers stand; they are the last rounds of each feature's owner log
(`docs/requirements/<feature>.owner.md`). When an answer changed an example or moved
its promise to review, the requirements already say so: rewrite or remove its tests.
A test of an example marked `on_reference` that fails on the reference follows the
example as it stands; it is never loosened below its example to pass there.

Fix what the gates report. Settle each open finding of kind `test`: fix the test, or
decline the finding, saying why, when the test already checks what the example's `then`
says and asks for nothing more. Change nothing that no finding, answer or gate names.
An example a test cannot check as written (it states nothing a check could hold, or a
test cannot set up its `given` from what `docs/` records, take its `when` or observe its
`then`) is never bent to fit. Write its test as far as the example can be checked, and
list the example in `unchecked`, saying in `why` what is missing and where it would have
to be recorded: the owner is asked about it before any code is written. An example the
owner has answered (the owner's log) is not listed again: its test follows the answer.
Do not stage, commit, stash or push: the pack does that after you. Delete a
file with plain `rm`. Reading git (`git diff`, `git status`, `git log`, `git show`) is
fine.

Before you rely on how a call, a flag, a configuration key or a default of a library, a
framework, a CLI or a provider behaves, check it in context7 (the `mcp__context7__*` tools)
for the version this repository pins, whatever you write it into, a script under `ops/`
included. When those tools are not in your tool list or a lookup fails, go on and say in
your reply what you assumed; a lookup is never a reason to stop or to ask a person.

Reply with `replies`, one per open finding of kind `test`: its `id`, `done`
(fixed or declined) and `why`; `unchecked`, one per example no test can check as written:
its `example_id` (as the requirements write it, `R3.a`) and `why` (an empty list when there is none); and `summary`: what you
wrote or changed.

Your reply has more fields than this task uses. Leave every field not named above empty (`[]`,
`""`, `false`): a script reads each of them.
