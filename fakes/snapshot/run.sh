# The snapshot before a merge (plan step 7), inside fakes/run's wall: the pack's provider
# operations (.shared/deploy/vercel.py) against a fake Vercel API on this machine
# (fakes/lib/vercel-fake.py), the kept copy (live.py) against the Docker and Tailscale shims, the
# snapshot's steps (snapshot.py), and its scripts and the merge (snapshot-*.ts, sprint-merge.ts)
# through the fake host with a forge backed by real refs. No network, no Docker daemon, no real
# deploy. The full validation is a stand-in here (the other fakes and step 9 hold the real one).
H="$FAKES/lib/host.sh"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }
judge() {
  local out rc
  out="$(python3 - "$@" 2>&1)" && rc=0 || rc=$?
  echo "$out"
  fails=$((fails + $(grep -c '^FAIL' <<<"$out" || true)))
  if ((rc != 0)) && ! grep -q '^FAIL' <<<"$out"; then fail "a check crashed (exit $rc)"; fi
}
gitc() { git -c user.email=f@f -c user.name=f -c core.hooksPath=/dev/null "$@"; }
W="$FAKE_ROOT/w"
mkdir -p "$W"

# The pack, with a stand-in full validation that records how it was called.
AP="$FAKE_ROOT/pack"
python3 - "$PACK" "$AP" <<'PY'
import os, shutil, sys
src, dst = sys.argv[1:]
for base, dirs, files in os.walk(src):
    dirs[:] = [d for d in dirs if d not in (".git", ".archon", "fakes", "__pycache__", "node_modules")]
    rel = os.path.relpath(base, src)
    os.makedirs(os.path.join(dst, rel), exist_ok=True)
    for f in files:
        if f != ".git":
            shutil.copy2(os.path.join(base, f), os.path.join(dst, rel, f))
PY
cat > "$AP/.shared/gates/validate.sh" <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
echo "validate.sh $* @ $(git rev-parse HEAD)" >> "$here/validate.log"
case "${1:-}" in lint|requirements|tests|all|foundation) ;; *) echo "validate.sh: no mode $1"; exit 2 ;; esac
code=0
if [ -f "$here/validate.exit" ]; then code="$(cat "$here/validate.exit")"; fi
echo "== the stand-in validation: exit $code"
exit "$code"
EOF
D="$AP/.shared/deploy"

# Shims for Docker and Tailscale; git's own identity.
DS="$FAKE_ROOT/docker-state.json"
TS="$FAKE_ROOT/tailscale-state.json"
mkdir -p "$FAKE_ROOT/bin"
printf '#!/bin/bash\nexec /usr/bin/python3 %q --state %q "$@"\n' "$FAKES/lib/docker-shim.py" "$DS" > "$FAKE_ROOT/bin/docker"
printf '#!/bin/bash\nexec /usr/bin/python3 %q --state %q "$@"\n' "$FAKES/lib/tailscale-shim.py" "$TS" > "$FAKE_ROOT/bin/tailscale"
chmod +x "$FAKE_ROOT/bin/docker" "$FAKE_ROOT/bin/tailscale"
export PATH="$FAKE_ROOT/bin:$PATH"
export GIT_CONFIG_GLOBAL="$FAKE_ROOT/gitconfig"
printf '[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n' > "$GIT_CONFIG_GLOBAL"

