# The foundation sprint's own build (plan step 6), inside fakes/run's wall. Three parts (the dry
# runs of both ships' graphs moved to fakes/ships with v4's ships):
#   A. the shared sprint scripts on a foundation ticket and a coding one, through the fake host
#      (backed by real refs): the claim of each kind refuses the other, refuses a run holding the
#      deploy token; the labels leave another kind's ticket alone; the draft pull request opens
#      from the pushed branch; the fake host refuses what GitHub's adapter refuses;
#   B. the seal: the frozen set without the foundation's unsealed files until the seal, the
#      deploy files named by the architecture, validate.sh's mode when none is given;
#   C. the author's check (author_check.py) with a stand-in validation: a failing gate is for the
#      author's next round, a missing credential stops;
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
export GIT_CONFIG_GLOBAL="$FAKE_ROOT/gitconfig"
printf '[user]\n\tname = fake\n\temail = fake@example.invalid\n[init]\n\tdefaultBranch = main\n' > "$GIT_CONFIG_GLOBAL"

# =============================================================================================
# A. The shared sprint scripts.
F="$FAKE_ROOT/forge"; mkdir -p "$F"
export FAKE_FORGE_STATE="$F/state.json"
git init -q --bare -b main "$F/shop.git"
cat > "$F/state.json" <<'EOF'
{"repos": [{"host": "github.com", "path": "acme/shop", "git": "shop.git",
  "labels": [{"name": "bdd-sprint"}],
  "issues": [
    {"number": 1, "title": "the product", "body": "<!-- bdd:product -->", "labels": ["bdd-product"]},
    {"number": 4, "title": "Foundation", "body": "<!-- bdd:sprint 1 @foundation -->\nThe foundation.", "labels": ["bdd-sprint"]},
    {"number": 6, "title": "Sprint home", "body": "<!-- bdd:sprint 1 home -->\nA coding sprint.", "labels": ["bdd-sprint"]}]}],
 "items": [{"key": "issue-4", "projectKey": "acme/shop", "runs": ["run-f", "run-f-coding", "run-f-token"]},
           {"key": "issue-6", "projectKey": "acme/shop", "runs": ["run-c"]}]}
EOF
cat > "$F/publish.ts" <<EOF
import { readFileSync } from 'node:fs';
import { emit } from 'archon:script';
import { publish } from '$PACK/.bdd/tickets.ts';
const spec = JSON.parse(readFileSync(process.argv[2], 'utf8'));
emit(publish({ repo: { host: 'github.com', path: 'acme/shop' }, number: spec.number }, spec.sections, { progress: ['requirements'] }));
EOF
C="$FAKE_ROOT/checkout"
git init -q -b main "$C"
git -C "$C" remote add origin https://github.com/acme/shop.git
git -C "$C" config "url.$F/shop.git.insteadOf" https://github.com/acme/shop.git
printf '# shop\n' > "$C/README.md"; gitc -C "$C" add -A; gitc -C "$C" commit -qm base; gitc -C "$C" push -q origin main
gitc -C "$C" switch -q -c foundation
BASE="$(git -C "$C" rev-parse HEAD)"
# The tickets as a requirements workflow publishes them (v4): whole files and the sprint order
# (C4) at docs/order.yaml, gathered against the checkout's base.
python3 - "$F" "$BASE" <<'PY'
import hashlib, json, sys
f, base = sys.argv[1], sys.argv[2]
files = {"docs/architecture/app.yaml": "version: 2\napp: {}\n", ".alint.yml": "rules: []\n",
         "docs/requirements/plan/features.yaml": "features: []\n"}
order = {"order": 1, "revision": 1, "sprint": 4, "product": 1, "kind": "foundation", "features": [], "base": base,
         "files": [{"path": p, "sha256": hashlib.sha256(c.encode()).hexdigest()} for p, c in files.items()],
         "done": "foundation", "review": [], "operator": []}
