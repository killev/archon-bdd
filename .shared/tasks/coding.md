# The task: this sprint's features

This text is given word for word to the one who writes the code and to the one who reviews it. It
says what is asked. The order (`order.yaml`) says which sprint and which features. The pack's
formats (bdd pack: `.shared/docs/requirements-format.md`, `.shared/docs/architecture-format.md`,
`.shared/docs/tests-format.md`) are the fixed documents both read with it.

Deliver the code of the features the order lists under `features`.

What the order's lists mean here:

- `files`: what this sprint adds or changes. The task is in them, and only this much of them:
  every rule and example of this sprint's features, and every decision of the architecture this
  sprint adds or changes. A decision or a rule that was there before this sprint is the base.
- `review`: the rules and decisions of this sprint a reviewer judges, each as its `how` or its
  `verify` says. `operator`: those a person observes after deployment; they are built here like any
  other, and only that observation is left to the person.
- The product's rules (`docs/requirements/plan/rules.md`) reach this sprint through its features'
  requirements, which hold the ones that apply. They are not a second list to build or judge
  against.

How the work stands:

- **The tests come first.** The sprint's UI tests under `tests/` were committed before the code:
  the code makes every one of them pass. A test that is wrong may be corrected alone, with its
  reason in `tests/changes.md`, as the tests format says; never so that it passes while its example
  still asks for what failed.
- **What earlier sprints made work keeps working.** The foundation and the features already merged
  are the base: the change may use them and must not break them. The validation runs their tests;
  that is the proof. The base is not rebuilt and not judged again.
- **The product issue is context.** Its parts owned by other features
  (`docs/requirements/plan/features.yaml`) belong to the sprints that deliver them.

Fixed by the pack, the same for every product:

- the foundation's interface keeps answering as the architecture format says: `ready`, `revision`,
  the seed endpoint with its key, the lifecycle scripts. With this sprint's data in place, the seed
  still loads a known state and `reset` still puts it back;
- the foundation's placeholder does not outlive a feature sprint. When the page at the home
  address (`/`) is still the placeholder that says "Coming soon", this sprint replaces it:
  with the feature's page when one of the sprint's features is built at that address, else
  with the smallest page of the product's own (its name is enough), so that the app opens on
  the product. That page asks for no example and no test, and nothing more is built on it;
- the lifecycle scripts, the deploy scripts (`ops/deploy/*`, which create or change only the
  product's own resources and delete nothing: the format's `deploy`), the deploy files and the
  linter's and the formatter's configuration (`lint.config`) were sealed by the foundation and
  are frozen with the architecture. A sealed file this sprint's data or one of its decisions
  needs changed is listed in the order's `files` as `{path, unseal: <decision>}`: that file
  may be changed, as far as that decision needs and no further. Any other sealed file is frozen:
  when the sprint cannot be built without changing one, that is a contradiction (below). It is
  not worked around;
- `tests/mutations.md` is the mutation step's record. A test it strengthened that fails shows a
  fault in the code: the code is fixed, not the test;
- `docs/pack/frozen.json` is written by the pack: never the writer's to write, never the
  reviewer's to judge.

Not part of this task:

- other features, their requirements and their tests;
- changing the requirements or the architecture: they are frozen;
- deploying, any provider command, any credential.

When something cannot be done as written, it is one of three things, and only the first is a
question for a person:

- **A contradiction**: two of the sprint's rules or decisions cannot both hold, or one cannot hold
  without changing a frozen file or a test whose example still stands. It goes to a person, with
  both quoted and their ids; who is asked follows from the ids. Neither is changed here.
- **Not this sprint's**: it belongs to another feature or to the base. It is said once and left.
- **Not checkable here**: the thing is built, and proving it needs what nobody in this sprint has
  (a person's eyes or ears, a device, the provider's settings). It is written down with who can
  check it and when. It stops nothing.

Done is the pack's validation in the order's `done` mode passing at the head, and every rule and
decision in the order's `review` met. The validation ends with the launch check (the app built
from the files the commit holds, with nothing git ignores among them) and, when `app.yaml` has
`deploy`, the rehearsal on the test environment; what fails there is fixed like any gate. The
pack runs the validation and gives its output to the writer and the reviewer; neither of them
deploys or repeats the rehearsal. The `operator` list never blocks.
