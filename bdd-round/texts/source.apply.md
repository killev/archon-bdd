The source check looked at every example marked `on_reference: true` of
`docs/requirements/{{feature}}.yaml` on the source the work copies. What it
saw is in `docs/requirements/{{feature}}.parts.md`, section "Examples checked
on the source", and here:

{{review}}

When this is a second attempt, the checks refused the first; what they said:

{{gate}}

Correct each example that `differs`, as `{{pack}}/.shared/docs/requirements-format.md`
says ("When the work copies something that exists"):
- when every promise that names it belongs to an answer that keeps the source as
  it is (the question whether what the parts record stays as the source has it,
  or an answer whose `standard` is the parts), rewrite its `given`, `when` and
  `then` to what the source shows, using only numbers that are word for word in
  the parts, keep `on_reference: true`, and correct the rule's words and any
  promise that state the same thing, keeping the owner's quotes and the answers'
  choices;
- when an answer from the brief or the owner, or a rule of
  `docs/requirements/plan/rules.md`, gives it a behaviour other than the source's
  (a fault of the source that is fixed), keep its words, remove `on_reference`,
  and name it under `unmarked` with `by` (the answer or rule) and `quote` (its
  words, copied exactly).
Ask no one: both are settled already. Leave an example that holds or was not seen
as it is, and change nothing else. Reply with `rewritten` (ids) and `unmarked`. Run
`python3 {{pack}}/.shared/gates/requirements.py docs/requirements/{{feature}}.yaml`
until it passes. Read only this checkout's `docs/` and `{{pack}}/.shared/docs/`;
never edit the parts or the owner's log; install or run nothing else. Do not stage,
commit, stash or push: the pack does that after you. Delete a file with plain `rm`.
Reading git (`git diff`, `git status`, `git log`, `git show`) is fine.

Your reply has more fields than this task uses. Leave every field not named above empty (`[]`,
`""`, `false`): a script reads each of them.
