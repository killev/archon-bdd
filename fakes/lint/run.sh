# The pack lints clean: no new recursive delete, retry on a deterministic node, or bash block
# without set -euo pipefail outside fakes/lint-allow.txt.
python3 "$FAKES/lint-pack.py"
# The reviewers' principles and inputs (fakes/lint-principles.py).
python3 "$FAKES/lint-principles.py"
# The pack's shape: no orphan workflow, the two branches' steps the same, every wait a loop's last
# step, child runs only for the feature interviews, no archon-* including a bdd-* (fakes/lint-shape.py).
python3 "$FAKES/lint-shape.py"