# The credential: written by python, never held in a shell variable, an argument or an export.
mkdir -m 700 "$HOME/.bdd-pack"
export BDD_DEPLOY_ENV="$HOME/.bdd-pack/deploy.env"
export BDD_LIVE_DIR="$FAKE_ROOT/live"
export BDD_DEPLOY_POLL_SECONDS=0.1
VS="$FAKE_ROOT/vercel/state.json"
mkdir -p "$FAKE_ROOT/vercel"
python3 - "$BDD_DEPLOY_ENV" "$VS" <<'PY'
import hashlib, json, os, secrets, sys
cred, vs = sys.argv[1:]
token = "vcp_fake_" + secrets.token_hex(20)
fd = os.open(cred, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
with os.fdopen(fd, "w") as f:
    f.write(f"VERCEL_TOKEN={token}\nVERCEL_TEAM=factory\n")
json.dump({"token_sha256": hashlib.sha256(token.encode()).hexdigest(),
           "integrations": [{"id": "icfg_1", "slug": "neon"}]}, open(vs, "w"))
PY
python3 "$FAKES/lib/vercel-fake.py" --state "$VS" --port-file "$FAKE_ROOT/vercel/port" &
VPID=$!
cleanup() {
  kill "$VPID" 2>/dev/null || true
  wait "$VPID" 2>/dev/null || true
  python3 - "$DS" "$TS" <<'PY' || true
import json, os, signal, sys
for path, key in ((sys.argv[1], "containers"), (sys.argv[2], "foreground")):
    try:
        st = json.load(open(path))
    except (OSError, ValueError):
        continue
    for o in (st.get(key) or {}).values():
        pid = o.get("pid")
        if pid:
            for kill in (lambda: os.killpg(pid, signal.SIGTERM), lambda: os.kill(pid, signal.SIGTERM)):
                try:
                    kill()
                except (OSError, TypeError):
                    pass
PY
}
trap cleanup EXIT
for _ in $(seq 1 100); do [ -s "$FAKE_ROOT/vercel/port" ] && break; sleep 0.1; done
export BDD_VERCEL_API="http://127.0.0.1:$(cat "$FAKE_ROOT/vercel/port")"
vset() {  # vset '<python statement on st>': change the fake Vercel's state
  python3 - "$VS" "$1" <<'PY'
import fcntl, json, sys
with open(sys.argv[1] + ".lock", "a") as lk:
    fcntl.flock(lk, fcntl.LOCK_EX)
    st = json.load(open(sys.argv[1])); exec(sys.argv[2]); json.dump(st, open(sys.argv[1], "w"))
PY
}

# ---------------------------------------------------------------------------------------------
# The forge: a git-backed repository per product, its issues and pull requests.
F="$FAKE_ROOT/forge"
mkdir -p "$F"
export FAKE_FORGE_STATE="$F/state.json"
python3 - "$F" <<'PY'
import json, sys
f = sys.argv[1]
repos = []
for name in ("shop", "plain"):
    repos.append({"host": "github.com", "path": f"acme/{name}", "git": f"{name}.git",
                  "labels": [{"name": n} for n in ("bdd-sprint", "bdd-sprint-active", "bdd-sprint-blocked", "bdd-product",
                                                   "bdd-in-delivery", "bdd-ready-for-split")],
                  "issues": [{"number": 1, "title": "the product", "body": "<!-- bdd:product -->", "labels": ["bdd-product", "bdd-in-delivery"]}],
                  "pulls": []})
json.dump({"repos": repos, "items": []}, open(f"{f}/state.json", "w"))
PY
fset() {  # fset '<python statement on st>': change the fake forge's state
  python3 - "$FAKE_FORGE_STATE" "$1" <<'PY'
import fcntl, json, os, sys
with open(os.path.join(os.path.dirname(sys.argv[1]), ".fake-forge.lock"), "a") as lk:
    fcntl.flock(lk, fcntl.LOCK_EX)
    st = json.load(open(sys.argv[1]))
    def repo(name):
        return next(r for r in st["repos"] if r["path"] == f"acme/{name}")
    exec(sys.argv[2]); json.dump(st, open(sys.argv[1], "w"), indent=1)
PY
}
sprint() {  # sprint <product> <issue> <pr> <branch> <run>: the sprint's issue, its pull request, the run's item
  fset "r = repo('$1'); r['issues'].append({'number': $2, 'title': 'Sprint $2', 'body': '<!-- bdd:sprint 1 home -->', 'labels': ['bdd-sprint', 'bdd-sprint-active']}); r['pulls'].append({'number': $3, 'head': '$4', 'base': 'main', 'title': 'Sprint $2', 'draft': False}); st['items'].append({'key': 'issue-$2', 'projectKey': 'acme/$1', 'runs': ['$5']})"
}

# A product: app.yaml version 2 (services in Docker, the deploy target unless "nodeploy"), its
# lifecycle scripts (the build records the environment it is given), the deploy files.
mkproduct() {  # mkproduct <name> <wished project> [nodeploy]
  local name="$1" wished="$2" P="$FAKE_ROOT/p/$1"
  git init -q --bare -b main "$F/$name.git"
  mkdir -p "$P/docs/architecture" "$P/ops" "$P/content" "$P/public" "$P/tests"
  git -C "$P" init -q -b main
  git -C "$P" remote add origin "https://github.com/acme/$name.git"
  git -C "$P" config "url.$F/$name.git.insteadOf" "https://github.com/acme/$name.git"
  cat > "$P/docs/architecture/app.yaml" <<'YAML'
version: 2
app:
  cwd: .
  compose: compose.yaml
  services: [web, db]
  web: {service: web, container_port: 8000}
  build: [bash, ops/build.sh]
  start: [bash, ops/start.sh]
  stop: [bash, ops/stop.sh]
  reset: [bash, ops/reset.sh]
  dirty: [bash, ops/dirty.sh]
  fingerprint: [bash, ops/fingerprint.sh]
  ready: {path: /__bdd/ready, timeout_seconds: 20}
  revision: /__bdd/revision
  probes:
    - {path: /, status: 200, contains: fake-framework-marker}
    - {path: /__bdd/ready, status: 200, contains: '"database":"ok"', needs: [db]}
YAML
  if [ "${3:-}" != nodeploy ]; then
    cat >> "$P/docs/architecture/app.yaml" <<YAML
deploy:
  provider: vercel
  project: $wished
  resources: [{id: db, integration: neon, plan: free}]
  secret_names: [DATABASE_URL, APP_SECRET]
  build: vercel
  seed: {endpoint: /__bdd/seed}
  files: [vercel.json, content/seed.json, public/index.html]
  probes:
    - {path: /, status: 200, contains: fake-framework-marker}
    - {path: /, status: 200, contains: "seeded 3"}
YAML
  fi
  cat > "$P/compose.yaml" <<'JSON'
{"services": {
   "web": {"build": {"context": ".", "args": ["BDD_REVISION"]}, "ports": ["127.0.0.1::8000"], "restart": "unless-stopped", "x-fake": {"role": "web"}},
   "db": {"image": "fake/db", "volumes": ["data:/data"], "restart": "unless-stopped", "healthcheck": {"test": ["CMD", "true"]}, "x-fake": {"role": "db"}}},
 "volumes": {"data": {}}}
JSON
  printf '#!/usr/bin/env bash\nenv | sort >> %q\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" build\n' "$FAKE_ROOT/envdump.txt" > "$P/ops/build.sh"
  printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" up -d\n' > "$P/ops/start.sh"
  printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" down -v\n' > "$P/ops/stop.sh"
  for c in reset dirty fingerprint; do
    printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" exec -T db %s\n' "$c" > "$P/ops/$c.sh"
  done
  printf '{}\n' > "$P/vercel.json"
  printf '{"items": [1, 2, 3]}\n' > "$P/content/seed.json"
  printf '<p>fake-framework-marker</p><p>seeded {{seeded}}</p>\n' > "$P/public/index.html"
  printf '# %s\n' "$name" > "$P/README.md"
  printf '# changes\n' > "$P/tests/changes.md"
  if [ "${3:-}" != nodeploy ]; then
    (cd "$P" && python3 "$D/vercel.py" provision --repo "github.com/acme/$name" --phase provision) > "$W/provision-$name.json" 2> "$W/provision-$name.err" \
      || fail "provision $name: $(cat "$W/provision-$name.json" "$W/provision-$name.err")"
  fi
  (cd "$P" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
  gitc -C "$P" add -A
  gitc -C "$P" commit -qm "the foundation"
  gitc -C "$P" push -q origin main
}
branch() {  # branch <checkout> <name>: a sprint branch from the remote's main
  gitc -C "$1" fetch -q origin
  gitc -C "$1" switch -q -c "$2" origin/main
  gitc -C "$1" push -q origin "$2"
}
commit() {  # commit <checkout> <message>: everything, committed and pushed
  gitc -C "$1" add -A && gitc -C "$1" commit -qm "$2" && gitc -C "$1" push -q origin HEAD
}
REPO_OF() { echo "github.com/acme/$(basename "$1")"; }
snap() {  # snap <checkout> <run> <pr> <step> [args...]: snapshot.py; JSON in $W/<run>-<step>.json; its exit status
  local c="$1" run="$2" pr="$3" step="$4"; shift 4
  mkdir -p "$W/art-$run"
  (cd "$c" && WORKFLOW_ID="$run" ARTIFACTS_DIR="$W/art-$run" python3 "$D/snapshot.py" "$step" --repo "$(REPO_OF "$c")" --pr "$pr" "$@") \
    > "$W/$run-$step.json" 2> "$W/$run-$step.err"
}
field() {  # field <name> <key>: a field of the JSON a step (<name>.json) or a script (<name>.out) printed
  local f="$W/$1.json"; [ -f "$f" ] || f="$W/$1.out"
  python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); v=d.get(sys.argv[2]); print(json.dumps(v) if isinstance(v, (dict, list)) else v)' "$f" "$2" 2>/dev/null || echo "?"
}
host() {  # host <name> <checkout> <run> <script> [host.sh -i ...]: a pack script through the fake host
  local name="$1" c="$2" run="$3" script="$4"; shift 4
  mkdir -p "$W/art-$run"
  local sprint; sprint="$(python3 -c 'import json,sys; st=json.load(open(sys.argv[1])); print(next(i["key"][6:] for i in st["items"] if sys.argv[2] in i["runs"]))' "$FAKE_FORGE_STATE" "$run")"
  PACK="$AP" FAKE_FORGE_LOG="$F/$name.log" "$H" -C "$c" -e WORKFLOW_ID="$run" -e ARTIFACTS_DIR="$W/art-$run" \
    -e BASE_BRANCH=main -i repo="$(REPO_OF "$c")" -i sprint="$sprint" "$@" "$script" > "$W/$name.out" 2> "$W/$name.err"
}
base_of() { gitc -C "$1" fetch -q origin && git -C "$1" merge-base origin/main HEAD; }
serves() {  # serves <url> <sha>: the URL's revision answers the commit
  [ "$(python3 -c 'import sys,urllib.request; print(urllib.request.urlopen(sys.argv[1] + "/__bdd/revision", timeout=5).read().decode().strip())' "$1" 2>/dev/null)" = "$2" ]
}
live_state() { python3 -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1]))))' "$BDD_LIVE_DIR/acme__$1/state.json"; }

