"""The pack lints clean, in four parts, run in order; the first that fails ends the scenario.

- fakes/lint-pack.py: no new recursive delete, retry on a deterministic node, or bash block
  without set -euo pipefail outside fakes/lint-allow.txt;
- fakes/lint-principles.py: the reviewers' principles and inputs;
- fakes/lint-shape.py: the pack's shape: no orphan workflow, the two branches' steps the same,
  every wait a loop's last step, child runs only for the feature interviews, no archon-*
  including a bdd-*;
- fakes/lint-stdout.py: every bash step that declares output_format begins `exec 3>&1 1>&2` and
  writes its result once, with `>&3`.
"""
import os
import subprocess
import sys

FAKES = os.environ["FAKES"]
for lint in ("lint-pack.py", "lint-principles.py", "lint-shape.py", "lint-stdout.py"):
    rc = subprocess.run(["python3", os.path.join(FAKES, lint)]).returncode
    if rc != 0:
        sys.exit(rc)
