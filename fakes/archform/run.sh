# The form of docs/architecture/app.yaml (versions 1 and 2, the deploy target), the frozen set's
# named files, the history's order and the foundation's history: model-free, inside the wall.
G="$PACK/.shared/gates"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }
export GIT_CONFIG_GLOBAL="$FAKE_ROOT/gitconfig"
printf '[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n' > "$GIT_CONFIG_GLOBAL"

V2='version: 2
app:
  cwd: .
  compose: compose.yaml
  services: [web, db]
  web: {service: web, container_port: 3000}
  build: [bash, ops/build.sh]
  start: [bash, ops/start.sh]
  stop: [bash, ops/stop.sh]
  reset: [bash, ops/reset.sh]
  dirty: [bash, ops/dirty.sh]
  fingerprint: [bash, ops/fingerprint.sh]
  ready: {path: /__bdd/ready, timeout_seconds: 180}
  revision: /__bdd/revision
  helpers: [Dockerfile]
  probes:
    - {path: /, status: 200, contains: "<meta name=\"generator\""}
    - {path: /__bdd/ready, status: 200, contains: "\"database\":\"ok\"", needs: [db]}'
DEPLOY='deploy:
  provider: vercel
  project: my-product
  resources: [{id: db, integration: neon, plan: free}]
  secret_names: [DATABASE_URL, APP_SECRET]
  build: vercel
  seed: {endpoint: /__bdd/seed}
  files: [vercel.json, content/seed.json]
  probes:
    - {path: /, status: 200, contains: "<meta name=\"generator\""}'

# form <name> <app.yaml text> → the problems of app.yaml (architecture.py's app_spec), and of
# launch.py form for a foundation, in $FAKE_ROOT/forms/<name>
form() {
  local d="$FAKE_ROOT/forms/$1"
  mkdir -p "$d/docs/architecture"
  printf '%s\n' "$2" > "$d/docs/architecture/app.yaml"
  (cd "$d" && python3 - "$G" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import architecture
problems = []
architecture.app_spec("docs/architecture/app.yaml", problems)
print("\n".join(problems) if problems else "FORM-OK")
PY
  ) 2>&1
}
found() {  # <name> <app.yaml> <expected text>
  local out; out="$(form "$1" "$2")"
  if echo "$out" | grep -qF -- "$3"; then pass "$1: refused ($3)"; else fail "$1: expected '$3', got: $out"; fi
}

# 1. Accepted forms.
out="$(form legacy 'app:
  cwd: .
  start: "python3 -m http.server $PORT"
  ready: /
  reset: [bash, scripts/reset.sh]')"
[ "$out" = FORM-OK ] && pass "a legacy version 1 app.yaml is read as before" || fail "legacy: $out"
out="$(form v2 "$V2")"
[ "$out" = FORM-OK ] && pass "version 2 without a deploy target" || fail "v2: $out"
out="$(form v2deploy "$V2
$DEPLOY")"
[ "$out" = FORM-OK ] && pass "version 2 with a deploy target" || fail "v2 deploy: $out"
out="$(cd "$FAKE_ROOT/forms/v2deploy" && python3 "$G/launch.py" form 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && echo "$out" | grep -q "launch form (foundation): pass" && pass "launch.py form: a complete version 2 is a foundation's" || fail "launch form: $out"
out="$(form v2plain 'version: 2
app:
  start: [python3, -m, http.server, $PORT]
  stop: [bash, ops/stop.sh]
  ready: {path: /, timeout_seconds: 30}')"
[ "$out" = FORM-OK ] && pass "version 2 without services (a foreground start on \$PORT)" || fail "v2 plain: $out"
out="$(cd "$FAKE_ROOT/forms/v2plain" && python3 "$G/launch.py" form 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "missing: services, compose, web, build, reset, dirty, fingerprint, revision" \
  && pass "launch.py form: a version 2 without everything the launch check runs is not a foundation's" || fail "launch form incomplete: $out"

