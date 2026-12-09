The bdd pack: the bdd package's workflows (bdd-*, .bdd/, .pack/pack.yaml, .shared/gates/,
.shared/deploy/, .shared/docs/, .shared/tasks/, .shared/principles/, .shared/scripts/) and the
parts of Archon's SDLC pack they use.

Copied from coleam00/Archon v0.17.1 (commit 4bc397da7dd503be5de8822a6d868f394cacc205),
.archon/workflows/sdlc/, under its MIT licence (LICENSE-archon). What is still in the pack:

- `archon-implement/` (was `implement/`) and `archon-pr/` (was `pr/`): the folders renamed to
  their workflows' names; the files as before the rename (below);
- `bdd-deliver/commands/settle-threads.md` and `update-pr-body.md` (were
  `deliver/commands/settle-threads.md` and `update-pr-body.md`), changed (below);
- in `.shared/`: the modules checkout, git, identity, inputs, issue, pr, push, remote,
  review-comment and review-head, and the policy default ui-check (`.shared/policy/ui-check.md`).

Changed from the original:
- the project's policy folder is `.archon/bdd/policy/` instead of `.archon/sdlc/policy/`, in
  `.shared/policy/ui-check.md`; its "Browser tool" section is replaced by the project's own
  Playwright;
- `archon-implement/commands/implement.md` names the bdd pack's engineering.md beside the
  project's;
- `settle-threads.md` takes the sprint's task text and order in place of the work order, and a
  thread whose check no agent can make is settled with a reply naming who checks it and when,
  instead of becoming a question; `update-pr-body.md` no longer reads the review's coverage
  (`contract_left`) or dated rulings;
- `archon-pr/scripts/publish-pr.ts`: when the caller names the pull request to continue, that
  number decides; a `prepare` that declared none is overruled (with a note on stderr), one that
  declared another number is still refused (stage 3a, run ad99db4f: the model declared none for
  the ship's own draft, and the original refusal failed the run);
- `.shared/pr.ts`: one comment names the new path of `update-pr-body.md`;
- `.shared/outputs.generated.ts` is generated anew for this pack (`archon workflow types bdd`).
Every other copied file is as in the original.

Copied once and since removed (v4, the fork at the split): the workflow folders build-route
(archon-build), deliver (archon-deliver), investigate (archon-investigate), plan (archon-plan),
review (archon-review), simplify (archon-simplify) and triage (archon-triage-block); the modules
labels, outcomes, report, review-item, review-policy and scripts/report.ts; the policy defaults
discoveries, review-lens, rulings and triage. The pack's own reviewers (bdd-review-foundation,
bdd-review-sprint) and its delivery (bdd-deliver) replace them; their scripts were written for
this pack (`.shared/scripts/review-*.ts`, `.shared/bdd-review.ts`, `bdd-deliver/scripts/`), using
the kept modules above.
