#!/usr/bin/env bash
# The project's full validation, and its gates one at a time (<pack>/.shared/docs/README.md),
# bound to the sprint's kind: the caller says which kind of sprint the tree is, never inferred.
# A coding sprint:
#   <pack>/.shared/gates/validate.sh requirements   the form of docs/requirements/*.yaml and of
#                                            docs/architecture/*.yaml (before the
#                                            foundation has built the lint configuration)
#   <pack>/.shared/gates/validate.sh tests          the above, then the tests before the code:
#                                            examples named, public interface only, the
#                                            lint command of docs/architecture/code.yaml
#                                            (after its install: the tests are files of the
#                                            product, held by its linter), the tests of
#                                            the source's examples passing on the
#                                            reference, and every new or changed test
#                                            failing on a check
#   <pack>/.shared/gates/validate.sh tests --only tests/<file>...
#                                            the same, but the reference and the red
#                                            checks judge the tests of the named files
#                                            alone (the forms, the static check and the
#                                            lint still run whole): the tests writer's
#                                            shorter run while it works; the pack's own
#                                            run never passes --only
#   <pack>/.shared/gates/validate.sh all [--allow <path>]...
#                                            the full validation: the requirements, the
#                                            architecture (its form, app.yaml's form, then
#                                            `alint check`), the lint command of
#                                            docs/architecture/code.yaml (after its install,
#                                            when it names one), the tests' form, the tests of
#                                            the source's examples on the reference, every test
#                                            passing within budget, the pack's standard checks
#                                            on every page the tests opened, the history, every
#                                            feature the base recorded still recorded, the
#                                            launch check when the base has a version 2
#                                            foundation (with its home page no longer the
#                                            foundation's placeholder: launch.py local
#                                            --no-placeholder), and the frozen set unchanged
#                                            but the paths named after --allow (the sealed
#                                            files the sprint order unseals for this sprint's
#                                            data), and, when the order unseals a deploy
#                                            script or a file one sources, the word gate of
#                                            the deploy scripts (launch.py deploy-words) and
#                                            their run with no network (launch.py
#                                            deploy-offline: each exits 2)
#   <pack>/.shared/gates/validate.sh lint           only the lint command (after its install)
# A foundation sprint (a product's first: no feature):
#   <pack>/.shared/gates/validate.sh foundation [--allow <path>]...
#                                            the architecture (its form, app.yaml version 2
#                                            complete, `alint check`), the lint command, the
#                                            tests' form with at least one test (tests.py static
#                                            --foundation: the placeholder page's), that test
#                                            passing against the started app and the standard
#                                            checks on its page (tests.py final), the
#                                            foundation's history (architecture first, no
#                                            feature), the launch check (launch.py local), the
#                                            word gate of the deploy scripts (launch.py
#                                            deploy-words: nothing in them deletes), their
#                                            run with no network (launch.py deploy-offline:
#                                            each exits 2, as when its provider does not
#                                            answer), and
#                                            the frozen set unchanged but its unsealed files
#                                            the record does not hold yet
#                                            (frozen.py check --unsealed: what the foundation
#                                            writes before its seal) and the paths named after
#                                            --allow
# With no mode (a delivery agent's run, which knows no kind): `foundation` when the base holds no
# docs/pack/foundation.json and the tree does, else `all` (foundation_history.py kind). The
# workflows' own gates always name the kind the sprint was claimed as.
# Each mode takes `--base <ref>`, the base the sprint was pinned to (else $BASE, else the merge
# base with origin/main or main).
# Runs every step, printing each with "== "; then "== gates" and one line per gate, `pass` or
# `FAIL` and the gate as its "== " line named it (without the pack's path), so a cut that keeps
# the end keeps every gate's result; then "== all gates pass" or "== a gate fails", last. Exits 1
# when any fails.
# Needs python3 with PyYAML and alint; the tests install themselves (tests/run.sh); the launch
# check needs Docker.
set -uo pipefail
# The gates beside this script; the project is the checkout it runs in.
G="$(cd "$(dirname "$0")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
cd "$(git rev-parse --show-toplevel)" || exit 2
mode=all
mode_given=""
allow=()
only=()
only_given=""
while [ $# -gt 0 ]; do
  case "$1" in
    --only) only_given=1; shift
            while [ $# -gt 0 ] && [ "${1#--}" = "$1" ] && [ "${1#tests/}" != "$1" ]; do only+=("$1"); shift; done
            [ "${#only[@]}" -gt 0 ] || { echo "validate.sh: --only needs one or more test files (tests/<file>)"; exit 2; } ;;
    --base) [ $# -ge 2 ] && [ -n "$2" ] || { echo "validate.sh: --base needs a ref"; exit 2; }
            export BASE="$2"; shift 2 ;;
    --allow) [ $# -ge 2 ] && [ -n "$2" ] || { echo "validate.sh: --allow needs a path"; exit 2; }
             allow+=("$2"); shift 2 ;;
    lint|requirements|tests|all|foundation)
      [ -z "$mode_given" ] || { echo "validate.sh: one mode only"; exit 2; }
      mode="$1"; mode_given=1; shift ;;
    *) sed -n '2,75p' "$G/validate.sh"; exit 2 ;;
  esac
