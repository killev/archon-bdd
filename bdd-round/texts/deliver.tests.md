An answer during this sprint's delivery changed these rules: {{reopened}}. The requirements
already say so; the answer is in {{logged}}, word for word. Rewrite each test that checks an
example of one of these rules whose words changed, so that it checks the example as it now
stands, as the tests format says (bdd pack:
`.shared/docs/tests-format.md`, at {{pack}} in this run only; "After the code"), and give each
test you change its line in `tests/changes.md`. Change no other test and nothing outside
`tests/`.

The code may not meet the changed example yet: that is the code writer's next turn. Do not
change the code, and never build or start the app. Run `python3 {{pack}}/.shared/gates/tests.py
static` and read what it prints; what the checks said of a first attempt, when this is a
second:

{{gate}}

Do not stage, commit, stash or push: the pack does that after you. Delete a file with plain
`rm`. Reading git (`git diff`, `git status`, `git log`, `git show`) is fine. Reply with
`summary`: the tests you changed, by title, or that no test checks an example whose words changed.

Your reply has more fields than this task uses. Leave every field not named above empty (`[]`,
`""`, `false`): a script reads each of them.
