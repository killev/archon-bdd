Propose the features of this product, or revise them. Read
`docs/requirements/product.brief.md`, `docs/requirements/product.parts.md`, and the
product owner's answers so far, word for word, in
`docs/requirements/product.owner.md` (the workflow writes it; you never do; it is
absent before the first answer). The owner's last answer (empty when the owner was not
asked in the last round; the one word `approve` ends the interview, so here it says
what to change; when it asks for no change, as "approved" or "ok" would, change nothing
because of it):

{{answer}}

What the shape check said of your last list (empty on the first pass; `pass` when it
passed):

{{gate}}

What the last review found (empty on the first pass):

{{review}}

The features are specified, built and shipped one sprint after another, one to
three features a sprint. Before them the product gets its foundation: a sprint
with no feature, the running skeleton every feature is built on. The foundation is
not a feature: do not list it. Split by these principles:

1. A feature is a vertical slice a user (a visitor, an editor, another system)
   can see working on its own: one or more parts of product.parts.md, never a
   layer or a technical task.
2. The first feature is the first page a visitor sees working, the one at the home
   address (`/`), built on the foundation in place of its placeholder: one
   complete page, deployed, with its edit-publish-render loop and the frame every
   page shares; the content model and any import only as far as that page
   needs. No more.
3. Then what the brief says matters most, in its order, always after the
   features a feature really depends on. A preferred order is not a dependency:
   keep `depends_on` to what cannot work without the other.
4. Each feature can be shown working alone: its main links lead to pages that
   work (a list of cards comes with, or after, the pages the cards open).
5. Every behaviour has exactly one owning feature. Qualities every page must have
   (speed, search engines and AI crawlers, accessibility, the screen sizes,
   fidelity of look and motion to a source, fixing faults of a source) are not
   features: write them once in `docs/requirements/plan/rules.md`, one sentence
   each, as acceptance conditions every feature's requirements hold from the
   first feature on. Only a quality with its own visible deliverable (a
   sitemap.xml, a robots.txt, an API or MCP endpoint, an address list kept
   working) is a feature, and then a small one. Work the brief asks someone to
   carry out on a running copy or on the deployment (content entered, data moved,
   an account made) is neither: a sprint delivers code, held by its tests, its
   review and the gates, and carries out no such work. Write it in no rule and no
   scope; list it for the owner, as below.
6. Find out early what spans the whole product (the addresses that must keep
   answering, where sources disagree) and check the whole product again at the
   end.
7. Sizes are similar and each fits one sprint (`{{pack}}/.shared/gates/settings.yaml`
   caps the rules and examples of a feature): split a big interaction bundle;
   do not make a feature of a tiny control.
8. Every part of product.parts.md belongs to exactly one feature or to the rules;
   name the parts each feature covers (`parts`).
9. Decide nothing the brief leaves open: no product decision is made while
   splitting; an open question stays open for the feature's requirements.

Write `docs/requirements/plan/features.yaml`:

```yaml
features:
  - id: counter            # lowercase words joined by hyphens, unique
    title: "The counter page"
    scope: "What it covers, in the owner's words where they gave them."
    parts: ["§4.1"]        # the parts of product.parts.md it covers
    depends_on: []         # ids of features that must be delivered first
    estimate: { examples: 30, seconds: 45 }
```

and `docs/requirements/plan/rules.md`. Apply every change the owner asked for, word
for word where they gave words: what the owner decided about the list is settled,
and no review finding overrides it. Fix what the check reported, then every finding
of the last review marked for you. Do not stage, commit, stash or push: the pack
does that after you. Delete a file with plain `rm`. Reading git (`git diff`,
`git status`, `git log`, `git show`) is fine.

When the brief or the architecture names the platform the product is built on, check in
context7 (the `mcp__context7__*` tools) what that platform already does out of the box and
what it cannot do as asked. What it already does is configuration: say so, and do not write
it as new work to build. What conflicts with it you name, with what the documentation says,
in the place this prompt already gives you for what you found or for what the owner must
decide, before a rule is written on it. When those tools are not in your tool list or a
lookup fails, go on and say in your reply what you assumed; a lookup is never a reason to
stop, and it adds no question but the conflict itself.

Reply with `questions`: the list as a Markdown table (id, title, scope, depends on,
estimate) for the owner to approve, then the rules as a short list, then, when the
brief asks for any, "Work outside the sprints": each such piece of work with the
brief's words, for the owner to say who carries it out and when. What a feature must
offer for that work (a model for the content, an API, a key's rights) stays in that
feature's scope.

Your reply has more fields than this task uses. Leave every field not named above empty (`[]`,
`""`, `false`): a script reads each of them.