done
if [ -z "$mode_given" ]; then
  if k="$(python3 "$G/foundation_history.py" kind)"; then
    [ "$k" = foundation ] && mode=foundation
  else echo "validate.sh: the sprint's kind cannot be told: $k"; exit 2; fi
  echo "== mode: $mode (no mode given; the base and the tree say $k)"
fi
if [ "${#allow[@]}" -gt 0 ] && [ "$mode" != foundation ] && [ "$mode" != all ]; then
  echo "validate.sh: --allow is for the foundation and the full validation only"; exit 2
fi
if [ -n "$only_given" ]; then
  [ "$mode" = tests ] || { echo "validate.sh: --only is for the tests mode only"; exit 2; }
  for f in "${only[@]}"; do
    [ -f "$f" ] && [ ! -L "$f" ] || { echo "validate.sh: --only names $f, which is no test file of this checkout"; exit 2; }
  done
fi
fail=0
gates=()
# A gate's result, kept for the block at the end: pass|FAIL and its name, without the pack's path.
gate() { gates+=("$1  ${2//"$G/"/}"); [ "$1" = pass ] || fail=1; }
run() { echo "== $*"; if "$@"; then gate pass "$*"; else gate FAIL "$*"; fi; }
# A value of the lint block of docs/architecture/code.yaml (command, install) as JSON (a string
# or a list of words, as written), or nothing; read by the pack's own script (no `python3 -c` in
# the checkout, which would import the checkout's own modules first).
lint() { python3 "$G/frozen.py" lint-value "$1"; }
linter() {
  local install command
  install="$(lint install)"; command="$(lint command)"
  # Product commands: through run.py (no shell reads them; a short environment).
  if [ -n "$install" ]; then run python3 "$G/run.py" --cmd-json "$install"; fi
  if [ -n "$command" ]; then run python3 "$G/run.py" --cmd-json "$command"
  else echo "== lint: docs/architecture/code.yaml names no lint.command"; gate FAIL "lint: code.yaml names no lint.command"; fi
}
# The launch check in a coding sprint: when the base has a version 2 foundation.
launch_if_base_v2() {
  local v2
  if v2="$(python3 "$G/foundation_history.py" base-v2)"; then
    if [ "$v2" = yes ]; then run python3 "$G/launch.py" local --no-placeholder
    else echo "== launch: the base has no version 2 foundation; no launch check"; fi
  else echo "== launch: the base cannot be read: $v2"; gate FAIL "launch: the base cannot be read"; fi
}
case "$mode" in
  lint) linter ;;
  requirements) run python3 "$G/requirements.py"; run python3 "$G/architecture.py" --form-only ;;
  tests) run python3 "$G/requirements.py"; run python3 "$G/architecture.py" --form-only
         run python3 "$G/tests.py" static
         linter
         if [ -n "$only_given" ]; then
           run python3 "$G/tests.py" reference --only "${only[@]}"; run python3 "$G/tests.py" red --only "${only[@]}"
         else run python3 "$G/tests.py" reference; run python3 "$G/tests.py" red; fi ;;
  all) run python3 "$G/frozen.py" check --allow ${allow[@]+"${allow[@]}"}
       run python3 "$G/requirements.py"; run python3 "$G/architecture.py"; run python3 "$G/launch.py" form --kind coding
       run alint check -c .alint.yml
       linter
       run python3 "$G/tests.py" static; run python3 "$G/tests.py" reference; run python3 "$G/tests.py" final
       run python3 "$G/tests.py" history; run python3 "$G/foundation_history.py" features
       launch_if_base_v2
       run python3 "$G/launch.py" deploy-words --if-unsealed ${allow[@]+"${allow[@]}"}
       run python3 "$G/launch.py" deploy-offline --if-unsealed ${allow[@]+"${allow[@]}"} ;;
  foundation) run python3 "$G/frozen.py" check --unsealed --committed --allow ${allow[@]+"${allow[@]}"}
       run python3 "$G/architecture.py"; run python3 "$G/launch.py" form --kind foundation
       run alint check -c .alint.yml
       linter
       run python3 "$G/tests.py" static --foundation; run python3 "$G/tests.py" final
       run python3 "$G/foundation_history.py" foundation
       run python3 "$G/launch.py" local
       run python3 "$G/launch.py" deploy-words
       run python3 "$G/launch.py" deploy-offline ;;
esac
echo "== gates"
for line in ${gates[@]+"${gates[@]}"}; do echo "$line"; done
[ "$fail" = 0 ] && echo "== all gates pass" || echo "== a gate fails"
exit "$fail"
