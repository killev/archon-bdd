Review the UI tests under `tests/` against the examples of
`docs/requirements/<feature>.yaml` for the features {{features}}, and the tests
format (bdd pack: `.shared/docs/tests-format.md`, at {{pack}} in this run only). Read
every file you need, with any command that only reads (cat, sed -n, grep, ls, git show,
git diff); change no file, and run nothing that writes, installs, builds or starts
anything. Reply `reviewed: true` when you read the tests and the examples; when you
could not, `reviewed: false` with `not_reviewed_reason` (empty when you reviewed),
never an empty list of findings for a review you did not do.

What the gates (`validate.sh tests`) said (one line per gate first, then the end of what
each printed; the whole is `{{artifacts}}/round/tests/gate.txt`):

{{gate}}

{{range}}

On a later round, your findings of the last round:

{{review}}

the writer's reply to each of kind `test`:

{{replies}}

The owner's answers stand: the last rounds of each feature's owner log
(`docs/requirements/<feature>.owner.md`).

Report only what is open now. A finding the writer fixed is gone. One the writer
declined is gone unless you show, for question 1, how a page that breaks the example
in a way a user would notice passes the test, for question 2, how a page that keeps
every example fails it, or, for question 4, the order, the earlier test or the
neighbour that makes it fail. One the owner answered goes as the answer says. A finding
still open keeps its id; a new one takes the next free `T<n>`. On a later round, raise
a new finding only on what changed since your last completed review (when the last
round says `reviewed: false`, review everything), in the tests or in the examples (an
answer of the owner may change an example).

Answer only these, each finding naming in `example_id` the example it is about
(`R3.a`), quoting in `example` the `then` it rests on and in `test` the line of the
test:
1. Does each test check what the `then` of every example it names says, at the
   boundaries the example states: not something else and not less, so that a page
   breaking the example in a way a user would notice could pass?
2. Does a test ask for something its example does not say, so that a page keeping
   every example could fail it?
3. Does a test meet the page in a way the tests format does not allow and the gates did
   not catch?
4. Can a test depend on another test, on their order or on what a run left behind? Read
   every test with the list "Signs that a test depends on another" of the tests format
   beside you, and look for each sign; do not wait for one to show itself. Each place
   you find is one finding: `test` holds the file and line, `what` says which sign it
   is and names the order, the earlier test or the neighbour that makes the test fail
   or pass wrongly.
These are of kind `test`. An example no test can check as written (it states nothing a
check could hold, a test cannot set up its `given` or take its `when`, or, for an
example marked `on_reference` whose test checks exactly what its `then` says, the
gates show the source does something else) is one finding of kind `example`, naming
it: the owner decides it. A test that fails on the reference because it checks more
or other than its example is of kind `test`, not this.

Not a finding: what the gates check (an example without a test, the ways of meeting
the page `tests.py static` refuses, failing first, the time budgets); whether a
cleverly broken page could still pass (the mutation step tries realistic mistakes in
the real code once it is written); a check sturdier than needed that asks for nothing
more; wording, structure or helpers, unless they are what question 4 asks about;
anything no user would notice. No findings is a valid result.