# 2. Malformed.
found string-command "$(echo "$V2" | sed 's#start: \[bash, ops/start.sh\]#start: "bash ops/start.sh"#')" "app.start must be a list of words (version 2)"
found no-stop "$(echo "$V2" | grep -v '  stop:')" "app.stop is required"
found no-compose "$(echo "$V2" | grep -v '  compose:')" "app.compose is required with services"
found web-unknown "$(echo "$V2" | sed 's#service: web,#service: api,#')" "app.web.service (api) must be one of app.services"
found probe-no-contains "$(echo "$V2" | sed 's#, contains: "<meta name=\\"generator\\""##')" "contains must be text the answer holds"
found needs-unknown "$(echo "$V2" | sed 's#needs: \[db\]#needs: [cache]#')" "needs names cache, which is not in app.services"
found dirty-alone "$(echo "$V2" | grep -v 'fingerprint:')" "app.dirty and app.fingerprint come with app.reset"
found ready-string "$(echo "$V2" | sed 's#ready: {path: /__bdd/ready, timeout_seconds: 180}#ready: /__bdd/ready#')" "app.ready must be {path"
found port-with-services "$(echo "$V2" | sed 's#start: \[bash, ops/start.sh\]#start: [bash, ops/start.sh, $PORT]#')" "uses \$PORT: with services"
found unknown-key "$V2
  deploy_now: true" "app has unknown keys: deploy_now"
found deploy-url "$V2
$DEPLOY
  url: https://my-product.vercel.app" "deploy has unknown keys: url"
found deploy-team "$V2
$DEPLOY
  team: kavoon" "deploy has unknown keys: team"
found deploy-local-build "$(printf '%s\n%s' "$V2" "$DEPLOY" | sed 's#  build: vercel#  build: local#')" "deploy.build must be \`vercel\`"
found deploy-secret-value "$(printf '%s\n%s' "$V2" "$DEPLOY" | sed 's#secret_names: \[DATABASE_URL, APP_SECRET\]#secret_names: [postgres://u:p@h/db]#')" "deploy.secret_names must be a list of variable names"
found deploy-no-probes "$V2
$(echo "$DEPLOY" | sed '/^  probes:$/,$d')" "deploy.probes must list at least one"
found version-3 "$(echo "$V2" | sed 's#version: 2#version: 3#')" "version must be 1 or 2"

