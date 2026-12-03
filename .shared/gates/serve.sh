#!/usr/bin/env bash
# Start the app (or the reference) as docs/architecture/app.yaml says, on a free port;
# prints its address and runs until Ctrl+C, stopping everything it started. Run it in the
# project's checkout. Usage: bash <pack>/.shared/gates/serve.sh app|reference
G="$(cd "$(dirname "$0")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
cd "$(git rev-parse --show-toplevel)" && exec python3 "$G/serve.py" "${1:-app}"
