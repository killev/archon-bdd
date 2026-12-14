"""The pack lints clean, in four parts, run in order; the first that fails ends the scenario.

- fakes/lint-pack.py: no new recursive delete, retry on a deterministic node, or bash block
  without set -euo pipefail outside fakes/lint-allow.txt;
- fakes/lint-principles.py: the reviewers' principles and inputs;
- fakes/lint-shape.py: the pack's shape: no orphan workflow, the two branches' steps the same,
  every wait a loop's last step, child runs only for the feature interviews, no archon-*
  including a bdd-*;
- fakes/lint-stdout.py: every bash step that declares output_format begins `exec 3>&1 1>&2` and
  writes its result once, with `>&3`.

Before them, lint-pack.py's rule on the sentences rc.24 removed is proved on a small tree of its
own: each sentence is found under .shared/ and a bdd-*/ folder, also wrapped across two lines, in
either case; the same words in CHANGELOG.md, fakes/ or inside other words are not.
"""
import importlib.util
import os
import subprocess
import sys
import tempfile

FAKES = os.environ["FAKES"]

spec = importlib.util.spec_from_file_location("lint_pack", os.path.join(FAKES, "lint-pack.py"))
lint_pack = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lint_pack)
SENTENCES = {  # the old texts' words, one file each
    "deletes nothing": "A script creates and updates only what its record holds, deletes nothing.",
    "on the provider": "The build runs on the provider, never on this computer.",
    "unless-stopped": "services:\n  web:\n    restart: unless-stopped\n",
    "never ask it": "The pack's standards answer this; never ask it.",
    "written without asking": "What the pack's standards give is written without asking.",
}
with tempfile.TemporaryDirectory() as root:
    def put(rel, text):
        os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True)
        with open(os.path.join(root, rel), "w") as f:
            f.write(text)

    want = []
    for i, (words, text) in enumerate(SENTENCES.items()):
        line = text[:text.index(words)].count("\n") + 1
        put(f".shared/docs/s{i}.md", "First line.\n" + text)
        want.append((f".shared/docs/s{i}.md", words, line + 1))
        wrapped = text.replace(words, words.replace(" ", "\n  ", 1).upper()) if " " in words else text.upper()
        put(f"bdd-x/texts/s{i}.yaml", wrapped)
        want.append((f"bdd-x/texts/s{i}.yaml", words, line))
        for rel in ("CHANGELOG.md", f"fakes/s{i}.py", f"other/s{i}.md"):
            put(rel, text)
    put("bdd-x/clean.md", "It deletes nothingness; it ran upon the provider's word; never ask items; "
                          "unless-stopped-ish; written without askings.")
    got = [(p, " ".join(w.lower().split()), line) for p, _, w, line in lint_pack.removed_findings(root)]
    if sorted(got) != sorted(want):
        print(f"FAIL: lint-pack's removed sentences: found {sorted(got)}, want {sorted(want)}")
        sys.exit(1)
print(f"ok - lint-pack finds each of the {len(SENTENCES)} removed sentences, wrapped or not, "
      "and nothing outside .shared/ and bdd-*/", flush=True)
for lint in ("lint-pack.py", "lint-principles.py", "lint-shape.py", "lint-stdout.py"):
    rc = subprocess.run(["python3", os.path.join(FAKES, lint)]).returncode
    if rc != 0:
        sys.exit(rc)
