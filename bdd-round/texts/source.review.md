Look at every example marked `on_reference: true` in
`docs/requirements/{{feature}}.yaml` on the source the work copies (the
`reference` of `docs/architecture/app.yaml`:
{{reference}}), the way a visitor meets it, and say whether the source
shows what it says. For each: set up its `given` (the window size it names, else
the one of `docs/architecture/tests.yaml`), take its `when`, and check every
position, order, alignment, size, text and state its `then` states.

Look with `python3 {{pack}}/.shared/gates/look.py page <path> <w>x<h> --out <file>`
(what a page shows once open: every visible part with its box from the page's top
left, written to a file under {{artifacts}} that you read), with `--touch` where the
`given` is a phone, and for what a page shows after an action (a press, a hover, a
key), with `python3 {{pack}}/.shared/gates/look.py run <script.cjs>`, your own script
written under {{artifacts}}; `python3 {{pack}}/.shared/gates/look.py` says how. Look
at each page and size once and judge every example on it from that. What was
measured already is in `docs/requirements/{{feature}}.parts.md`. Change no
file of this checkout, and install or run nothing but look.py and your scripts
through it.

For every example marked `on_reference: true`, once: `id`; `verdict`: `holds` when
the source shows what its `then` says, `differs` when it shows something else,
`not_seen` when the page could not be looked at (look.py says `"seen":false`) or its
`given` or `when` cannot be taken there; `seen`: what the source shows, every number
with its unit (`440 px`) and each relation the example states as a measured fact of
its own (`the side text's top is at 440 px, the heading's bottom at 392 px`), as a
requirement could quote it; `at`: the size and the path.
