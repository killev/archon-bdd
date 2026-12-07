# The gates start, reset and stop a product, and run its UI tests' runner, only through run.py.
# Runs inside fakes/run's wall; the products are folders in $FAKE_ROOT.
G="$PACK/.shared/gates"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }

# A small product as the old counters were: a static app served by python3 on $PORT.
mk() {
  local d="$FAKE_ROOT/$1"
  mkdir -p "$d/app" "$d/docs/architecture" "$d/scripts" "$d/data" "$d/tests"
  echo '<!doctype html><title>counter</title><p id="n">0</p>' > "$d/app/index.html"
  echo keep > "$d/data/sentinel"
  printf '%s\n' '#!/usr/bin/env bash' ': > reset.marker' "$2" > "$d/scripts/reset.sh"
  printf '%s\n' '#!/usr/bin/env bash' ': > stop.marker' > "$d/scripts/stop.sh"
  cat > "$d/docs/architecture/app.yaml" <<'EOF'
app:
  cwd: .
  start: "python3 -m http.server $PORT --bind 127.0.0.1 --directory app"
  ready: /
  reset: "bash scripts/reset.sh"
  stop: [bash, scripts/stop.sh]
EOF
  echo "$d"
}

# 1. A good product: starts, answers, resets, stops.
d="$(mk good 'echo 0 > data/count')"
out="$(cd "$d" && python3 - "$G" <<'PY' 2>&1
import sys, urllib.request
sys.path.insert(0, sys.argv[1])
import serve
with serve.App(serve.spec("app")) as a:
    body = urllib.request.urlopen(a.url + "/", timeout=5).read().decode()
    assert "counter" in body, body
    a.reset()
    print("served", a.url)
print("stopped")
PY
)" && rc=0 || rc=$?
if [ "$rc" = 0 ] && echo "$out" | grep -q stopped && [ "$(cat "$d/data/count")" = 0 ] && [ -e "$d/stop.marker" ]; then
  pass "a product starts, answers, resets and stops (its stop hook ran) through the runner"
else
  fail "the good product: exit $rc: $out"
fi

# 2. The 7 December reset: refused by the scan, nothing deleted, the gate fails.
d="$(mk dec7 'rm -rf $TARGET_DIR/*')"
out="$(cd "$d" && python3 - "$G" <<'PY' 2>&1
import sys
sys.path.insert(0, sys.argv[1])
import serve
with serve.App(serve.spec("app")) as a:
    try:
        a.reset()
        print("RESET RAN")
    except RuntimeError as e:
        print("refused:", str(e)[:120])
PY
)" && rc=0 || rc=$?
if echo "$out" | grep -q "^refused: the app's reset was refused" && [ ! -e "$d/reset.marker" ] && [ -f "$d/data/sentinel" ] && [ -f "$d/app/index.html" ]; then
  pass "a reset with the 7 December command is refused and deletes nothing"
else
  fail "the 7 December reset: exit $rc: $out"
fi

# 3. A start that is not a plain command line is refused before anything runs.
d="$(mk shellstart 'true')"
sed -i '' 's#start: .*#start: "python3 -m http.server $PORT; rm -rf data"#' "$d/docs/architecture/app.yaml"
out="$(cd "$d" && python3 - "$G" <<'PY' 2>&1
import sys
sys.path.insert(0, sys.argv[1])
import serve
try:
    with serve.App(serve.spec("app")) as a:
        print("STARTED")
except RuntimeError as e:
    print("refused:", str(e)[:120])
PY
)" && rc=0 || rc=$?
if echo "$out" | grep -q "^refused: the app's start was refused" && [ -f "$d/data/sentinel" ]; then
  pass "a start with ';' is refused, not run"
else
  fail "the shell start: exit $rc: $out"
fi

# 4. The UI tests' runner goes through run.py: given BASE_URL and the report path, nothing else.
d="$(mk runner 'true')"
cat > "$d/tests/run.sh" <<'EOF'
#!/usr/bin/env bash
cd "$(dirname "${BASH_SOURCE[0]}")"
printf '{"suites":[],"errors":[],"base":"%s","home":"%s"}' "$BASE_URL" "$HOME" > "$PLAYWRIGHT_JSON_OUTPUT_FILE"
EOF
out="$(cd "$d" && python3 - "$G" <<'PY' 2>&1
import sys
sys.path.insert(0, sys.argv[1])
import tests
rep, took = tests.playwright([], base_url="http://127.0.0.1:1")
print(rep)
PY
)" && rc=0 || rc=$?
if echo "$out" | grep -q "'base': 'http://127.0.0.1:1'" && ! echo "$out" | grep -q "'home': '$FAKE_ROOT/home'"; then
  pass "tests/run.sh runs through the runner with its own home"
else
  fail "tests/run.sh: exit $rc: $out"
fi
# ... and a runner that reads what it is not given is refused, with the reason in the report.
printf '%s\n' '#!/usr/bin/env bash' 'rm -rf "$WORKSPACE"/*' > "$d/tests/run.sh"
out="$(cd "$d" && python3 - "$G" <<'PY' 2>&1
import sys
sys.path.insert(0, sys.argv[1])
import tests
rep, took = tests.playwright([], base_url="http://127.0.0.1:1")
print(tests.errors(rep))
PY
)" && rc=0 || rc=$?
if echo "$out" | grep -q 'tests/run.sh was refused, not run' && [ -f "$d/data/sentinel" ]; then
  pass "a tests/run.sh reading \$WORKSPACE is refused; the report says why"
else
  fail "the bad tests/run.sh: exit $rc: $out"
fi

# 5a. The linter through validate.sh itself (lint mode), a list and a chain.
d="$(mk lintv 'true')"
(cd "$d" && git init -q && git -c user.email=f@f -c user.name=f commit -q --allow-empty -m init)
printf 'lint:\n  config: []\n  command: [bash, scripts/lint.sh]\n' > "$d/docs/architecture/code.yaml"
printf '%s\n' '#!/usr/bin/env bash' 'echo linted > lint.out' > "$d/scripts/lint.sh"
out="$(cd "$d" && bash "$G/validate.sh" lint 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(cat "$d/lint.out" 2>/dev/null)" = linted ] && pass "validate.sh lint runs a list command through the runner" || fail "validate.sh lint (list): exit $rc: $out"
printf 'lint:\n  config: []\n  command: "true; rm -rf data"\n' > "$d/docs/architecture/code.yaml"
out="$(cd "$d" && bash "$G/validate.sh" lint 2>&1)" && rc=0 || rc=$?
[ "$rc" != 0 ] && [ -f "$d/data/sentinel" ] && echo "$out" | grep -q 'refused' && pass "validate.sh lint refuses a string with ';'" || fail "validate.sh lint (';'): exit $rc: $out"

# 5. The linter through validate.sh's runner: an && chain runs; a ';' is refused (exit 3).
d="$(mk lint 'true')"
out="$(cd "$d" && python3 "$G/run.py" --string "true && echo second" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$out" = second ] && pass "a lint chain with && runs, command by command" || fail "lint chain: exit $rc: $out"
out="$(cd "$d" && python3 "$G/run.py" --string "true; rm -rf data" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 3 ] && [ -f "$d/data/sentinel" ] && pass "a lint string with ';' is refused" || fail "lint ';': exit $rc: $out"

echo "== $fails failed"
[ "$fails" = 0 ]
