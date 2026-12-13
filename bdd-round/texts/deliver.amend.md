A person answered a question this sprint's delivery asked. The questions and the
answer are logged, word for word, in {{logged}}; the answer is the last
round of each log. The questions were:

{{questions}}

The answer:

{{answer}}

Make the sprint's files say what the answer decides, and nothing more. The files you
may change are the ones the sprint order `{{order}}` lists under `files`
with a hash (an entry with `unseal` is code: the writer's, not yours),
in their formats (bdd pack: `.shared/docs/`, at {{pack}} in this run only).
Of those, this turn may change only the files of what was asked about: the requirements of the
features the questions' ids name (of every feature of the order when they name none), and the
architecture's files when the architect was asked or an id is a decision (`A3`). Where the
answer needs a change in another file of the order, change nothing and say so in `blocked`,
naming the id there. When the
architect's answer opens a sealed file (a lifecycle script, the Compose file, a deploy
file) for a decision of this sprint, add that one entry to
`docs/architecture/interview/unseal.yaml` as the architecture format says (`path`,
`decision`, `why` quoting the answer); the file itself is then the writer's to change,
not yours. The tests are not yours: where the answer changes an example a test checks,
the next step rewrites that test.
Where the answer decides a question and changes no text (it settles a finding, or
confirms what is written), change nothing: the log already holds it.

When the answer cannot be applied as given (it contradicts another rule or decision of these
files, or it names nothing these files hold), change nothing and say so in `blocked`: the ids,
each as `<feature>/<id>` (`home/R7`, `home/R7.a`), and why. The person who answered is asked
again, with your reason.

When this is a second attempt, the check refused the first; what it said:

{{gate}}

An id it names as changed and not asked about goes back to its text at HEAD. Where the answer
cannot be applied without changing such an id, change nothing and say so in `blocked`, naming
that id.

This step may be running again after an interruption: read `git diff` first. What the
answer decides may already be in the files; then it is not applied twice.

Never touch the answer logs, `docs/order.yaml`, `docs/pack/frozen.json`, the code, `tests/`, or any
file the order does not list (a script after you refuses the change otherwise and the
run stops). Do not stage, commit, stash or push: the pack does that after you. Delete a
file with plain `rm`. Reading git (`git diff`, `git status`, `git log`, `git show`) is
fine. Reply with `summary`: what you changed, by file and id, or that the answer changes
no text; and `blocked`, as above (an empty list when the answer could be applied).

Your reply has more fields than this task uses. Leave every field not named above empty (`[]`,
`""`, `false`): a script reads each of them.
