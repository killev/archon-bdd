# Rulings

This is the bdd pack's default rulings document. A project
records the answers its maintainers have already given to questions plan and review
would otherwise stop on in its own `.archon/bdd/policy/rulings.md`, which adds to
this file: a node reads this default first and the project's file after it. One entry
per ruling: the question it settles, the answer, and the project document it rests on
when there is one.

## The bdd package's rulings

`<pack>` is the bdd pack's folder, two levels above this file (`<pack>/.shared/policy/`); in a run, `$PACK_DIR`.

- What `bash <pack>/.shared/gates/validate.sh` checks is settled by its result: a finding that only
  restates one of its checks is not a finding (`<pack>/.shared/docs/engineering.md`).
- A gap in the UI tests blocks only with the evidence `review-lens.md` names: a change run on
  the real page that breaks an example in a way a user would notice while every test
  passes. Without it, it is not a finding.
- The only test tagged with an example is never excess: every browser-checked example has a
  test (`<pack>/.shared/docs/tests-format.md`).
- A test corrected after the code, with a true reason in `tests/changes.md`, is a correction,
  not a defect (`<pack>/.shared/docs/tests-format.md`, "After the code").
- The requirements and the architecture (`docs/`, `.alint.yml`, the lint configuration) are
  the contract, frozen before the code: a finding that needs them changed is a question for
  the product owner or the architect (`ask`), never a correction.