# 3. Paths that leave the tree.
found cwd-escape "$(echo "$V2" | sed 's#  cwd: \.#  cwd: ../other#')" "app.cwd (../other) must be a path inside the repository"
found compose-escape "$(echo "$V2" | sed 's#compose: compose.yaml#compose: ../compose.yaml#')" "app.compose (../compose.yaml) must be a path inside the repository"
found script-escape "$(echo "$V2" | sed 's#reset: \[bash, ops/reset.sh\]#reset: [bash, ../../evil.sh]#')" "app.reset's script (../../evil.sh) must be a path inside the repository"
found script-absolute "$(echo "$V2" | sed 's#stop: \[bash, ops/stop.sh\]#stop: [/etc/stop.sh]#')" "app.stop's script (/etc/stop.sh) must be a path inside the repository"
d="$FAKE_ROOT/forms/helper-link"; mkdir -p "$d"; echo "FROM x" > "$FAKE_ROOT/outside-Dockerfile"; ln -s "$FAKE_ROOT/outside-Dockerfile" "$d/Dockerfile"
found helper-link "$V2" "app.helpers entry (Dockerfile) leads outside the repository"
d="$FAKE_ROOT/forms/inner-link"; mkdir -p "$d/real"; echo "FROM x" > "$d/real/Dockerfile"; ln -s real/Dockerfile "$d/Dockerfile"
found inner-link "$V2" "app.helpers entry (Dockerfile) is a link (or is reached through one)"
found bash-c "$(echo "$V2" | sed 's#reset: \[bash, ops/reset.sh\]#reset: [bash, -c, "rm -rf data"]#')" "app.reset would be refused by the runner: a shell string"
found zsh "$(echo "$V2" | sed 's#reset: \[bash, ops/reset.sh\]#reset: [zsh, ops/reset.sh]#')" "app.reset would be refused by the runner: a shell string or another shell"
found nested-dotdot "$(echo "$V2" | sed 's#  cwd: \.#  cwd: app#; s#start: \[bash, ops/start.sh\]#start: [bash, ../ops/start.sh]#')" "app.start's script (../ops/start.sh) must be a path inside the repository"
found numeric-helper "$(echo "$V2" | sed 's#helpers: \[Dockerfile\]#helpers: [42]#')" "app.helpers entry 42 must be a path"
out="$(form d5 "$(echo "$V2" | sed 's#, needs: \[db\]##')")"
out2="$(cd "$FAKE_ROOT/forms/d5" && python3 "$G/launch.py" form 2>&1)" && rc2=0 || rc2=$?
[ "$out" = FORM-OK ] && [ "$rc2" = 1 ] && echo "$out2" | grep -q "no probe \`needs: \[db\]\`" && pass "a foundation's probes prove every service (D5); a coding sprint's form does not ask it" || fail "d5: $out | $out2"
out="$(cd "$FAKE_ROOT/forms/v2deploy" && python3 "$G/launch.py" form 2>&1)" && rc=0 || rc=$?
d="$FAKE_ROOT/forms/exe"; mkdir -p "$d/docs/architecture"; printf '%s\n' "$V2" | sed 's#build: \[bash, ops/build.sh\]#build: [docker, compose, build]#' > "$d/docs/architecture/app.yaml"
out="$(cd "$d" && python3 "$G/launch.py" form 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "app.build must run a script in the repository" && pass "a foundation's lifecycle commands each run a script in the repository (so they are frozen)" || fail "exe: $rc $out"
d="$FAKE_ROOT/forms/ops-link"; mkdir -p "$d" "$FAKE_ROOT/outside-ops"; echo true > "$FAKE_ROOT/outside-ops/start.sh"; ln -s "$FAKE_ROOT/outside-ops" "$d/ops"
found ops-link "$V2" "app.start's script (ops/start.sh) leads outside the repository"

# 4. The frozen set's named files.
d="$FAKE_ROOT/frozen"; mkdir -p "$d/docs/architecture" "$d/docs/requirements" "$d/ops"
printf '%s\n' "$V2" > "$d/docs/architecture/app.yaml"
printf 'lint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n' > "$d/docs/architecture/code.yaml"
echo rules > "$d/.lintrc"; echo "version: 1" > "$d/.alint.yml"; echo '{"version": 1}' > "$d/docs/foundation.json"
echo "FROM scratch" > "$d/Dockerfile"; echo '{}' > "$d/compose.yaml"
for c in build start stop reset dirty fingerprint; do printf '#!/usr/bin/env bash\ntrue\n' > "$d/ops/$c.sh"; done
printf '#!/usr/bin/env bash\nsource ops/lib.sh\ntrue\n' > "$d/ops/start.sh"; echo 'X=1' > "$d/ops/lib.sh"
(cd "$d" && git init -q)
out="$(cd "$d" && python3 "$G/frozen.py" record 2>&1)" && rc=0 || rc=$?
rec="$(cd "$d" && python3 -c 'import json; print(" ".join(sorted(json.load(open("docs/frozen.json")))))' 2>/dev/null || true)"
want="compose.yaml docs/architecture/app.yaml docs/architecture/code.yaml docs/foundation.json Dockerfile .alint.yml .lintrc ops/build.sh ops/dirty.sh ops/fingerprint.sh ops/lib.sh ops/reset.sh ops/start.sh ops/stop.sh"
if [ "$rc" = 0 ] && [ "$(echo $rec | tr ' ' '\n' | sort | tr '\n' ' ')" = "$(echo $want | tr ' ' '\n' | sort | tr '\n' ' ')" ]; then
  pass "frozen.py record: the files app.yaml names, what they source, its helpers, the lint configuration and docs/foundation.json"
