#!/usr/bin/env bash
# The project's full validation, and its gates one at a time (<pack>/.shared/docs/README.md):
#   <pack>/.shared/gates/validate.sh requirements   the form of docs/requirements/*.yaml and of
#                                            docs/architecture/*.yaml (before the
#                                            foundation has built the lint configuration)
#   <pack>/.shared/gates/validate.sh tests          the above, then the tests before the code:
#                                            examples named, public interface only, the
#                                            tests of the source's examples passing on
#                                            the reference, and every new or changed
#                                            test failing on a check
#   <pack>/.shared/gates/validate.sh                the full validation: the requirements, the
#                                            architecture (its form, then `alint check`),
#                                            the lint command of docs/architecture/code.yaml
#                                            (after its install, when it names one), the
#                                            tests' form, the tests of the source's
#                                            examples on the reference, every test
#                                            passing within budget, the pack's standard
#                                            checks on every page the tests opened, the
#                                            history, and the frozen set unchanged
# Runs every step, printing each with "== "; exits 1 when any fails.
# Needs python3 with PyYAML and alint; the tests install themselves (tests/run.sh).
set -uo pipefail
# The gates beside this script; the project is the checkout it runs in.
G="$(cd "$(dirname "$0")" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
cd "$(git rev-parse --show-toplevel)" || exit 2
fail=0
run() { echo "== $*"; "$@" || fail=1; }
# A value of the lint block of docs/architecture/code.yaml (command, install), or nothing.
lint() {
  python3 -c 'import sys, yaml
try:
    d = yaml.safe_load(open("docs/architecture/code.yaml")) or {}
except (OSError, yaml.YAMLError):
    d = {}
l = d.get("lint") if isinstance(d, dict) else None
v = l.get(sys.argv[1]) if isinstance(l, dict) else None
print(v if isinstance(v, str) else "")' "$1"
}
linter() {
  local install command
  install="$(lint install)"; command="$(lint command)"
  if [ -n "$install" ]; then run bash -c "$install"; fi
  if [ -n "$command" ]; then run bash -c "$command"
  else echo "== lint: docs/architecture/code.yaml names no lint.command"; fail=1; fi
}
case "${1:-all}" in
  requirements) run python3 "$G/requirements.py"; run python3 "$G/architecture.py" --form-only ;;
  tests) run python3 "$G/requirements.py"; run python3 "$G/architecture.py" --form-only
         run python3 "$G/tests.py" static; run python3 "$G/tests.py" reference; run python3 "$G/tests.py" red ;;
  all) run python3 "$G/requirements.py"; run python3 "$G/architecture.py"; run alint check -c .alint.yml
       linter
       run python3 "$G/tests.py" static; run python3 "$G/tests.py" reference; run python3 "$G/tests.py" final
       run python3 "$G/tests.py" history; run python3 "$G/frozen.py" check ;;
  *) sed -n '2,18p' "$G/validate.sh"; exit 2 ;;
esac
[ "$fail" = 0 ] && echo "== all gates pass" || echo "== a gate fails"
exit "$fail"