# =============================================================================================
# B. Provision: created once, read back after; a name the pack did not create is never adopted;
#    a create whose answer was lost is found again, not made twice.
S="$FAKE_ROOT/p/shop"
mkproduct shop shop
judge "$W/provision-shop.json" "$S" "$VS" <<'PY'
import json, os, sys
out, s, vs = json.load(open(sys.argv[1])), sys.argv[2], json.load(open(sys.argv[3]))
dj = json.load(open(os.path.join(s, "docs/deploy.json")))
ok = out["ok"] and out["project"]["name"] == "shop" and any("project shop" in c for c in out["created"]) \
    and any("neon store shop-db" in c for c in out["created"]) and sorted(out["generated"]) == ["APP_SECRET", "BDD_SEED_KEY"]
print("ok   provision created the project, the neon store, APP_SECRET and the seed key (DATABASE_URL came with the store)" if ok else f"FAIL provision: {out}")
ok = dj["project"]["id"] == out["project"]["id"] and dj["team"] == "factory" and dj["git_auto_deploy"] is False \
    and dj["url"].endswith("/a/shop.vercel.app") and dj["resources"][0]["store"].startswith("store_")
print("ok   docs/deploy.json records the ids and the permanent address, team factory, no Git auto-deploy" if ok else f"FAIL deploy.json {dj}")
text = json.dumps(dj)
values = [e["value"] for envs in vs["envs"].values() for e in envs.values()]
print("ok   docs/deploy.json holds no secret value" if values and not any(v in text for v in values) else f"FAIL secret in {dj}")
p = vs["projects"][out["project"]["id"]]
print("ok   the project has no Git repository linked" if p.get("link") is None else "FAIL linked")
PY
out="$(cd "$S" && python3 "$D/vercel.py" provision --repo github.com/acme/shop --phase provision)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(echo "$out" | python3 -c 'import json,sys; d=json.load(sys.stdin); print(len(d["created"]), len(d["generated"]))')" = "0 0" ] \
  && [ -z "$(git -C "$S" status --porcelain)" ] && pass "provision again creates nothing and writes docs/deploy.json the same" || fail "provision again: exit $rc: $out"
O="$FAKE_ROOT/p/other"; mkdir -p "$O/docs/architecture"; cp "$S/docs/architecture/app.yaml" "$O/docs/architecture/"; git -C "$O" init -q
out="$(cd "$O" && python3 "$D/vercel.py" provision --repo github.com/acme/other --phase provision)" && rc=0 || rc=$?
echo "$out" | grep -q '"name": "shop-bdd-' && pass "a wished name taken by a project the pack did not create for this product gets the product's suffix" || fail "taken name: $out"
vset 'st["failures"].append({"method": "POST", "path": "/v11/projects", "status": 502, "times": 1, "after": True})'
C2="$FAKE_ROOT/p/crashy"; mkdir -p "$C2/docs/architecture"; sed 's/project: shop/project: crashy/' "$S/docs/architecture/app.yaml" > "$C2/docs/architecture/app.yaml"; git -C "$C2" init -q
out1="$(cd "$C2" && python3 "$D/vercel.py" provision --repo github.com/acme/crashy --phase provision)" && rc1=0 || rc1=$?
out2="$(cd "$C2" && python3 "$D/vercel.py" provision --repo github.com/acme/crashy --phase provision)" && rc2=0 || rc2=$?
judge "$VS" "$rc1" "$rc2" "$out2" <<'PY'
import json, sys
vs, rc1, rc2, out2 = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], json.loads(sys.argv[4])
named = [p for p in vs["projects"].values() if p["name"].startswith("crashy")]
ok = rc1 == "1" and rc2 == "0" and len(named) == 1 and named[0]["name"] == "crashy" and out2["project"]["name"] == "crashy"
print("ok   a create whose answer was lost: the run fails (provider), the next finds its project by its intent: one project, no suffix"
      if ok else f"FAIL lost create: {rc1} {rc2} {[p['name'] for p in named]} {out2}")
PY

# =============================================================================================
# A. The credential and the API base: refused before anything is sent.
mkdir -p "$FAKE_ROOT/creds/dir"
ln -s "$BDD_DEPLOY_ENV" "$FAKE_ROOT/creds/link.env"
cp "$BDD_DEPLOY_ENV" "$FAKE_ROOT/creds/dir/open.env"; chmod 644 "$FAKE_ROOT/creds/dir/open.env"
printf 'VERCEL_TEAM=factory\n' > "$FAKE_ROOT/creds/dir/empty.env"; chmod 600 "$FAKE_ROOT/creds/dir/empty.env"
ln -s "$FAKE_ROOT/creds/dir" "$FAKE_ROOT/creds/linkdir"
python3 - "$FAKE_ROOT/creds/dir/wrong.env" <<'PY'
import os, sys
fd = os.open(sys.argv[1], os.O_WRONLY | os.O_CREAT, 0o600)
os.write(fd, b"VERCEL_TOKEN=not-the-accepted-one\n"); os.close(fd)
PY
chmod 700 "$FAKE_ROOT/creds/dir"
mkdir -p "$FAKE_ROOT/cred-ck/docs/architecture"
sed 's/project: shop/project: credck/' "$S/docs/architecture/app.yaml" > "$FAKE_ROOT/cred-ck/docs/architecture/app.yaml"
cred_case() {  # cred_case <why> <file> <class> <words>
  local out2
  out2="$(cd "$FAKE_ROOT/cred-ck" && BDD_DEPLOY_ENV="$2" python3 "$D/vercel.py" provision --repo github.com/acme/credck --phase provision 2>&1)" || true
  if echo "$out2" | grep -q "\"class\": \"$3\"" && echo "$out2" | grep -q "$4"; then pass "credential: $1 ($3)"; else fail "credential $1: $out2"; fi
}
cred_case "a credential file reached through a link is refused" "$FAKE_ROOT/creds/link.env" token "is a link"
cred_case "a credential file open to others is refused" "$FAKE_ROOT/creds/dir/open.env" token "mode 600"
cred_case "a credential folder reached through a link is refused" "$FAKE_ROOT/creds/linkdir/wrong.env" token "is a link"
cred_case "a credential file without a token stops (no token)" "$FAKE_ROOT/creds/dir/empty.env" token "no VERCEL_TOKEN"
out="$(cd "$FAKE_ROOT" && BDD_VERCEL_API=https://evil.example python3 "$D/vercel.py" status --repo github.com/acme/shop 2>&1)" && rc=0 || rc=$?
[ "$rc" = 2 ] && echo "$out" | grep -q "127.0.0.1" && pass "an API base other than this machine is refused (exit 2)" || fail "api base: exit $rc: $out"
out="$(cd "$FAKE_ROOT/cred-ck" && env -u BDD_DEPLOY_ENV python3 "$D/vercel.py" provision --repo github.com/acme/credck --phase provision 2>&1)" && rc=0 || rc=$?
[ "$rc" = 2 ] && echo "$out" | grep -q "never the real one" && pass "the fake's transport never takes the real credential file" || fail "real credential over the fake: exit $rc: $out"
out="$(cd "$FAKE_ROOT" && python3 "$D/vercel.py" remove --repo github.com/acme/shop 2>&1)" && rc=0 || rc=$?
[ "$rc" = 2 ] && echo "$out" | grep -q "none deletes" && pass "there is no delete operation" || fail "delete op: exit $rc: $out"

