The bdd pack: the bdd package's workflows (bdd-*, .bdd/, .pack/pack.yaml, .shared/gates/,
.shared/deploy/, .shared/docs/, .shared/tasks/, .shared/principles/, .shared/scripts/) and the
parts of Archon's SDLC pack they use.

Copied from coleam00/Archon v0.17.1 (commit 4bc397da7dd503be5de8822a6d868f394cacc205),
.archon/workflows/sdlc/, under its MIT licence (LICENSE-archon). What is still in the pack:

- `bdd-implement/` (was `implement/`, and `archon-implement/` until rc.19): copied from Archon's
  SDLC pack `implement/`; rc.19 moved its commits and push to the pack's `commit_round`
  (bdd-deliver) and renamed it `bdd-implement` (the folder, its workflow file and `name:`);
  `commands/implement.md` keeps its name; changed (below);
- `archon-pr/` (was `pr/`): the folder renamed to its workflow's name; the files as before the
  rename (below);
- `bdd-round/commands/settle-threads.md` (in `bdd-deliver/commands/` until rc.23) and
  `bdd-deliver/commands/update-pr-body.md` (were `deliver/commands/settle-threads.md` and
  `update-pr-body.md`), changed (below);
- in `.shared/`: the modules checkout, git, identity, inputs, issue, pr, push, remote,
  review-comment and review-head, and the policy default ui-check (`.shared/policy/ui-check.md`).

Changed from the original:
- the project's policy folder is `.archon/bdd/policy/` instead of `.archon/sdlc/policy/`, in
  `.shared/policy/ui-check.md`; its "Browser tool" section is replaced by the project's own
  Playwright;
- `bdd-implement/commands/implement.md` names the bdd pack's engineering.md beside the project's,
  and (rc.19) makes no commit and no push: the writer leaves its work in the files, a merge it
  starts is left for the pack, and the shared round's `commit` (rc.19 to rc.22: bdd-deliver's
  `commit_round`) commits and pushes the round's work after it (step 7, the sessions and the seam,
  "Not your job", the verdict, the merges); `bdd-implement.yaml`'s description and comment say so;
- `settle-threads.md` takes the sprint's task text and order in place of the work order, and a
  thread whose check no agent can make is settled with a reply naming who checks it and when,
  instead of becoming a question; `update-pr-body.md` no longer reads the review's coverage
  (`contract_left`) or dated rulings;
- `archon-pr/`: a script only. The model step `prepare` and its command `commands/pr.md` are gone,
  and the workflow takes what its caller holds (`repo`, `pull_request`, `branch`, `base`, `title`,
  `body`, `draft`, `publish_description`); `publish-pr.ts` continues a named pull request, reuses
  an open one for the branch, or opens one from the title and body file, and writes a non-empty
  `pr-description.md` as the description's section when allowed. In stage 3a the model in
  `prepare` declared no pull request for the ship's own draft (run ad99db4f) and gave three
  answers in three rounds (run 57f42aab); everything it decided is known to the ship
  (3a-analysis, change 1). An empty `repo` reads the checkout's `origin`, so Archon's own
  workflows that include archon-pr still load beside this pack's copy, which shadows theirs;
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