json.dump({"number": 4, "sections": [{"kind": "file", "path": p, "content": c} for p, c in files.items()]
           + [{"kind": "file", "path": "docs/order.yaml", "content": json.dumps(order)}]}, open(f"{f}/spec4.json", "w"))
json.dump({"number": 6, "sections": [
    {"kind": "file", "path": "docs/requirements/home.yaml", "content": "feature: home\n"}]}, open(f"{f}/spec6.json", "w"))
PY
for n in 4 6; do
  FAKE_FORGE_LOG="$F/publish.log" "$H" -C "$F" "$F/publish.ts" "$F/spec$n.json" > "$F/publish$n.out" 2> "$F/publish$n.err" || fail "publish $n: $(cat "$F/publish$n.err")"
done
host() {  # host <name> <run> <script> [host.sh args]: out/err/log in $F/<name>.*
  local name="$1" run="$2" script="$3"; shift 3
  mkdir -p "$F/art-$name"
  FAKE_FORGE_LOG="$F/$name.log" "$H" -C "$C" -e WORKFLOW_ID="$run" -e ARTIFACTS_DIR="$F/art-$name" -e BASE_BRANCH=main "$@" "$script" \
    > "$F/$name.out" 2> "$F/$name.err"
}
writes() { python3 -c 'import json,sys; print(sum(1 for l in open(sys.argv[1]) if json.loads(l)["write"]))' "$F/$1.log" 2>/dev/null || echo 0; }

if host claim-f run-f .shared/scripts/sprint-claim.ts -i kind=foundation; then
  judge "$F/claim-f.out" "$BASE" "$C" <<'PY'
import json, os, sys
out, base, c = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
ok = out["kind"] == "foundation" and out["features"] == [] and out["base"] == base and out["product"] == 1 \
    and os.path.isfile(os.path.join(c, "docs/architecture/app.yaml")) and os.path.isfile(os.path.join(c, "docs/requirements/plan/features.yaml")) \
    and out["order"] == "docs/order.yaml" and out["revision"] == 1 and out["unseal"] == [] and out["mutate"] == ""
print("ok   taking the order (foundation): no feature, the base it branches from, its files whole, the order checked" if ok else f"FAIL claim {out}")
PY
else fail "claim foundation: $(cat "$F/claim-f.err")"; fi
host claim-fc run-f-coding .shared/scripts/sprint-claim.ts -i kind=coding && fail "the coding claim took the foundation" || {
  grep -q "which bdd-foundation-ship builds, not bdd-sprint-ship" "$F/claim-fc.err" && [ "$(writes claim-fc)" = 0 ] && pass "the coding claim refuses the foundation, writing nothing" || fail "claim-fc: $(cat "$F/claim-fc.err")"; }
host claim-c run-c .shared/scripts/sprint-claim.ts -i kind=foundation && fail "the foundation's claim took a coding sprint" || {
  grep -q "which bdd-sprint-ship builds, not bdd-foundation-ship" "$F/claim-c.err" && [ "$(writes claim-c)" = 0 ] && pass "the foundation's claim refuses a coding sprint, writing nothing" || fail "claim-c: $(cat "$F/claim-c.err")"; }
host claim-t run-f-token .shared/scripts/sprint-claim.ts -i kind=foundation -e VERCEL_TOKEN=a-stand-in && fail "a run holding the token claimed" || {
  grep -q "VERCEL_TOKEN in its environment" "$F/claim-t.err" && pass "a run whose environment holds the deploy token is refused" || fail "claim-t: $(cat "$F/claim-t.err")"; }
host labels-c run-c .shared/scripts/sprint-labels.ts -i kind=foundation && [ "$(writes labels-c)" = 0 ] \
  && pass "the foundation's labels node leaves a coding sprint's labels alone" || fail "labels-c: $(cat "$F/labels-c.err")"