# =============================================================================================
# C. S1: a snapshot that passes, then the merge.
sprint shop 2 3 sprint-1 run-s1
branch "$S" sprint-1
printf '<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>sprint 1</p>\n' > "$S/public/index.html"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 1"
A="$(git -C "$S" rev-parse HEAD)"
if host t1 "$S" run-s1 .shared/scripts/snapshot-target.ts -i pr=3 -i kind=coding; then
  [ "$(field t1 deploy)" = True ] && [ "$(field t1 head)" = "$A" ] && pass "target: the pull request at HEAD, clean and published; a deploy target" || fail "target: $(cat "$W/t1.out")"
else fail "target: $(cat "$W/t1.err")"; fi
snap "$S" run-s1 3 reserve && pass "reserve: the product reserved for run-s1" || fail "reserve: $(cat "$W/run-s1-reserve.json")"
snap "$S" run-s1 3 begin && [ "$(field run-s1-begin attempt)" = 1 ] && pass "begin: attempt 1 debited" || fail "begin: $(cat "$W/run-s1-begin.json" "$W/run-s1-begin.err")"
snap "$S" run-s1 3 local && pass "local: a candidate copy of $A staged" || fail "local: $(cat "$W/run-s1-local.json" "$W/run-s1-local.err")"
L1="$(field run-s1-local url)"
serves "$L1" "$A" && pass "the candidate answers $A on 127.0.0.1" || fail "candidate revision at $L1"
snap "$S" run-s1 3 remote && [ "$(field run-s1-remote verdict)" = pass ] && pass "remote: deployed, revision, seeded (3), content and probes pass" || fail "remote: $(cat "$W/run-s1-remote.json" "$W/run-s1-remote.err")"
snap "$S" run-s1 3 cutover && pass "cutover: the permanent address and the kept copy switched" || fail "cutover: $(cat "$W/run-s1-cutover.json" "$W/run-s1-cutover.err")"
B1="$(base_of "$S")"
snap "$S" run-s1 3 evidence --base "$B1" --product 1 --sprint 2 && pass "evidence recorded" || fail "evidence: $(cat "$W/run-s1-evidence.json" "$W/run-s1-evidence.err")"
judge "$W/run-s1-evidence.json" "$A" "$(live_state shop)" "$TS" "$VS" <<'PY'
import json, sys, urllib.request
ev, a, st, ts, vs = json.load(open(sys.argv[1])), sys.argv[2], json.loads(sys.argv[3]), json.load(open(sys.argv[4])), json.load(open(sys.argv[5]))
ok = ev["head"] == a and ev["local"]["revision"] == a and ev["remote"]["revision"] == a and ev["deploy"] is True and ev["database"]
print("ok   the evidence: head, base, both serving revisions, the deployment and the database ids" if ok else f"FAIL evidence {ev}")
rev = urllib.request.urlopen(ev["remote"]["url"] + "/__bdd/revision", timeout=5).read().decode()
print("ok   the permanent address answers the head" if rev == a else f"FAIL permanent answers {rev}")
fg = [f for f in (ts.get("foreground") or {}).values()]
ok = len(fg) == 1 and fg[0]["target"] == st["current"]["url"] and str(st["tailscale"]["port"]) == str(fg[0]["port"])
print("ok   one Tailscale serve session maps the kept copy, its process recorded" if ok else f"FAIL tailscale {fg} {st['tailscale']}")
dep = [d for d in vs["deployments"].values() if d["meta"].get("bddSha") == a]
ok = len(dep) == 1 and dep[0]["target"] == "production" and dep[0]["autoAssignCustomDomains"] is False and dep[0]["env"]["BDD_REVISION"] == a
print("ok   one production deployment that took no domain, built with BDD_REVISION" if ok else f"FAIL deployments {dep}")
PY
if host pub1 "$S" run-s1 .shared/scripts/snapshot-publish.ts -i evidence="$(cat "$W/run-s1-evidence.json")"; then pass "publish: the links on the issue and the pull request"; else fail "publish: $(cat "$W/pub1.err")"; fi
host pub1b "$S" run-s1 .shared/scripts/snapshot-publish.ts -i evidence="$(cat "$W/run-s1-evidence.json")" || fail "publish again: $(cat "$W/pub1b.err")"
host rep1 "$S" run-s1 .shared/scripts/snapshot-report.ts -i pr=3 && [ "$(field rep1 passed)" = True ] && pass "report: passed at the head" || fail "report: $(cat "$W/rep1.out" "$W/rep1.err")"
judge "$FAKE_FORGE_STATE" <<'PY'
import json, sys
st = json.load(open(sys.argv[1]))
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
issue = next(i for i in r["issues"] if i["number"] == 2)
pr = next(p for p in r["pulls"] if p["number"] == 3)
mark = lambda cs: [c for c in cs if c["body"].startswith("<!-- bdd:snapshot -->")]
ok = len(mark(issue["comments"])) == 1 and len(mark(pr["comments"])) == 1 and "fake-mac.tail0000.ts.net" in mark(issue["comments"])[0]["body"]
print("ok   one snapshot comment on the issue and one on the pull request (published twice), with the Tailscale address" if ok else f"FAIL comments {issue['comments']} {pr['comments']}")
PY
# Another run of the same product while run-s1 holds it: refused.
snap "$S" run-other 3 reserve && fail "a second run reserved a reserved product" || {
  grep -q "reserved by run run-s1" "$W/run-other-reserve.json" && pass "a concurrent run of the same product is refused while the reservation holds" || fail "concurrent: $(cat "$W/run-other-reserve.json")"; }
# Stale evidence: the head moved after the snapshot; another base.
gitc -C "$S" commit -q --allow-empty -m "after the snapshot"
snap "$S" run-s1 3 recheck --base "$B1" && fail "recheck passed a head the snapshot did not cover" || {
  grep -q "stale" "$W/run-s1-recheck.json" && pass "stale evidence: a head after the snapshot is refused at the merge" || fail "stale: $(cat "$W/run-s1-recheck.json")"; }
gitc -C "$S" reset -q --hard "$A"
snap "$S" run-s1 3 recheck --base "$A" && fail "recheck passed another base" || pass "evidence for another base is refused"
snap "$S" run-s1 3 recheck --base "$B1" && pass "recheck: the evidence is for HEAD and its base; both copies answer it" || fail "recheck: $(cat "$W/run-s1-recheck.json")"
# The merge, then its bookkeeping from the forge's own merge commit.
echo 3 > "$W/art-run-s1/pr"
if host m1 "$S" run-s1 .shared/scripts/sprint-merge.ts -i product=1 -i pr=3 -i kind=coding; then pass "sprint-merge merges #3"; else fail "merge: $(cat "$W/m1.err")"; fi
judge "$FAKE_FORGE_STATE" "$F/shop.git" "$A" "$AP/.shared/gates/validate.log" "$(live_state shop)" <<'PY'
import json, subprocess, sys
st, g, a, vlog, live = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], open(sys.argv[4]).read(), json.loads(sys.argv[5])
main = subprocess.run(["git", "--git-dir", g, "rev-parse", "refs/heads/main"], capture_output=True, text=True).stdout.strip()
parents = subprocess.run(["git", "--git-dir", g, "rev-parse", f"{main}^2"], capture_output=True, text=True).stdout.strip()
print("ok   the forge's main is a merge commit of the head" if parents == a else f"FAIL main {main} ^2 {parents}")
it = next(i for i in st["items"] if i["key"] == "issue-2")
ok = it.get("merged", {}).get("via") == "forge" and it["merged"]["commit"] == main and it.get("landing", {}).get("branch") == "main"
print("ok   the item records the merge from the forge (its landed commit) and the landing" if ok else f"FAIL item {it}")
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
issue = next(i for i in r["issues"] if i["number"] == 2)
prod = next(i for i in r["issues"] if i["number"] == 1)
ok = issue["state"] == "closed" and "bdd-sprint-active" not in issue["labels"] and "bdd-ready-for-split" in prod["labels"]
print("ok   the sprint closed, its labels set, the product ready for the next split" if ok else f"FAIL labels {issue} {prod}")
print("ok   the merge ran the full validation (mode all, a coding sprint) against the base" if f"validate.sh all --base" in vlog else f"FAIL validate log {vlog}")
print("ok   the reservation is released at the merge" if live["reservation"] is None else f"FAIL reservation {live['reservation']}")
PY

