#!/usr/bin/env bash
# Run the UI tests against the app, started on a free port as docs/architecture/app.yaml
# says; arguments go to Playwright. Run it in the project's checkout.
# Usage: bash <pack>/.shared/gates/test.sh [playwright args]
G="$(cd "$(dirname "$0")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
cd "$(git rev-parse --show-toplevel)" && exec python3 "$G/serve.py" test "$@"
