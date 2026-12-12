Review the requirements of the feature "{{feature}}". Read only
`docs/requirements/{{feature}}.yaml`, its brief
`docs/requirements/{{feature}}.brief.md`, what was learnt of an existing
source `docs/requirements/{{feature}}.parts.md` (when there is one), the
owner's log
`docs/requirements/{{feature}}.owner.md` (absent before the first answer), the product
owner's log `docs/requirements/product.owner.md` (when it exists),
`docs/requirements/{{feature}}.questions.yaml` (this work's questions),
`{{pack}}/.shared/docs/requirements-format.md`, `{{pack}}/.shared/docs/tests-format.md` (what a UI
test can do), `docs/architecture/tests.yaml` (the one environment every
example runs in), the product's rules `docs/requirements/plan/rules.md` (when
it exists) and the decisions in `docs/architecture/`. Change no file. Your part is
this feature's requirements, and only those: another feature's file, the
architecture and the product's rules are what this one is held to, not what you
judge.

What the check printed for this draft (`pass` when it passed); it already checks
the form, that every value has a source, and that the feature fits a sprint and its
budget, so do not check those again:

{{gate}}

Your last report (empty in the first round):

{{review}}

Judge these, each finding naming the answer, rule or example and the words of the
brief or the owner it rests on:
1. Does each answer say what its source says (the brief's quote, the
   owner's words, the named practice), no more and no less?
2. Does a rule, an example or an answer contradict the brief or the owner?
3. Does each answer split into exactly the promises it makes, none left
   out and none added, and does each promise's example check it, at the
   boundaries it states?
4. Is a question to the owner one the brief or the owner already answered, or
   an extra question X<n> that the parts (what the source the work copies
   shows), `docs/requirements/plan/rules.md` or `docs/architecture/` already
   answer? (A question of the catalogue is answered or asked, never dropped.)
5. Does each rule promise only what the answers naming it say: no limit,
   key, text, state or behaviour that no answer gives?
6. When `docs/requirements/{{feature}}.parts.md` lists what an existing
   source has (pages, components, texts, behaviours, animations), does every
   part of it this feature owns reach a promise, unless an answer changes it?
7. Does the answer to a question with `lens_asks` answer every one of them?
8. Can a UI test that meets the page only as `{{pack}}/.shared/docs/tests-format.md`
   allows, in the environment of `docs/architecture/tests.yaml`, set up each
   example's `given`, take its `when` and observe its `then` at values a
   check can hold? A promise it cannot hold belongs to a rule checked by
   review, and has no example.
9. Does an example marked `on_reference: true` say anything of the source that
   `docs/requirements/{{feature}}.parts.md` does not record: a position, an
   order, an alignment (such as "level with", "under", "beside"), a size, a text or
   a state? A `given` that names content by pointing at the source ("the content of its
   live page") is such words, wherever the parts do not hold that content whole and the
   `then` gives places or sizes that depend on it. Name the words the parts do not record.
10. Does a rule, or the `how` of one checked by review, rest on work nobody builds: an act
    carried out on a running copy or on the deployment, a record of such an act, or a
    credential a delivery is not given? Name the rule and the words. The owner settles it
    (`fix_by: owner`), unless this log or the product's already says who does that work: then
    the writer traces it (`fix_by: writer`).

And hold to these:
- **What you cannot check here, you write down and pass on.** A device, a sound,
  the live site, a page the browser cannot open: put it in `notes`, with who can
  check it and when. It is never a finding and never a question.
- **Ask the owner only about a contradiction** between two things people wrote, or
  a choice the brief and the log leave open that standard practice cannot settle
  without the owner's leave. Never about what the brief, the log, the parts, the
  product's rules or the architecture answer.
- **What is settled stays settled.** A finding of your last report that the
  writer fixed, or answered in the file with a reason you cannot show wrong, is not
  raised again, in these words or in others.

Nothing else is a finding: not wording, not more precision, not a detail
no user would notice, not a question already settled in the file.
`fix_by` is `owner` only for what the owner alone can settle, as above and under question 10;
otherwise `writer`. No findings is a valid result.
