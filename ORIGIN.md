The bdd pack: the bdd package's workflows (bdd-*, .bdd/, .pack/pack.yaml, .shared/gates/,
.shared/docs/) and the parts of Archon's SDLC pack they use.

Copied from coleam00/Archon v0.17.1 (commit 4bc397da7dd503be5de8822a6d868f394cacc205),
.archon/workflows/sdlc/, under its MIT licence (LICENSE-archon): the workflow folders
build-route (archon-build), deliver, implement, investigate, plan, pr, review, simplify and
triage (archon-triage-block), and in .shared/ the modules checkout, git, identity, inputs,
issue, labels, outcomes, pr, push, remote, report, review-comment, review-head, review-item,
review-policy, scripts/report.ts and the policy defaults discoveries, review-lens, rulings,
triage and ui-check. Nothing else of that pack was taken.

Changed from the original:
- the project's policy folder is `.archon/bdd/policy/` instead of `.archon/sdlc/policy/`, in
  plan/commands/plan.md, triage/commands/triage.md,
  review/commands/review-{code,docs,errors,seams,synthesize,tests,ux}.md,
  simplify/commands/simplify.md and .shared/policy/{discoveries,review-lens,rulings,triage,ui-check}.md;
- the bdd package's rules are part of the defaults: .shared/policy/ui-check.md (its "Browser
  tool" section replaced by the project's own Playwright), review-lens.md and rulings.md
  (the bdd lines appended);
- deliver/commands/ci.md names the bdd gates as the full validation under `ci: none`;
  archon-implement/commands/implement.md, plan/commands/plan.md, simplify/commands/simplify.md and
  review/commands/review-{code,docs,errors,seams,synthesize,tests}.md name the bdd pack's
  engineering.md beside the project's;
- review/archon-review.yaml: the three verifiers (verify-1..3) name their own alias first,
  `['@review-verify', '@reviewer', large]` instead of `['@reviewer', large]`, so a server can run
  them at another effort than the synthesis they check;
- .shared/outputs.generated.ts is generated anew for this pack (`archon workflow types bdd`).
Every other copied file is as in the original.
