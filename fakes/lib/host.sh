#!/usr/bin/env bash
# Run one pack script against the fake host (fakes/lib/fake-host.py), as Archon would run it
# in a `script:` node, but with no Archon and no forge. For scenarios under fakes/run only.
#
#   FAKE_FORGE_STATE=<dir>/state.json fakes/lib/host.sh [-C <dir>] [-i name=value]... \
#       [-e NAME=value]... <script.ts> [script args...]
#
#   -C <dir>         run the script there (the checkout); default: the current folder
#   -i name=value    a workflow input, read by input('name') (INPUTS_NAME)
#   -e NAME=value    an engine variable, such as BASE_BRANCH or NODE_OUTCOMES_FILE
#   <script.ts>      relative to the pack ($PACK) unless absolute
#
# Defaults, all inside the state's folder: FAKE_FORGE_LOG=forge.log, ARTIFACTS_DIR=artifacts,
# TMPDIR=tmp (where archon:script writes its request files: the fake reads none elsewhere),
# WORKFLOW_ID=fake-run, PACK_DIR=$PACK. No INPUTS_* of the caller passes through.
# The script's stdout and stderr pass through; the exit status is the script's.
#
# archon-script.preload.ts beside this file is Archon's own archon:script module, written by
# `bin/archon script preload --out archon-bdd/fakes/lib/archon-script.preload.ts`; rewrite it
# after an Archon upgrade (`--check` says whether it is stale).
set -euo pipefail

LIB="$(cd "$(dirname "$0")" && pwd)"
: "${FAKE_FORGE_STATE:?host.sh: set FAKE_FORGE_STATE to the fake forge state file}"
: "${PACK:?host.sh: PACK is not set (run under fakes/run)}"
[[ -f "$FAKE_FORGE_STATE" ]] || { echo "host.sh: no state file $FAKE_FORGE_STATE" >&2; exit 2; }
STATE_DIR="$(cd "$(dirname "$FAKE_FORGE_STATE")" && pwd)"

cwd="$PWD"
inputs=()
engine=()
while (($#)); do
  case "$1" in
    -C) cwd="$2"; shift 2 ;;
    -i) inputs+=("$2"); shift 2 ;;
    -e) engine+=("$2"); shift 2 ;;
    --) shift; break ;;
    -*) echo "host.sh: unknown option $1" >&2; exit 2 ;;
    *) break ;;
  esac
done
(($#)) || { echo "host.sh: name the script to run" >&2; exit 2; }
script="$1"; shift
[[ "$script" = /* ]] || script="$PACK/$script"
[[ -f "$script" ]] || { echo "host.sh: no script $script" >&2; exit 2; }

# No input of the caller leaks into the script: only the ones named here.
while IFS= read -r name; do unset "$name"; done < <(compgen -e | grep '^INPUTS_' || true)

export FAKE_FORGE_STATE
export FAKE_FORGE_LOG="${FAKE_FORGE_LOG:-$STATE_DIR/forge.log}"
export TMPDIR="$STATE_DIR/tmp"
export ARTIFACTS_DIR="$STATE_DIR/artifacts"
export WORKFLOW_ID="fake-run"
export PACK_DIR="$PACK"
mkdir -p "$TMPDIR" "$ARTIFACTS_DIR"
ARCHON_CLI_COMMAND="$(python3 -c 'import json, sys; print(json.dumps(sys.argv[1:]))' "$(command -v python3)" "$LIB/fake-host.py")"
export ARCHON_CLI_COMMAND

for pair in ${inputs[@]+"${inputs[@]}"}; do
  name="${pair%%=*}"
  [[ "$pair" == *=* && -n "$name" ]] || { echo "host.sh: -i takes name=value, not $pair" >&2; exit 2; }
  var="INPUTS_$(printf '%s' "$name" | tr 'a-z-' 'A-Z_')"
  export "$var=${pair#*=}"
done
for pair in ${engine[@]+"${engine[@]}"}; do
  name="${pair%%=*}"
  [[ "$pair" == *=* && "$name" =~ ^[A-Z_][A-Z0-9_]*$ ]] || { echo "host.sh: -e takes NAME=value, not $pair" >&2; exit 2; }
  export "$name=${pair#*=}"
done

cd "$cwd"
exec "${BDD_BUN:-bun}" --preload "$LIB/archon-script.preload.ts" "$script" "$@"
