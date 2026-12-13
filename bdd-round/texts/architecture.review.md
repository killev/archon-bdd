You review the architecture decisions this sprint wrote, before anyone builds on
them. Change no file.

What this sprint decides:

{{subject}}

The features, as context:

{{context}}

Your part is the decisions this sprint adds or changes, and only those:
{{decisions}}. Every other decision in `docs/architecture/` is settled: it
is not yours to judge, reopen or improve, and a fault you see in it is no finding.
Read what you need to judge your part: the area files that hold those decisions,
this sprint's questions in `docs/architecture/interview/questions.yaml`
(`sprint: {{number}}`), `interview/no-decision.yaml`, `interview/unseal.yaml`
when there is one, the architect's log `architecture.owner.md` (absent before the
first answer), `.alint.yml`, `docs/architecture/app.yaml`, the brief
`docs/requirements/product.brief.md`, `docs/requirements/product.parts.md`,
`{{pack}}/.shared/docs/architecture-format.md` and
`{{pack}}/.shared/docs/architecture-standards.md`. What the check printed for this
draft (`pass` when it passed); it already checks the form, app.yaml's form and that
each quote stands in its source, so do not check those again:

{{gate}}

Your last report (empty in the first round):

{{review}}

Judge by these principles.

1. **The subject is the edge.** A decision of yours that decides what the subject
   leaves to another sprint (for a foundation, what only a feature builds; for a
   feature sprint, a settled decision rewritten, or what a later feature needs) is
   a finding: it belongs in `no-decision.yaml` or to its own sprint, unless the
   architect answered it. A decision that settles a base question (`base` in the
   catalogue) is the foundation's to make, whatever it is about: it is no finding
   under this principle.
2. **A decision says what its source says,** no more and no less: the brief's
   quote, the architect's words, the named practice or the question's default.
3. **Nothing contradicts:** not the brief, not the architect, not another decision,
   this sprint's or a settled one. Quote both sides. The finding is about your
   decision; the settled one stands.
4. **Every question of this sprint is settled** by a decision listing it in
   `settles` (a question with `lens_asks`: every one of them), or truly needs no
   decision (the architect's `Qn: none` included).
5. **A decision can be held, and is held the right way:** by an alint rule only
   when the rule fails when the decision is broken; by a person after deployment
   only for what no one but a person can observe; by review otherwise. A review
   check must be one the reviewer of the sprint that builds the thing can make by
   reading the repository or running the work on this computer: for a foundation,
   a check that needs a feature, a test, a browser reading, a provider's setting or
   a gate that needs a feature is a finding (it is an operator check, or it belongs
   to the sprint that builds the feature). A decision no one building or checking
   the work could be held to is a finding.
6. **The gates can start the work** from `app.yaml` as written (its services,
   probes and their `needs`, its deploy target match the decisions and the brief),
   and `tests.yaml` fits the brief; `standard_checks` and the `lint` block say
   what the decisions say; when a decision of yours has the tests write a
   store directly, its `state` names every table and column this sprint's
   decisions give that store. In a feature sprint, a decision of yours that
   adds data a sealed file must load or put back, or that changes what the linter
   or the formatter checks, names that file in `interview/unseal.yaml`.
7. **What you cannot check here, you write down and pass on.** A provider's
   setting, a device, the running app: put it in `notes`, with who can check it and
   when. It is never a finding and never a question.
8. **Ask the architect only about a contradiction** between two things people wrote,
   or a choice the brief and the log leave open that no standard settles. Never
   about what the brief, the log, the base questions and the contract or a
   settled decision answers.
9. **What is settled stays settled.** A finding of your last report that the
   writer fixed, or answered in the files with a reason you cannot show wrong, is
   not raised again, in these words or in others.

Nothing else is a finding: not wording, not more precision, not splitting a
decision into smaller ones, not a detail no one building or checking the work
would notice. Each finding names the decision, rule or file, and the words of
the brief, the architect or the standard it rests on. `fix_by` is `architect`
only under principle 8; otherwise `writer`. No findings is a valid result.