else
  fail "frozen record: exit $rc: $out | recorded: $rec"
fi
paths="$(cd "$d" && python3 "$G/frozen.py" paths)"
echo "$paths" | grep -q '"ops/lib.sh"' && echo "$paths" | grep -q '"docs/deploy.json"' && pass "frozen.py paths lists the named files (for the history and the clarification's commit)" || fail "frozen paths: $paths"
kinds="$(cd "$d" && python3 - "$G" <<'PY'
import os, sys
sys.path.insert(0, sys.argv[1])
import tests, frozen
lint = tests.lint_config() | {os.path.normpath(p) for p in frozen.extra_paths()}
print(tests.kind("ops/start.sh", lint), tests.kind("ops/lib.sh", lint), tests.kind("compose.yaml", lint), tests.kind("web/app.py", lint), tests.kind("docs/deploy.json", lint))
PY
)"
[ "$kinds" = "requirements requirements requirements code requirements" ] && pass "the history's order: a change to a frozen ops file is the requirements' (it needs its tests/changes.md line)" || fail "kinds: $kinds"
echo "echo changed" >> "$d/ops/lib.sh"
out="$(cd "$d" && python3 "$G/frozen.py" check 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -qx "changed ops/lib.sh" && pass "frozen.py check: a changed helper behind an untouched entry point is a change" || fail "frozen check lib: $rc $out"
out="$(cd "$d" && python3 "$G/frozen.py" check --allow ops/ 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && echo "$out" | grep -q "changed ops/lib.sh (allowed)" && pass "frozen.py check --allow ops/: the folder's files may differ" || fail "frozen allow: $rc $out"
echo '{"url": "https://x.vercel.app"}' > "$d/docs/deploy.json"
out="$(cd "$d" && python3 "$G/frozen.py" check --allow ops/ 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -qx "added docs/deploy.json" && pass "frozen.py check: docs/deploy.json written after the record is a change" || fail "frozen deploy.json: $rc $out"
rm "$d/ops/stop.sh"
cp "$d/docs/frozen.json" "$FAKE_ROOT/frozen.before"
out="$(cd "$d" && python3 "$G/frozen.py" record 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "missing ops/stop.sh: the frozen set names it" && cmp -s "$d/docs/frozen.json" "$FAKE_ROOT/frozen.before" \
  && pass "frozen.py record refuses a missing named file and writes nothing" || fail "frozen missing: $rc $out"
out="$(cd "$d" && python3 "$G/frozen.py" record --allow ops/stop.sh 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && ! grep -q '"ops/stop.sh"' "$d/docs/frozen.json" && pass "frozen.py record --allow: a named file not written yet is left out" || fail "frozen allow missing: $rc $out"
printf '#!/usr/bin/env bash\ntrue\n' > "$d/ops/stop.sh"
ln -s ../app.yaml "$d/docs/architecture/link.yaml"
cp "$d/docs/frozen.json" "$FAKE_ROOT/frozen.before"
out="$(cd "$d" && python3 "$G/frozen.py" record 2>&1)" && rc=0 || rc=$?
out2="$(cd "$d" && python3 "$G/frozen.py" check 2>&1)" && rc2=0 || rc2=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "docs/architecture/link.yaml is reached through a link" && cmp -s "$d/docs/frozen.json" "$FAKE_ROOT/frozen.before" \
  && [ "$rc2" = 1 ] && echo "$out2" | grep -q "through a link" && pass "frozen.py refuses a link in the frozen set (record and check)" || fail "frozen link: $rc $out | $rc2 $out2"
rm "$d/docs/architecture/link.yaml"
mv "$d/docs/frozen.json" "$FAKE_ROOT/frozen.real"; echo '{}' > "$FAKE_ROOT/frozen-target"; ln -s "$FAKE_ROOT/frozen-target" "$d/docs/frozen.json"
out="$(cd "$d" && python3 "$G/frozen.py" record 2>&1)" && rc=0 || rc=$?
[ "$rc" != 0 ] && [ "$(cat "$FAKE_ROOT/frozen-target")" = '{}' ] && echo "$out" | grep -q "is a link or not a regular file: nothing recorded" \
  && pass "frozen.py record never writes through a linked docs/frozen.json" || fail "frozen output link: $rc $out"