host labels-f run-f .shared/scripts/sprint-labels.ts -i kind=foundation && grep -q "bdd-sprint-blocked" "$F/labels-f.out" \
  && pass "a foundation still open at the run's end is labelled blocked" || fail "labels-f: $(cat "$F/labels-f.out" "$F/labels-f.err")"
gitc -C "$C" add -A; gitc -C "$C" commit -qm "architecture: foundation"
if host open-f run-f .shared/scripts/sprint-open-pr.ts -i kind=foundation -i title=Foundation -i create=true; then
  judge "$F/state.json" "$(git -C "$C" rev-parse HEAD)" <<'PY'
import json, sys
st, head = json.load(open(sys.argv[1])), sys.argv[2]
pr = [p for p in st["repos"][0]["pulls"] if p["head"] == "foundation"]
ok = len(pr) == 1 and pr[0]["draft"] and pr[0]["head_revision"] == head and "`seal:`" in pr[0]["body"]
print("ok   sprint-open-pr (foundation) pushes the branch and opens the draft from it, worded for the foundation" if ok else f"FAIL pr {pr}")
PY
else fail "open-pr: $(cat "$F/open-pr.err")"; fi
# The fake host refuses what GitHub's adapter refuses (step 2 review, I4).
cat > "$F/faithful.ts" <<EOF
import { forge, ForgeError } from 'archon:script';
const repo = { host: 'github.com', path: 'acme/shop' };
const out: Record<string, string> = {};
const tryOp = (name: string, f: () => unknown) => {
  try { f(); out[name] = 'applied'; } catch (e) { out[name] = e instanceof ForgeError ? \`\${e.kind}/\${e.mutation?.outcome ?? '-'}\` : String(e); }
};
tryOp('upsert-without-marker', () => forge('workitem.comment.upsert', { subject: { kind: 'issue', ref: { repo, number: 4 } }, marker: '<!-- m -->', body: 'no marker here' }));
tryOp('pr-missing-branch', () => forge('pr.create', { repo, headRepo: repo, head: 'never-pushed', headRevision: '1'.repeat(40), base: 'main', title: 't', body: '', draft: true }));
tryOp('pr-other-revision', () => forge('pr.create', { repo, headRepo: repo, head: 'main', headRevision: '1'.repeat(40), base: 'foundation', title: 't', body: '', draft: true }));
tryOp('merge-base-condition', () => forge('pr.merge', { ref: { repo, number: 7 }, method: 'merge', conditions: { head: '1'.repeat(40), base: 'main' } }));
console.log(JSON.stringify(out));
EOF
host faithful run-f "$F/faithful.ts" || fail "faithful: $(cat "$F/faithful.err")"
judge "$F/faithful.out" "$F/state.json" <<'PY'
import json, sys
out, st = json.loads(open(sys.argv[1]).read()), json.load(open(sys.argv[2]))
issue = next(i for i in st["repos"][0]["issues"] if i["number"] == 4)
ok = out["upsert-without-marker"] == "invalid_request/refused" and not any(c["body"] == "no marker here" for c in issue["comments"])
print("ok   a comment upsert whose body does not begin with its marker is refused, nothing written" if ok else f"FAIL upsert {out}")
print("ok   a pull request from a branch the forge lacks is refused" if out["pr-missing-branch"].startswith("not_found") else f"FAIL missing branch {out}")
print("ok   a pull request created at another revision than asked is applied but unverified" if out["pr-other-revision"] == "invalid_response/verification_failed" else f"FAIL revision {out}")
print("ok   a merge condition other than head is refused (GitHub enforces only head)" if out["merge-base-condition"].startswith("unsupported_op") else f"FAIL merge base {out}")
PY

# =============================================================================================
# B. The seal and the mode.
G="$PACK/.shared/gates"
T="$FAKE_ROOT/tree"
mkdir -p "$T/docs/architecture" "$T/ops"
git init -q -b main "$T"
printf '# t\n' > "$T/README.md"; gitc -C "$T" add -A; gitc -C "$T" commit -qm base
cat > "$T/docs/architecture/app.yaml" <<'YAML'
version: 2
app:
  compose: compose.yaml
  services: [web]
  web: {service: web, container_port: 8000}
  build: [bash, ops/build.sh]
  start: [bash, ops/start.sh]
  stop: [bash, ops/stop.sh]
  reset: [bash, ops/reset.sh]
  dirty: [bash, ops/dirty.sh]
  fingerprint: [bash, ops/fingerprint.sh]
  ready: {path: /__bdd/ready, timeout_seconds: 20}
  revision: /__bdd/revision
  probes: [{path: /, status: 200, contains: marker}]
deploy:
  provider: vercel
  project: tree
  build: vercel
  files: [vercel.json, content/seed.json]
  probes: [{path: /, status: 200, contains: marker}]
YAML
printf '{"base": "x", "kind": "foundation"}\n' > "$T/docs/foundation.json"
fz() { (cd "$T" && python3 "$G/frozen.py" "$@" 2>&1); }
out="$(fz record)" && fail "a full record passed with the foundation's files missing" || pass "a full record refuses while a named file is missing ($(echo "$out" | head -1))"
out="$(fz record --unsealed)" && pass "record --unsealed: the architecture frozen without the files the foundation writes later" || fail "record --unsealed: $out"
judge "$T/docs/frozen.json" "$(fz unsealed)" <<'PY'
import json, sys
rec, unsealed = json.load(open(sys.argv[1])), json.loads(sys.argv[2])
ok = "docs/architecture/app.yaml" in rec and "docs/foundation.json" in rec and not any(p in rec for p in unsealed)
want = {"compose.yaml", "ops/build.sh", "vercel.json", "content/seed.json", "docs/deploy.json"}
print("ok   the unsealed set: the lifecycle scripts, the Compose file, the deploy files, docs/deploy.json; none recorded" if ok and want <= set(unsealed) else f"FAIL {sorted(rec)} {unsealed}")
PY
for f in compose.yaml ops/build.sh ops/start.sh ops/stop.sh ops/reset.sh ops/dirty.sh ops/fingerprint.sh vercel.json content/seed.json docs/deploy.json; do
  mkdir -p "$T/$(dirname "$f")"; printf 'x\n' > "$T/$f"
done
out="$(fz check --unsealed)" && pass "check --unsealed: the foundation's files may be added before the seal" || fail "check --unsealed: $out"
out="$(fz check)" && fail "a strict check let the unsealed files through" || pass "a strict check names them added"
printf 'changed\n' >> "$T/docs/foundation.json"
out="$(fz check --unsealed)" && fail "check --unsealed let docs/foundation.json change" || pass "docs/foundation.json stays frozen before the seal"
gitc -C "$T" checkout -q -- . 2>/dev/null || true
printf '{"base": "x", "kind": "foundation"}\n' > "$T/docs/foundation.json"
out="$(fz record)" && pass "the seal: a full record once every file is there" || fail "seal: $out"
printf 'y\n' >> "$T/vercel.json"
out="$(fz check --unsealed)" && fail "after the seal a deploy file changed unnoticed" || { echo "$out" | grep -q "changed vercel.json" && pass "after the seal, check --unsealed is strict: a changed deploy file is named" || fail "after seal: $out"; }
printf 'x\n' > "$T/vercel.json"
T0="$(git -C "$T" rev-parse HEAD)"
out="$(cd "$T" && python3 "$G/foundation_history.py" kind --base "$T0")"
[ "$out" = coding ] && pass "validate.sh with no mode: an uncommitted docs/foundation.json steers nothing" || fail "kind uncommitted: $out"
gitc -C "$T" add -A; gitc -C "$T" commit -qm foundation
out="$(cd "$T" && python3 "$G/foundation_history.py" kind --base "$T0")"
[ "$out" = foundation ] && pass "validate.sh with no mode: the base lacks docs/foundation.json and HEAD has it: foundation" || fail "kind: $out"
printf 'z\n' >> "$T/content/seed.json"; (cd "$T" && python3 "$G/frozen.py" record >/dev/null)
out="$(fz check --unsealed --committed)" && fail "a rewritten record passed --committed" || pass "check --committed: a record rewritten in the tree (not committed) is refused"
gitc -C "$T" checkout -q -- docs/frozen.json content/seed.json
out="$(fz check --unsealed --committed)" && pass "check --committed passes on the committed record" || fail "committed: $out"
out="$(cd "$T" && python3 "$G/foundation_history.py" kind --base HEAD)"
[ "$out" = coding ] && pass "a base that holds the foundation: coding" || fail "kind after: $out"
out="$(cd "$T" && python3 "$G/launch.py" form --kind foundation 2>&1)" || true
python3 - "$T" <<'PY' && pass "the deploy section requires deploy.files" || fail "deploy.files not required"
import sys, yaml
sys.path.insert(0, __import__("os").environ["PACK"] + "/.shared/gates")
import appform
doc = yaml.safe_load(open(sys.argv[1] + "/docs/architecture/app.yaml"))
del doc["deploy"]["files"]
problems = []
appform.deploy_problems(doc["deploy"], problems, sys.argv[1])
sys.exit(0 if any("deploy.files" in p for p in problems) else 1)
PY

# =============================================================================================
# C. The author's check, with a stand-in validation.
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
printf '#!/usr/bin/env bash\nset -euo pipefail\necho "== stand-in: $*"\nexit "$(cat "$(dirname "$0")/validate.exit" 2>/dev/null || echo 0)"\n' > "$AP/.shared/gates/validate.sh"
export BDD_LIVE_DIR="$FAKE_ROOT/live"
export BDD_DEPLOY_ENV="$FAKE_ROOT/no-such-credential"
ac() { (cd "$T" && WORKFLOW_ID=run-a python3 "$AP/.shared/deploy/author_check.py" --repo github.com/acme/tree --pr 2 --base "$BASE" 2>&1); }
echo 1 > "$AP/.shared/gates/validate.exit"
out="$(ac)" && rc=0 || rc=$?
[ "$rc" = 0 ] && echo "$out" | grep -q '"verdict": "repair"' && echo "$out" | grep -q '"stage": "gates"' \
  && pass "a failing gate: verdict repair, for the author's next round (no rehearsal)" || fail "gates: rc $rc $out"
echo 0 > "$AP/.shared/gates/validate.exit"
out="$(ac)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q '"verdict": "stop"' && echo "$out" | grep -q '"class": "token"' \
  && pass "the gates pass, the rehearsal has no credential: stop (no author round can fix it)" || fail "token: rc $rc $out"
sed -i '' '/^deploy:/,$d' "$T/docs/architecture/app.yaml"
out="$(ac)" && rc=0 || rc=$?
[ "$rc" = 0 ] && echo "$out" | grep -q '"verdict": "pass"' && pass "no deploy target: the gates alone decide" || fail "nodeploy: rc $rc $out"

# The loops' ends (a dry run without code does not run them): each loop ends only on a pass.
judge "$PACK" <<'PY'
import subprocess, sys, yaml
pack = sys.argv[1]
def until(path, group):
    doc = yaml.safe_load(open(f"{pack}/{path}"))
    return next(n for n in doc["nodes"] if n["id"] == group)["loop_group"]["until_bash"]
cases = [("bdd-snapshot/bdd-snapshot.yaml", "attempts", "$remote.output.verdict")]
for path, group, ref in cases:
    body = until(path, group)
    got = {v: subprocess.run(["bash", "-c", body.replace(ref, f"'{v}'")]).returncode == 0 for v in ("pass", "repair", "stop")}
    print(f"ok   {group}: ends on pass only (repair: another round; stop: the node failed before)" if got == {"pass": True, "repair": False, "stop": False} else f"FAIL {group} until {got}")
PY

echo "== $fails failed"
exit $((fails ? 1 : 0))