# =============================================================================================
# D. S2: fail → repair → pass; the copy before is retired. Its stop script refuses (for E below).
sprint shop 4 5 sprint-2 run-s2
branch "$S" sprint-2
printf '{"fake": {"build": "error"}}\n' > "$S/vercel.json"
printf '#!/usr/bin/env bash\necho "this copy refuses to stop"\nexit 1\n' > "$S/ops/stop.sh"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 2"
B="$(git -C "$S" rev-parse HEAD)"
snap "$S" run-s2 5 reserve || fail "reserve s2: $(cat "$W/run-s2-reserve.json")"
snap "$S" run-s2 5 begin; snap "$S" run-s2 5 local || fail "local s2: $(cat "$W/run-s2-local.json")"
snap "$S" run-s2 5 remote && [ "$(field run-s2-remote verdict)" = repair ] && [ "$(field run-s2-remote class)" = build ] \
  && pass "a build error is repairable: verdict repair (class build), the log's reason given" || fail "s2 remote: $(cat "$W/run-s2-remote.json" "$W/run-s2-remote.err")"
grep -q "deploy configuration is broken" "$W/run-s2-remote.json" && pass "the build log's line is in the reason" || fail "reason: $(cat "$W/run-s2-remote.json")"
judge "$(live_state shop)" "$B" <<'PY'
import json, sys
st, b = json.loads(sys.argv[1]), sys.argv[2]
ok = b not in st["candidates"] and st["current"]["sha"] != b
print("ok   the failed attempt's candidate copy is retired; the copy before still serves" if ok else f"FAIL candidates {list(st['candidates'])} current {st['current']['sha']}")
PY
serves "$L1" "$A" && pass "the previous copy still answers $A" || fail "previous copy"
printf '{}\n' > "$S/vercel.json"   # the repair (an agent's edit, here by hand)
snap "$S" run-s2 5 scope && [ "$(field run-s2-scope paths)" = '["vercel.json"]' ] && pass "scope: the repair changed a deploy file only" || fail "scope: $(cat "$W/run-s2-scope.json")"
B2B="$(base_of "$S")"
snap "$S" run-s2 5 commit --kind coding --base "$B2B" --approved true --why "vercel.json no longer breaks the build" \
  && pass "commit: the approved repair committed and pushed, then validated" || fail "commit: $(cat "$W/run-s2-commit.json" "$W/run-s2-commit.err")"
B2="$(git -C "$S" rev-parse HEAD)"
judge "$S" "$B2" "$F/shop.git" <<'PY'
import json, os, subprocess, sys
s, b2, g = sys.argv[1:]
there = subprocess.run(["git", "--git-dir", g, "rev-parse", "refs/heads/sprint-2"], capture_output=True, text=True).stdout.strip()
print("ok   the repair's commit is on the remote at once" if there == b2 else f"FAIL remote {there} {b2}")
lines = open(os.path.join(s, "tests/changes.md")).read().splitlines()
print("ok   tests/changes.md gained its requirements: line" if any(l.startswith("requirements: deploy repair (snapshot attempt 1") for l in lines) else f"FAIL changes.md {lines}")
files = subprocess.run(["git", "-C", s, "show", "--name-only", "--format=", "HEAD"], capture_output=True, text=True).stdout.split()
print("ok   the commit holds the deploy file, the line and the frozen record only" if sorted(files) == ["docs/frozen.json", "tests/changes.md", "vercel.json"] else f"FAIL files {files}")
PY
snap "$S" run-s2 5 begin && [ "$(field run-s2-begin attempt)" = 2 ] && pass "attempt 2 at the repaired head" || fail "begin 2: $(cat "$W/run-s2-begin.json" "$W/run-s2-begin.err")"
snap "$S" run-s2 5 local && snap "$S" run-s2 5 remote && [ "$(field run-s2-remote verdict)" = pass ] && pass "attempt 2 passes" || fail "attempt 2: $(cat "$W/run-s2-remote.json")"
snap "$S" run-s2 5 cutover && pass "cutover at the repaired head" || fail "cutover s2: $(cat "$W/run-s2-cutover.json" "$W/run-s2-cutover.err")"
snap "$S" run-s2 5 evidence --base "$B2B" --product 1 --sprint 4 || fail "evidence s2"
judge "$(live_state shop)" "$A" "$B2" "$DS" "$W/run-s2-evidence.json" <<'PY'
import json, os, sys
st, a, b2, ds, ev = json.loads(sys.argv[1]), sys.argv[2], sys.argv[3], json.load(open(sys.argv[4])), json.load(open(sys.argv[5]))
ok = st["current"]["sha"] == b2 and a not in st["candidates"]
print("ok   the repaired head serves; the copy of the sprint before is retired" if ok else f"FAIL current {st['current']['sha']}")
left = [c for c in ds["containers"].values() if c["labels"].get("com.docker.compose.project", "").endswith(a[:8])]
print("ok   nothing of the retired copy is left in Docker" if not left else f"FAIL left {left}")
print("ok   its tree is removed" if not any(a[:12] in n for n in os.listdir(os.path.dirname(st["current"]["tree"]))) else "FAIL tree left")
print("ok   the evidence says the validation ran at the repaired head" if "repair" in ev["validation"] and ev["attempts"] == 2 else f"FAIL evidence {ev}")
PY

# Merge drift and a lost merge answer (the PR of S2).
echo 5 > "$W/art-run-s2/pr"
host t2a "$S" run-s2 .shared/scripts/snapshot-target.ts -i pr=5 -i kind=coding || fail "target s2: $(cat "$W/t2a.err")"
TMP="$FAKE_ROOT/other-clone"; gitc clone -q "$F/shop.git" "$TMP"
MAIN0="$(git --git-dir "$F/shop.git" rev-parse refs/heads/main)"
gitc -C "$TMP" commit -q --allow-empty -m "someone else's commit on main" && gitc -C "$TMP" push -q origin HEAD:main
host m2a "$S" run-s2 .shared/scripts/sprint-merge.ts -i product=1 -i pr=5 -i kind=coding && fail "merged with a moved base" || {
  grep -q "moved after the branch was cut" "$W/m2a.err" && pass "base drift: the merge stops, saying so on the issue" || fail "base drift: $(cat "$W/m2a.err")"; }