rm "$d/docs/frozen.json"; mv "$FAKE_ROOT/frozen.real" "$d/docs/frozen.json"
ln -s ../../lib-real.sh "$d/ops/lib.sh.tmp" 2>/dev/null; rm -f "$d/ops/lib.sh.tmp"
mkdir -p "$d/shared"; mv "$d/ops/lib.sh" "$d/shared/lib.sh"; ln -s ../shared/lib.sh "$d/ops/lib.sh"
out="$(cd "$d" && python3 "$G/frozen.py" check 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "ops/lib.sh is reached through a link (ops/lib.sh)" && pass "frozen.py: a sourced helper reached through a link is refused (the link is named, not only its target)" || fail "frozen sourced link: $rc $out"
rm "$d/ops/lib.sh"; mv "$d/shared/lib.sh" "$d/ops/lib.sh"
printf 'lint:\n  config: [../outside.cfg]\n  command: [bash, ops/lint.sh]\n' > "$d/docs/architecture/code.yaml"
out="$(cd "$d" && python3 "$G/frozen.py" check 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "../outside.cfg: a named file must be a path inside the repository" && pass "frozen.py: a lint configuration path outside the repository is refused, never read" || fail "frozen lint path: $rc $out"
v="$(cd "$d" && python3 "$G/frozen.py" lint-value command)"
[ "$v" = '["bash", "ops/lint.sh"]' ] && pass "frozen.py lint-value reads code.yaml with the pack's own script" || fail "lint-value: $v"
printf 'lint:\n  config: [.lintrc]\n  command: [bash, ops/lint.sh]\n' > "$d/docs/architecture/code.yaml"
echo 'raise SystemExit("PLANTED yaml.py RAN")' > "$d/yaml.py"
out="$(cd "$d" && bash "$G/validate.sh" lint 2>&1)" && rc=0 || rc=$?
! echo "$out" | grep -q "PLANTED" && pass "validate.sh never imports a module the checkout holds (a planted yaml.py does not run)" || fail "planted yaml: $out"
rm "$d/yaml.py"

