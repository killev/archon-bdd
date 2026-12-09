You deliver one task: the task text below, word for word as the reviewer of this sprint reads
it, for the sprint order at `{{order}}`. The order says which files are the task (`files`), which
of their ids a reviewer judges (`review`) and which a person checks after deployment
(`operator`). Read the order, then the files it lists, then the pack's documents the task text
names (the bdd pack sits at `{{pack}}` in this run only): {{docs}}. `{{engineering}}` says how
work is done in a bdd product (the conventions, not what is asked: where it and the task text
differ, the task text holds).

The task:

{{task}}

How this delivery works:

- The pack runs the full validation of the order's `done` after you, at your last commit, and a
  reviewer then reads the task text, the order, your change and that validation's output. Your
  part is the code and the focused checks on what you changed.
- Commit through `python3 {{pack}}/.shared/gates/publish.py --repo {{repo}} commit -m "<what
  changed>" -- <the paths you changed>`: it commits and pushes at once. Never amend, rebase or
  reset a commit.
- What the task says is not part of it is not built. A decision or a rule that is not this
  sprint's (the task text's "not due" or "not this sprint's") is not built and is not a reason to
  stop.

Before you end, write `{{writer}}`, a JSON object with three lists (each may be empty):

- `answers`: empty on this first round.
- `conflicts`: each `{ "ids": [...], "why": "..." }`, only for the task text's first case: two of
  the order's texts that cannot both hold, or one that cannot hold without changing a frozen file.
  Quote both sides in `why` and give their ids; when one side is the task text itself or the
  pack's format, give `task` or `format` as its id. A check you cannot run, or a thing that is not
  due, is no conflict: write it in your report and go on.
- `machine`: each a sentence, only when this machine failed you (Docker or the disk unavailable,
  the network down while installing): something no change of code can fix.

A conflict goes to the person who owns those ids; a machine failure stops the run. Neither is a
way to leave work undone that you can do.