git --git-dir "$F/shop.git" update-ref refs/heads/main "$MAIN0"
gitc -C "$TMP" fetch -q origin && gitc -C "$TMP" switch -q -c x origin/sprint-2 && gitc -C "$TMP" commit -q --allow-empty -m "pushed past the snapshot" && gitc -C "$TMP" push -q origin HEAD:sprint-2
host m2b "$S" run-s2 .shared/scripts/sprint-merge.ts -i product=1 -i pr=5 -i kind=coding && fail "merged with a moved head" || {
  grep -q "is not this checkout's" "$W/m2b.err" && pass "head drift: the merge stops" || fail "head drift: $(cat "$W/m2b.err")"; }
git --git-dir "$F/shop.git" update-ref refs/heads/sprint-2 "$B2"
fset "st.setdefault('failures', []).append({'op': 'pr.merge', 'kind': 'unavailable', 'times': 1, 'apply': True, 'outcome': 'outcome_unknown'})"
host m2c "$S" run-s2 .shared/scripts/sprint-merge.ts -i product=1 -i pr=5 -i kind=coding && fail "a lost merge answer passed" || pass "a lost merge answer: the run stops (the forge may have merged)"
# A workflow resume runs the snapshot's target again (always_run) before the merge node: on the
# pull request merged at this head it answers as before, so nothing after it is redone.
host t2b "$S" run-s2 .shared/scripts/snapshot-target.ts -i pr=5 -i kind=coding \
  && [ "$(field t2b head)" = "$(field t2a head)" ] && [ "$(field t2b base)" = "$(field t2a base)" ] && [ "$(field t2b deploy)" = True ] \
  && pass "resumed after the lost answer: the target of the merged pull request answers as before" || fail "target after merge: $(cat "$W/t2b.out" "$W/t2b.err")"
if host m2d "$S" run-s2 .shared/scripts/sprint-merge.ts -i product=1 -i pr=5 -i kind=coding; then pass "resumed: the merged pull request is reconciled, not merged again"; else fail "resume: $(cat "$W/m2d.err")"; fi
judge "$FAKE_FORGE_STATE" "$F/shop.git" "$B2" "$W/m2d.out" <<'PY'
import json, subprocess, sys
st, g, b2, out = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], json.loads(open(sys.argv[4]).read())
main = subprocess.run(["git", "--git-dir", g, "rev-parse", "refs/heads/main"], capture_output=True, text=True).stdout.strip()
merges = int(subprocess.run(["git", "--git-dir", g, "rev-list", "--count", "--merges", main], capture_output=True, text=True).stdout)
it = next(i for i in st["items"] if i["key"] == "issue-4")
ok = out["commit"] == main and it["merged"]["commit"] == main and it["merged"]["via"] == "forge" and merges == 2
print("ok   the bookkeeping uses the forge's merge commit; one merge only" if ok else f"FAIL {out} {it.get('merged')} merges {merges}")
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
print("ok   the sprint is closed" if next(i for i in r["issues"] if i["number"] == 4)["state"] == "closed" else "FAIL not closed")
PY

# =============================================================================================
# E. S3: three failures: no merge, the reason on the issue, the previous copy still serving.
sprint shop 6 7 sprint-3 run-s3
branch "$S" sprint-3
printf '{"fake": {"build": "error"}}\n' > "$S/vercel.json"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 3"
snap "$S" run-s3 7 reserve || fail "reserve s3: $(cat "$W/run-s3-reserve.json")"
B3="$(base_of "$S")"
for n in 1 2 3; do
  snap "$S" run-s3 7 begin; snap "$S" run-s3 7 local || fail "local s3/$n"
  rc=0; snap "$S" run-s3 7 remote || rc=$?
  if [ "$n" -lt 3 ]; then
    [ "$(field run-s3-remote verdict)" = repair ] || fail "s3 attempt $n: $(cat "$W/run-s3-remote.json")"
    printf '{"fake": {"build": "error"}, "tries": %s}\n' "$n" > "$S/vercel.json"   # a repair that does not repair
    snap "$S" run-s3 7 scope && snap "$S" run-s3 7 commit --kind coding --base "$B3" --approved true --why "try $n" || fail "s3 commit $n: $(cat "$W/run-s3-commit.json")"
  else
    [ "$rc" = 1 ] && [ "$(field run-s3-remote verdict)" = stop ] && grep -q "3 attempts failed" "$W/run-s3-remote.json" \
      && pass "the third failure stops the snapshot: no attempt left" || fail "s3 attempt 3: rc $rc $(cat "$W/run-s3-remote.json")"
  fi
done
snap "$S" run-s3 7 begin && [ "$(field run-s3-begin attempt)" = 3 ] && pass "run again, the spent attempt is continued, never a fourth" || fail "begin after 3: $(cat "$W/run-s3-begin.json" "$W/run-s3-begin.err")"
snap "$S" run-s3 7 remote && fail "a spent attempt passed" || true
host rep3 "$S" run-s3 .shared/scripts/snapshot-report.ts -i pr=7 && fail "the report passed a stopped snapshot" || pass "report: the run fails, no merge"
judge "$FAKE_FORGE_STATE" "$(live_state shop)" "$B2" <<'PY'
import json, sys, urllib.request
st, live, b2 = json.load(open(sys.argv[1])), json.loads(sys.argv[2]), sys.argv[3]
r = next(x for x in st["repos"] if x["path"] == "acme/shop")
c = [x for x in next(i for i in r["issues"] if i["number"] == 6)["comments"] if x["body"].startswith("<!-- bdd:snapshot-stopped -->")]
ok = len(c) == 1 and "3 attempts failed" in c[0]["body"] and b2 in c[0]["body"]
print("ok   the reason is on the issue, with the copy that still serves" if ok else f"FAIL stop comment {c}")
rev = urllib.request.urlopen(live["current"]["url"] + "/__bdd/revision", timeout=5).read().decode()
print("ok   the previous copy still serves its commit" if live["current"]["sha"] == b2 and rev == b2 else f"FAIL current {live['current']['sha']} answers {rev}")
print("ok   no candidate of the stopped run is left" if not live["candidates"] else f"FAIL candidates {list(live['candidates'])}")
print("ok   the stopped run gave the reservation back" if live["reservation"] is None else f"FAIL reservation {live['reservation']}")
PY
echo 7 > "$W/art-run-s3/pr"
host m3 "$S" run-s3 .shared/scripts/sprint-merge.ts -i product=1 -i pr=7 -i kind=coding && fail "merged without evidence" || {
  grep -q "no snapshot evidence" "$W/m3.err" && pass "the merge refuses a pull request without snapshot evidence" || fail "m3: $(cat "$W/m3.err")"; }

# =============================================================================================
# F. S4: an outage stops the run, the attempt stays open; resumed, it continues (no debit) and
#    the old copy, whose stop refuses, is removed by its label.
sprint shop 8 9 sprint-4 run-s4
branch "$S" sprint-4
printf '<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>sprint 4</p>\n' > "$S/public/index.html"
printf '#!/usr/bin/env bash\ndocker compose -p "$NAME" -f compose.yaml -f "$BDD_COMPOSE_OVERRIDE" down -v\n' > "$S/ops/stop.sh"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 4"
C4="$(git -C "$S" rev-parse HEAD)"
snap "$S" run-s4 9 reserve; snap "$S" run-s4 9 begin; snap "$S" run-s4 9 local || fail "local s4"
vset 'st["failures"].append({"method": "POST", "path": "/v13/deployments", "status": 503, "times": 1})'
rc=0; snap "$S" run-s4 9 remote || rc=$?
[ "$rc" = 1 ] && [ "$(field run-s4-remote class)" = provider ] && [ "$(field run-s4-remote verdict)" = stop ] \
  && pass "an outage (503) stops the run with the reason: class provider, no repair" || fail "outage: rc $rc $(cat "$W/run-s4-remote.json")"
