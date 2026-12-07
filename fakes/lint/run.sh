# The pack lints clean: no new recursive delete, retry on a deterministic node, or bash block
# without set -euo pipefail outside fakes/lint-allow.txt.
python3 "$FAKES/lint-pack.py"
