The product owner answered on the UI tests of this sprint; the answer is logged, word
for word, in {{logged}} (the last round of each log). What they were asked:

{{questions}}

Their answer:

{{answer}}

Where the answer changes what an example says, or moves a promise to review
(`Tn: by review`), change `docs/requirements/<feature>.yaml` exactly so, as the
requirements format says (bdd pack: `.shared/docs/requirements-format.md`, at
{{pack}} in this run only): quote the owner's words from the log (`by: owner`); a
promise moved to review becomes a rule with `verify: review` and `how`, without the
examples it had; a part of that check only a person can make (a sound, a screen
reader's speech, a physical device) is a rule of its own, an operator check after
deployment. Where the answer is only about how a test checks an example, or keeps the
test as it is, change nothing: the log already holds it, and the test writer follows it.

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

Change only `docs/requirements/<feature>.yaml` of the features the answer is about.
Never touch the answer logs, `docs/order.yaml`, `docs/pack/frozen.json`, `tests/` or any
other file (a script after you refuses the change otherwise and the run stops). Do not
stage, commit, stash or push: the pack does that after you. Delete a file with plain
`rm`. Reading git (`git diff`, `git status`, `git log`, `git show`) is fine. Reply with
`summary`: what you changed, by file and id, or that the answer changes no text; and
`blocked`, as above (an empty list when the answer could be applied).

Your reply has more fields than this task uses. Leave every field not named above empty (`[]`,
`""`, `false`): a script reads each of them.