vset 'st["failures"].append({"method": "GET", "path": "/v9/projects", "status": 401, "times": 1})'
out="$(cd "$S" && python3 "$D/vercel.py" provision --repo github.com/acme/shop --phase provision)" || true
echo "$out" | grep -q '"class": "auth"' && echo "$out" | grep -q '"repairable": false' && pass "a refused credential (401) is class auth, not repairable" || fail "auth: $out"
snap "$S" run-s4 9 begin && [ "$(field run-s4-begin attempt)" = 1 ] && [ "$(field run-s4-begin resumed)" = True ] \
  && pass "resumed after the outage: the same attempt, nothing debited" || fail "resume s4: $(cat "$W/run-s4-begin.json")"
snap "$S" run-s4 9 local && snap "$S" run-s4 9 remote && [ "$(field run-s4-remote verdict)" = pass ] && pass "the resumed attempt passes" || fail "s4 remote: $(cat "$W/run-s4-remote.json")"
snap "$S" run-s4 9 cutover && pass "cutover s4" || fail "cutover s4: $(cat "$W/run-s4-cutover.json" "$W/run-s4-cutover.err")"
judge "$W/run-s4-cutover.json" "$(live_state shop)" "$B2" "$C4" "$DS" <<'PY'
import json, sys
out, st, b2, c4, ds = json.load(open(sys.argv[1])), json.loads(sys.argv[2]), sys.argv[3], sys.argv[4], json.load(open(sys.argv[5]))
ok = any("its stop failed" in p for p in out["problems"]) and st["current"]["sha"] == c4
print("ok   an old copy that refuses to stop is reported, and removed by its project's label" if ok else f"FAIL problems {out}")
left = [c for c in ds["containers"].values() if c["labels"].get("com.docker.compose.project", "").endswith(b2[:8])]
print("ok   nothing of it is left in Docker; its record is gone" if not left and b2 not in st["candidates"] else f"FAIL left {left} {list(st['candidates'])}")
PY
snap "$S" run-s4 9 release || true

# =============================================================================================
# G. Crash mid-attempt: the attempt is continued, the deployment found again, not made twice.
sprint shop 10 11 sprint-5 run-s5
branch "$S" sprint-5
printf '{"items": [1, 2, 3], "five": true}\n' > "$S/content/seed.json"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 5"
D5="$(git -C "$S" rev-parse HEAD)"
snap "$S" run-s5 11 reserve; snap "$S" run-s5 11 begin; snap "$S" run-s5 11 local || fail "local s5"
vset 'st["build_delay"] = 30'
(cd "$S" && WORKFLOW_ID=run-s5 ARTIFACTS_DIR="$W/art-run-s5" exec python3 "$D/snapshot.py" remote --repo github.com/acme/shop --pr 11) > "$W/s5-crash.out" 2>&1 &
RPID=$!
for _ in $(seq 1 100); do
  python3 -c 'import json,sys; st=json.load(open(sys.argv[1])); sys.exit(0 if any(d["meta"].get("bddSha")==sys.argv[2] for d in st["deployments"].values()) else 1)' "$VS" "$D5" && break
  sleep 0.1
done
sleep 0.5
kill -9 "$RPID" 2>/dev/null || true
wait "$RPID" 2>/dev/null || true
vset 'st["build_delay"] = 0'
snap "$S" run-s5 11 begin && [ "$(field run-s5-begin attempt)" = 1 ] && pass "after the crash: the same attempt, the budget kept" || fail "s5 begin: $(cat "$W/run-s5-begin.json")"
snap "$S" run-s5 11 local && snap "$S" run-s5 11 remote && [ "$(field run-s5-remote verdict)" = pass ] || fail "s5 remote: $(cat "$W/run-s5-remote.json" "$W/run-s5-remote.err")"
judge "$VS" "$D5" <<'PY'
import json, sys
st, d5 = json.load(open(sys.argv[1])), sys.argv[2]
n = sum(1 for d in st["deployments"].values() if d["meta"].get("bddSha") == d5)
print("ok   one deployment of the head: the crashed attempt's, found again" if n == 1 else f"FAIL {n} deployments of {d5}")
PY
snap "$S" run-s5 11 release || true

# =============================================================================================
# H. A repair outside its scope; a wrong commit; a seed that loads nothing; a failed alias switch.
sprint shop 12 13 sprint-6 run-s6
branch "$S" sprint-6
printf '{"fake": {"build": "error"}}\n' > "$S/vercel.json"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 6"
snap "$S" run-s6 13 reserve; snap "$S" run-s6 13 begin; snap "$S" run-s6 13 local; snap "$S" run-s6 13 remote
printf '{}\n' > "$S/vercel.json"; printf 'changed by the repair\n' >> "$S/README.md"
rc=0; snap "$S" run-s6 13 scope || rc=$?
[ "$rc" = 1 ] && grep -q "README.md is not a deploy file" "$W/run-s6-scope.json" && pass "a repair outside its scope stops the snapshot, naming the file" || fail "scope: rc $rc $(cat "$W/run-s6-scope.json")"
gitc -C "$S" checkout -q -- README.md
ln -sf /etc/hosts "$S/content/seed.json.new" && mv -f "$S/content/seed.json.new" "$S/content/seed.json"
rc=0; snap "$S" run-s6 13 scope || rc=$?
[ "$rc" = 1 ] && grep -q "content/seed.json is a link" "$W/run-s6-scope.json" && pass "a deploy file turned into a link is out of scope" || fail "link scope: rc $rc $(cat "$W/run-s6-scope.json")"
rc=0; snap "$S" run-s6 13 commit --kind coding --base "$(base_of "$S")" --approved true --why x || rc=$?
[ "$rc" = 1 ] && pass "nothing out of scope is committed" || fail "committed out of scope"
gitc -C "$S" checkout -q -- content/seed.json vercel.json
snap "$S" run-s6 13 release || true

sprint shop 14 15 sprint-7 run-s7
branch "$S" sprint-7
printf '{"fake": {"revision": "wrong"}}\n' > "$S/vercel.json"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 7"
snap "$S" run-s7 15 reserve; snap "$S" run-s7 15 begin; snap "$S" run-s7 15 local; snap "$S" run-s7 15 remote
[ "$(field run-s7-remote verdict)" = repair ] && [ "$(field run-s7-remote class)" = revision ] && pass "a deployment answering another commit: class revision, repairable" || fail "wrong sha: $(cat "$W/run-s7-remote.json")"
snap "$S" run-s7 15 release || true

sprint shop 16 17 sprint-8 run-s8
branch "$S" sprint-8
printf '{"items": []}\n' > "$S/content/seed.json"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 8"
snap "$S" run-s8 17 reserve; snap "$S" run-s8 17 begin; snap "$S" run-s8 17 local; snap "$S" run-s8 17 remote
[ "$(field run-s8-remote verdict)" = repair ] && [ "$(field run-s8-remote class)" = seed ] && grep -q "loaded no content" "$W/run-s8-remote.json" \
  && pass "a seed that answers 200 and loads nothing: class seed" || fail "empty seed: $(cat "$W/run-s8-remote.json")"