# 5. The foundation's history.
repo() {  # a product repository with a base commit; prints its folder
  local r="$FAKE_ROOT/h/$1"; mkdir -p "$r"
  (cd "$r" && git init -q && echo "# p" > README.md && git add -A && git commit -qm base)
  echo "$r"
}
commit() { (cd "$1" && git add -A && git commit -qm "$2"); }
arch() { mkdir -p "$1/docs/architecture"; printf '%s\n' "$V2" > "$1/docs/architecture/app.yaml"; printf 'lint:\n  config: [.lintrc]\n' > "$1/docs/architecture/code.yaml"; echo r > "$1/.lintrc"; }
impl() { mkdir -p "$1/ops"; echo true > "$1/ops/start.sh"; echo '{}' > "$1/compose.yaml"; }
hist() { (cd "$1" && python3 "$G/foundation_history.py" foundation --base "$2" 2>&1); }
r="$(repo good)"; b="$(cd "$r" && git rev-parse HEAD)"
arch "$r"; commit "$r" architecture; impl "$r"; mkdir -p "$r/tests"; echo "requirements: x" > "$r/tests/changes.md"; commit "$r" implementation
out="$(hist "$r" "$b")" && rc=0 || rc=$?
[ "$rc" = 0 ] && echo "$out" | grep -q "foundation history: the architecture at" && pass "foundation history: the architecture (with its lint configuration), then the implementation, tests/changes.md only" || fail "history good: $rc $out"
r="$(repo early)"; b="$(cd "$r" && git rev-parse HEAD)"
impl "$r"; commit "$r" implementation; arch "$r"; commit "$r" architecture
out="$(hist "$r" "$b")" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "writes implementation (compose.yaml, ops/start.sh) before the architecture commit" && pass "foundation history: implementation before the architecture fails" || fail "history early: $rc $out"
r="$(repo mixed)"; b="$(cd "$r" && git rev-parse HEAD)"
arch "$r"; impl "$r"; commit "$r" "all at once"
out="$(hist "$r" "$b")" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "before the architecture commit" && pass "foundation history: the architecture committed with the implementation fails" || fail "history mixed: $rc $out"
r="$(repo tests)"; b="$(cd "$r" && git rev-parse HEAD)"
arch "$r"; commit "$r" architecture; impl "$r"; mkdir -p "$r/tests"; echo "test()" > "$r/tests/home.spec.ts"; commit "$r" implementation
out="$(hist "$r" "$b")" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "writes tests/home.spec.ts: a foundation writes no test" && pass "foundation history: a test file fails" || fail "history tests: $rc $out"
r="$(repo feature-base)"; mkdir -p "$r/docs/requirements" "$r/tests"; echo x > "$r/docs/requirements/search.yaml"; echo x > "$r/tests/a.spec.ts"; commit "$r" "an old product"
b="$(cd "$r" && git rev-parse HEAD)"; arch "$r"; commit "$r" architecture
out="$(hist "$r" "$b")" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "the base .* holds a feature requirement" && echo "$out" | grep -q "holds tests/a.spec.ts under tests/" && pass "foundation history: a base with a feature or tests is no foundation's" || fail "history base: $rc $out"
r="$(repo noarch)"; b="$(cd "$r" && git rev-parse HEAD)"
out="$(hist "$r" "$b")" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "no architecture commit on the branch" && pass "foundation history: no architecture commit fails" || fail "history noarch: $rc $out"
r="$(repo untracked)"; b="$(cd "$r" && git rev-parse HEAD)"; arch "$r"; commit "$r" architecture; mkdir -p "$r/docs/requirements"; echo x > "$r/docs/requirements/nav.yaml"
out="$(hist "$r" "$b")" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "the tree holds a feature requirement (docs/requirements/nav.yaml)" && pass "foundation history: a feature file not yet committed fails too" || fail "history untracked: $rc $out"

# 6. A coding sprint keeps the base's features; the base's kind is read from the base.
r="$(repo features)"; mkdir -p "$r/docs/requirements"
echo '{"docs/requirements/a.yaml": "1", "docs/requirements/b.yaml": "2", "docs/requirements/questions.yaml": "3"}' > "$r/docs/frozen.json"
echo a > "$r/docs/requirements/a.yaml"; echo b > "$r/docs/requirements/b.yaml"; arch "$r"; commit "$r" "two features, a v2 foundation"
b="$(cd "$r" && git rev-parse HEAD)"
out="$(cd "$r" && python3 "$G/foundation_history.py" features --base "$b" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && pass "features: the tree records the base's features" || fail "features same: $rc $out"
rm "$r/docs/requirements/b.yaml"; echo '{"docs/requirements/a.yaml": "1"}' > "$r/docs/frozen.json"; commit "$r" "a feature and its record removed together"
out="$(cd "$r" && python3 "$G/foundation_history.py" features --base "$b" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "records 1 feature(s), fewer than the base's 2" && echo "$out" | grep -q "docs/requirements/b.yaml is no longer recorded" \
  && pass "features: a feature removed with its record fails (the record cannot vouch for itself)" || fail "features fewer: $rc $out"
v2="$(cd "$r" && python3 "$G/foundation_history.py" base-v2 --base "$b")"
r2="$(repo legacy)"; b2="$(cd "$r2" && git rev-parse HEAD)"
v1="$(cd "$r2" && python3 "$G/foundation_history.py" base-v2 --base "$b2")"
[ "$v2" = yes ] && [ "$v1" = no ] && pass "base-v2: a version 2 foundation on the base is read from the base" || fail "base-v2: $v2 $v1"

echo "== $fails failed"
[ "$fails" = 0 ]