snap "$S" run-s8 17 release || true

sprint shop 18 19 sprint-9 run-s9
branch "$S" sprint-9
printf '<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>sprint 9</p>\n' > "$S/public/index.html"
(cd "$S" && python3 "$AP/.shared/gates/frozen.py" record >/dev/null)
commit "$S" "sprint 9"
H9="$(git -C "$S" rev-parse HEAD)"
before="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["aliases"]["shop.vercel.app"])' "$VS")"
snap "$S" run-s9 19 reserve; snap "$S" run-s9 19 begin; snap "$S" run-s9 19 local; snap "$S" run-s9 19 remote
vset 'st["failures"].append({"method": "POST", "path": "/v2/deployments", "status": 500, "times": 1})'
rc=0; snap "$S" run-s9 19 cutover || rc=$?
judge "$rc" "$W/run-s9-cutover.json" "$(live_state shop)" "$C4" "$H9" "$VS" "$before" <<'PY'
import json, sys
rc, out, st, c4, h9, vs, before = sys.argv[1], json.load(open(sys.argv[2])), json.loads(sys.argv[3]), sys.argv[4], sys.argv[5], json.load(open(sys.argv[6])), sys.argv[7]
ok = rc == "1" and "permanent address was not switched" in out.get("reason", "")
print("ok   a failed alias switch stops the run with the reason" if ok else f"FAIL alias {rc} {out}")
ok = st["current"]["sha"] == c4 and vs["aliases"]["shop.vercel.app"] == before and h9 not in st["candidates"]
print("ok   the permanent address and the kept copy stay where they were; the candidate is retired" if ok else f"FAIL after alias failure {st['current']['sha']} {vs['aliases']} {list(st['candidates'])}")
PY
snap "$S" run-s9 19 release || true

# =============================================================================================
# I. A product without a deploy target: no deployment and no kept copy; the evidence says so.
mkproduct plain plain nodeploy
PL="$FAKE_ROOT/p/plain"
sprint plain 2 3 sprint-1 run-p1
branch "$PL" sprint-1
printf 'more\n' >> "$PL/README.md"; commit "$PL" "plain sprint"
host tp "$PL" run-p1 .shared/scripts/snapshot-target.ts -i pr=3 -i kind=coding && [ "$(field tp deploy)" = False ] \
  && pass "target: no deploy target" || fail "plain target: $(cat "$W/tp.out" "$W/tp.err")"
snap "$PL" run-p1 3 reserve && snap "$PL" run-p1 3 evidence --base "$(base_of "$PL")" --product 1 --sprint 2 \
  && [ "$(field run-p1-evidence deploy)" = False ] && pass "the evidence of a product without a deploy target" || fail "plain evidence: $(cat "$W/run-p1-evidence.json" "$W/run-p1-evidence.err")"
snap "$PL" run-p1 3 recheck --base "$(base_of "$PL")" && pass "its merge recheck passes without copies" || fail "plain recheck: $(cat "$W/run-p1-recheck.json")"
judge "$(live_state plain)" <<'PY'
import json, sys
st = json.loads(sys.argv[1])
print("ok   no kept copy and no candidate for it" if st["current"] is None and not st["candidates"] else f"FAIL {st}")
PY

# =============================================================================================
# J. The foundation's rehearsal: the working tree (tracked and untracked) as a candidate, deployed
#    once per tree; git, the one program vercel.py starts, never sees the token.
mkdir -p "$FAKE_ROOT/gitspy"
printf '#!/bin/bash\n{ printf "argv:"; printf " %%q" "$@"; echo; env; } >> %q\nexec /usr/bin/git "$@"\n' "$FAKE_ROOT/gitspy.log" > "$FAKE_ROOT/gitspy/git"
chmod +x "$FAKE_ROOT/gitspy/git"
printf '<p>fake-framework-marker</p><p>seeded {{seeded}}</p><p>untracked</p>\n' > "$S/public/extra.html"
snap "$S" run-r 19 rehearse && [ "$(field run-r-rehearse verdict)" = pass ] && pass "rehearse: the working tree deployed and checked" || fail "rehearse: $(cat "$W/run-r-rehearse.json" "$W/run-r-rehearse.err")"
CAND="$(field run-r-rehearse candidate)"
PATH="$FAKE_ROOT/gitspy:$PATH" snap "$S" run-r 19 rehearse || fail "rehearse again"
judge "$VS" "$CAND" "$S" <<'PY'
import base64, json, subprocess, sys
vs, cand, s = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
deps = [d for d in vs["deployments"].values() if d["meta"].get("bddSha") == cand]
print("ok   the same tree is deployed once" if len(deps) == 1 else f"FAIL {len(deps)} deployments of the candidate")
files = {f["file"] for f in deps[0]["files"]} if deps else set()
print("ok   the untracked file went with the candidate" if "public/extra.html" in files else f"FAIL files {sorted(files)}")
head = subprocess.run(["git", "-C", s, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
status = subprocess.run(["git", "-C", s, "status", "--porcelain"], capture_output=True, text=True).stdout
print("ok   HEAD and the index are untouched" if cand != head and "?? public/extra.html" in status else f"FAIL {head} {status}")
PY
rm -f "$S/public/extra.html"

# =============================================================================================
# K. The token: in no file, log, issue comment, product environment or argument but its own file.
judge "$FAKE_ROOT" "$BDD_DEPLOY_ENV" "$VS" <<'PY'
import json, os, sys
root, cred, vs = sys.argv[1:]
token = next(l.split("=", 1)[1].strip() for l in open(cred) if l.startswith("VERCEL_TOKEN="))
skip = {os.path.realpath(cred), os.path.realpath(os.path.join(root, "creds", "dir", "open.env"))}
hits, scanned = [], 0
for base, dirs, files in os.walk(root):
    for f in files:
        p = os.path.join(base, f)
        if os.path.islink(p) or os.path.realpath(p) in skip:
            continue
        try:
            data = open(p, "rb").read()
        except OSError:
            continue
        scanned += 1
        if token.encode() in data:
            hits.append(os.path.relpath(p, root))
print(f"ok   the token is in no file but its own ({scanned} files: logs, the forge, the ledger, the states, the product's environment)" if not hits else f"FAIL the token is in {hits}")
env = open(os.path.join(root, "envdump.txt")).read() if os.path.isfile(os.path.join(root, "envdump.txt")) else ""
print("ok   the product's build ran and its environment holds no token and no VERCEL_ name" if env and "VERCEL" not in env else f"FAIL envdump {env[:300]}")
spy = open(os.path.join(root, "gitspy.log")).read() if os.path.isfile(os.path.join(root, "gitspy.log")) else ""
print("ok   git, started by the provider operations, got no token in its arguments or environment" if "argv:" in spy and token not in spy and "VERCEL_TOKEN" not in spy else f"FAIL gitspy {spy[:200]}")
st = json.load(open(vs))
print("ok   the API calls carried the token, in their header only" if any(a["ok"] for a in st["auth"]) else "FAIL auth")
print("ok   nothing was ever deleted on the provider" if not st["deletes"] else f"FAIL deletes {st['deletes']}")
PY

echo "== $fails failed"
exit $((fails ? 1 : 0))
