# The fake host (fakes/lib/fake-host.py, run through fakes/lib/host.sh) runs real pack scripts
# end to end with no Archon and no forge: the pack's own publish() files sprint tickets on a
# fake issue, .shared/scripts/sprint-claim.ts (kind coding) unpacks one into a checkout and labels the sprint, and a
# ticket naming .GIT/config or ../x writes nothing. Runs inside fakes/run's wall; every file is
# in $FAKE_ROOT.
H="$FAKES/lib/host.sh"
FH="$FAKES/lib/fake-host.py"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }
# judge <python program on stdin> <args>: the program prints ok/FAIL lines; a crash is a FAIL.
judge() {
  local out rc
  out="$(python3 - "$@" 2>&1)" && rc=0 || rc=$?
  echo "$out"
  fails=$((fails + $(grep -c '^FAIL' <<<"$out" || true)))
  if ((rc != 0)) && ! grep -q '^FAIL' <<<"$out"; then fail "a check crashed (exit $rc)"; fi
}

# The fake forge's world: one repository and three sprint issues. #7 is on a run's item.
seed() {
  mkdir -p "$1"
  cat > "$1/state.json" <<'EOF'
{
  "repos": [{
    "host": "github.com", "path": "acme/shop",
    "labels": [{"name": "bdd-sprint", "color": "c5def5", "description": "A sprint ticket"}],
    "issues": [
      {"number": 7, "title": "Sprint 1: cart", "labels": ["bdd-sprint", "bdd-sprint-blocked"],
       "body": "<!-- bdd:sprint 3 cart+checkout -->\nThe first sprint of product #3."},
      {"number": 8, "title": "Sprint 2", "labels": ["bdd-sprint"],
       "body": "<!-- bdd:sprint 3 cart -->\nOne good path and one under .GIT."},
      {"number": 9, "title": "Sprint 3", "labels": ["bdd-sprint"],
       "body": "<!-- bdd:sprint 3 cart -->\nA path that climbs out of the checkout."}
    ]
  }],
  "items": [{"key": "issue-7", "projectKey": "acme/shop", "runs": ["run-claim-7"]}]
}
EOF
}
W="$FAKE_ROOT/forge"
seed "$W"
export FAKE_FORGE_STATE="$W/state.json"

# A ticket is written the way the pack writes it: .bdd/tickets.ts publish(), through the fake.
cat > "$W/publish.ts" <<EOF
import { readFileSync } from 'node:fs';
import { emit } from 'archon:script';
import { publish, type Section } from '$PACK/.bdd/tickets.ts';
const spec = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const sections: Section[] = spec.sections.map((s: { path: string; kind: Section['kind']; text?: string; base64?: string }) => ({
  path: s.path,
  kind: s.kind,
  content: s.base64 === undefined ? s.text : new Uint8Array(Buffer.from(s.base64, 'base64')),
}));
emit(publish({ repo: spec.repo, number: spec.number }, sections, spec.options ?? {}));
EOF
python3 - "$W" <<'PY'
import base64, json, os, sys
w = sys.argv[1]
repo = {"host": "github.com", "path": "acme/shop"}
big = "".join(f"line {i:05d} of a file longer than one comment holds\n" for i in range(1500))
binary = bytes(range(256)) * 3
specs = {
    7: [{"kind": "file", "path": "docs/requirements/cart.yaml", "text": "feature: cart\nscenarios:\n  - add an item\n"},
        {"kind": "file", "path": "tests/e2e/big.txt", "text": big},
        {"kind": "file64", "path": "assets/logo.bin", "base64": base64.b64encode(binary).decode()},
        {"kind": "delta", "path": "docs/requirements/home.yaml", "text": "add:\n  - scenario: the cart badge\n"}],
    8: [{"kind": "file", "path": "docs/ok.yaml", "text": "ok: true\n"},
        {"kind": "file", "path": ".GIT/config", "text": "[core]\n\thooksPath = /tmp/evil\n"}],
    9: [{"kind": "file", "path": "../x", "text": "escaped\n"}],
}
for n, sections in specs.items():
    # #8 and #9 are published as a requirements workflow publishes (so their paths are what is refused).
    options = {} if n == 7 else {"complete": True, "progress": ["requirements"]}
    with open(os.path.join(w, f"spec{n}.json"), "w") as f:
        json.dump({"repo": repo, "number": n, "sections": sections, "options": options}, f)
with open(os.path.join(w, "expect7.json"), "w") as f:
    json.dump({"docs/requirements/cart.yaml": specs[7][0]["text"],
               "tests/e2e/big.txt": big, "assets/logo.bin:b64": base64.b64encode(binary).decode(),
               "delta": specs[7][3]["text"]}, f)
PY

publish() {  # publish <dir holding state.json> <issue>
  FAKE_FORGE_STATE="$1/state.json" FAKE_FORGE_LOG="$1/publish.log" \
    "$H" -C "$1" "$W/publish.ts" "$W/spec$2.json" > "$1/publish$2.out" 2> "$1/publish$2.err"
}

# 1. publish() through the fake: comments in the tickets format, a manifest in the body.
if publish "$W" 7; then pass "publish() files sprint #7 through the fake forge"; else fail "publish #7: $(cat "$W/publish7.err")"; fi
judge "$W" <<'PY'
import json, os, sys
w = sys.argv[1]
st = json.load(open(os.path.join(w, "state.json")))
issue = next(i for i in st["repos"][0]["issues"] if i["number"] == 7)
heads = sorted(c["body"].split("\n", 1)[0] for c in issue["comments"])
want = sorted(["<!-- bdd:file docs/requirements/cart.yaml part 1/1 -->", "<!-- bdd:file tests/e2e/big.txt part 1/2 -->",
               "<!-- bdd:file tests/e2e/big.txt part 2/2 -->", "<!-- bdd:file64 assets/logo.bin part 1/1 -->",
               "<!-- bdd:delta docs/requirements/home.yaml part 1/1 -->"])
print("ok   one marked comment per part" if heads == want else f"FAIL comments: {heads}")
body = issue["body"]
ok = body.startswith("<!-- bdd:sprint 3 cart+checkout -->") and "<!-- bdd:manifest -->" in body
print("ok   the body keeps its marker and ends with the manifest" if ok else f"FAIL body: {body!r}")
ops = [json.loads(l)["op"] for l in open(os.path.join(w, "publish.log"))]
writes = sorted({json.loads(l)["op"] for l in open(os.path.join(w, "publish.log")) if json.loads(l)["write"]})
ok = writes == ["workitem.comment.upsert", "workitem.edit-body"] and ops.count("workitem.comment.upsert") == 5
print("ok   the log holds every call: 5 comment upserts and one body edit" if ok else f"FAIL log writes: {writes} {ops}")
PY

# The same calls on the same world give the same world and the same log, byte for byte.
seed "$FAKE_ROOT/twin"
publish "$FAKE_ROOT/twin" 7 || true
if cmp -s "$W/state.json" "$FAKE_ROOT/twin/state.json" && cmp -s "$W/publish.log" "$FAKE_ROOT/twin/publish.log"; then
  pass "deterministic: a second world holds the same state and log"
else
  fail "the twin world differs from the first"
fi
for n in 8 9; do
  if publish "$W" "$n"; then pass "publish() files ticket #$n"; else fail "publish #$n: $(cat "$W/publish$n.err")"; fi
done

# A checkout whose origin names the repository: claim resolves it through the fake's `resolve`.
C="$W/checkout"
mkdir -p "$C/docs/requirements"
git -C "$C" init -q
git -C "$C" -c user.email=f@f -c user.name=f -c core.hooksPath=/dev/null commit -q --allow-empty -m base
git -C "$C" remote add origin https://github.com/acme/shop.git
printf 'feature: home\n' > "$C/docs/requirements/home.yaml"
snapshot() {  # every file under the folder with its sha256, sorted
  (cd "$1" && find . -type f -print0 | sort -z | xargs -0 shasum -a 256)
}

# 2. Taking the order on #7 (the run is on item issue-7). The ticket as published in 1 (a delta,
#    no order, no published requirements) is refused, writing nothing; the ticket as a requirements
#    workflow publishes it (whole files and docs/order.yaml) is taken: files into the checkout.
snapshot "$C" > "$W/checkout-before7.sums"
if FAKE_FORGE_LOG="$W/claim7old.log" "$H" -C "$C" -e WORKFLOW_ID=run-claim-7 -e ARTIFACTS_DIR="$W/art7old" \
  -i kind=coding .shared/scripts/sprint-claim.ts > "$W/claim7old.out" 2> "$W/claim7old.err"; then
  fail "a ticket with no published order was taken"
else
  snapshot "$C" > "$W/checkout-after7.sums"
  grep -q "carries no published order yet" "$W/claim7old.err" && cmp -s "$W/checkout-before7.sums" "$W/checkout-after7.sums" \
    && pass "a ticket with no published order (a delta, no requirements stage) is refused, writing nothing" || fail "claim7old: $(cat "$W/claim7old.err")"
fi
python3 - "$W" "$(git -C "$C" rev-parse HEAD)" <<'PY'
import base64, hashlib, json, os, sys
w, head = sys.argv[1], sys.argv[2]
spec = json.load(open(os.path.join(w, "spec7.json")))
want = json.load(open(os.path.join(w, "expect7.json")))
sections = [s for s in spec["sections"] if s["kind"] != "delta"]
sections.append({"kind": "file", "path": "docs/requirements/home.yaml", "text": "feature: home\nscenarios:\n  - the cart badge\n"})
def data(s):
    return base64.b64decode(s["base64"]) if "base64" in s else s["text"].encode()
order = {"order": 1, "revision": 1, "sprint": 7, "product": 3, "kind": "coding", "features": ["cart", "checkout"], "base": head,
         "files": [{"path": s["path"], "sha256": hashlib.sha256(data(s)).hexdigest()} for s in sections],
         "done": "all", "review": [], "operator": []}
sections.append({"kind": "file", "path": "docs/order.yaml", "text": json.dumps(order)})
spec.update(sections=sections, options={"complete": True, "progress": ["requirements"]})
json.dump(spec, open(os.path.join(w, "spec7.json"), "w"))
want["docs/requirements/home.yaml"] = sections[-2]["text"]
json.dump(want, open(os.path.join(w, "expect7.json"), "w"))
PY
publish "$W" 7 || fail "publish the order of #7: $(cat "$W/publish7.err")"
if FAKE_FORGE_LOG="$W/claim7.log" "$H" -C "$C" -e WORKFLOW_ID=run-claim-7 -e ARTIFACTS_DIR="$W/art7" \
  -i kind=coding .shared/scripts/sprint-claim.ts > "$W/claim7.out" 2> "$W/claim7.err"; then
  pass "sprint-claim.ts takes the order of sprint #7"
else
  fail "claim #7: $(cat "$W/claim7.err")"
fi
judge "$W" <<'PY'
import base64, json, os, sys
w = sys.argv[1]
c, art = os.path.join(w, "checkout"), os.path.join(w, "art7")
want = json.load(open(os.path.join(w, "expect7.json")))
try:
    out = json.loads(open(os.path.join(w, "claim7.out")).read())
except ValueError:
    out = None
ok = out is not None and out["number"] == 7 and out["product"] == 3 and out["features"] == ["cart", "checkout"] \
    and out["feature_list"] == "cart,checkout" and out["order"] == "docs/order.yaml" and out["revision"] == 1 \
    and out["unseal"] == [] and out["mutate"] == "Sprint #7" and out["url"] == "https://github.com/acme/shop/issues/7"
print("ok   taking the order emits the sprint, its product and features, the order and the mutation heading" if ok else f"FAIL emitted: {out}")
def same(path, data):
    try:
        return open(path, "rb").read() == data
    except OSError:
        return False
for p in ("docs/requirements/cart.yaml", "tests/e2e/big.txt", "docs/requirements/home.yaml"):
    print(f"ok   {p} written as published" if same(os.path.join(c, p), want[p].encode()) else f"FAIL {p}")
binary = base64.b64decode(want["assets/logo.bin:b64"])
print("ok   a file64 section is written as its bytes" if same(os.path.join(c, "assets/logo.bin"), binary) else "FAIL assets/logo.bin")
ok = os.path.isfile(os.path.join(c, "docs/order.yaml")) and not os.path.exists(os.path.join(art, "delta"))
print("ok   the order is written into the checkout; nothing goes to artifacts" if ok else "FAIL order/artifacts")
st = json.load(open(os.path.join(w, "state.json")))
repo = st["repos"][0]
issue = next(i for i in repo["issues"] if i["number"] == 7)
ok = "bdd-sprint-active" in issue["labels"] and "bdd-sprint-blocked" not in issue["labels"] and "bdd-sprint" in issue["labels"]
print("ok   the sprint is labelled active, no longer blocked" if ok else f"FAIL labels: {issue['labels']}")
names = {l["name"] for l in repo["labels"]}
need = {"bdd-requirements", "bdd-product", "bdd-ready-for-split", "bdd-in-delivery", "bdd-sprint", "bdd-sprint-active", "bdd-sprint-blocked", "bdd-foundation"}
print("ok   the repository has every bdd label" if need <= names else f"FAIL repo labels: {sorted(names)}")
log = [json.loads(l) for l in open(os.path.join(w, "claim7.log"))]
calls = [(e["command"], e.get("op")) for e in log]
ok = ("workflow runs", None) in calls and ("forge", "resolve") in calls
print("ok   claim read its item and resolved the checkout's remote through the fake" if ok else f"FAIL calls: {calls}")
writes = [(e["op"], e["request"].get("name")) for e in log if e["write"]]
ok = ("workitem.label.add", "bdd-sprint-active") in writes and ("workitem.label.remove", "bdd-sprint-blocked") in writes \
    and {op for op, _ in writes} <= {"repo.label.ensure", "workitem.label.add", "workitem.label.remove"}
print("ok   claim's only forge writes are labels" if ok else f"FAIL writes: {writes}")
PY

# 3. A ticket naming .GIT/config (beside a good path), and one naming ../x: nothing written.
for n in 8 9; do
  labels_before="$(python3 -c 'import json,sys; s=json.load(open(sys.argv[1])); print(json.dumps(next(i for i in s["repos"][0]["issues"] if i["number"]==int(sys.argv[2]))["labels"]))' "$FAKE_FORGE_STATE" "$n")"
  snapshot "$C" > "$W/checkout-before$n.sums"
  if FAKE_FORGE_LOG="$W/claim$n.log" "$H" -C "$C" -i number="$n" -i repo_host=github.com -i repo_path=acme/shop \
    -e WORKFLOW_ID="run-claim-$n" -e ARTIFACTS_DIR="$W/art$n" -i kind=coding .shared/scripts/sprint-claim.ts > "$W/claim$n.out" 2> "$W/claim$n.err"; then
    fail "claim #$n succeeded on a ticket with an unsafe path"
  else
    pass "claim #$n refuses: $(head -c 160 "$W/claim$n.err")"
  fi
  judge "$W" "$n" "$labels_before" <<'PY'
import json, os, sys
w, n, before = sys.argv[1], int(sys.argv[2]), json.loads(sys.argv[3])
c = os.path.join(w, "checkout")
err = open(os.path.join(w, f"claim{n}.err")).read()
bad = ".GIT/config" if n == 8 else "../x"
print(f"ok   the refusal names {bad}" if err.startswith("take the order:") and bad in err else f"FAIL stderr: {err!r}")
print("ok   nothing was emitted" if open(os.path.join(w, f"claim{n}.out")).read() == "" else "FAIL claim emitted a result")
art = os.path.join(w, f"art{n}")
left = [os.path.join(b, f) for b, _, fs in os.walk(art) for f in fs]
print("ok   nothing under artifacts" if not left else f"FAIL artifacts: {left}")
gone = [p for p in (os.path.join(w, "x"), os.path.join(c, "docs/ok.yaml")) if os.path.lexists(p)]
print("ok   no file appeared (../x, docs/ok.yaml)" if not gone else f"FAIL appeared: {gone}")
cfg = open(os.path.join(c, ".git/config")).read()
print("ok   .git/config is untouched" if "evil" not in cfg else "FAIL .git/config was written")
log = [json.loads(l) for l in open(os.path.join(w, f"claim{n}.log"))]
writes = [(e["op"], e.get("request", {}).get("name")) for e in log if e["write"]]
reads = sorted({e.get("op") or e["command"] for e in log})
print(f"ok   no forge write at all, only reads ({', '.join(reads)})" if not writes else f"FAIL writes: {writes}")
st = json.load(open(os.path.join(w, "state.json")))
labels = next(i for i in st["repos"][0]["issues"] if i["number"] == n)["labels"]
print("ok   the issue's labels are as they were" if labels == before else f"FAIL labels {before} -> {labels}")
PY
  snapshot "$C" > "$W/checkout-after$n.sums"
  if cmp -s "$W/checkout-before$n.sums" "$W/checkout-after$n.sums"; then pass "the checkout is byte for byte as before"; else
    fail "the checkout changed: $(diff "$W/checkout-before$n.sums" "$W/checkout-after$n.sums" | head -5)"; fi
done

# 4. The fake itself: what a forge without an operation answers, injected failures, its walls.
judge "$W" "$FH" <<'PY'
import json, os, subprocess, sys
w, fh = sys.argv[1], sys.argv[2]
env = dict(os.environ, FAKE_FORGE_STATE=os.path.join(w, "state.json"), FAKE_FORGE_LOG=os.path.join(w, "ask.log"))
def call(*args, data=None, **extra):
    if data is not None:
        os.makedirs(os.path.join(w, "tmp"), exist_ok=True)
        with open(os.path.join(w, "tmp", "ask.json"), "w") as f:
            json.dump(data, f)
        args = args + ("--json", "--data-file", os.path.join(w, "tmp", "ask.json"))
    p = subprocess.run(["python3", fh, *args], env=dict(env, **extra), capture_output=True, text=True)
    try:
        return p.returncode, json.loads(p.stdout)
    except ValueError:
        return p.returncode, None
ref = {"repo": {"host": "github.com", "path": "acme/shop"}, "number": 7}
code, r = call("forge", "workitem.assignee.add", data={"ref": ref, "login": "a"})
ok = code == 1 and r["ok"] is False and r["error"]["kind"] == "unsupported_op" and r["mutation"]["outcome"] == "refused"
print("ok   an op the fake lacks: unsupported_op, refused, exit 1" if ok else f"FAIL unsupported op: {code} {r}")
code, r = call("state", "get", "x")
ok = code == 1 and r["error"]["kind"] == "unsupported_op"
print("ok   a host command the fake lacks: unsupported_op, exit 1" if ok else f"FAIL unsupported command: {code} {r}")
code, r = call("forge", "workitem.view", data={"ref": dict(ref, number=99)})
print("ok   a missing issue is not_found" if code == 1 and r["error"]["kind"] == "not_found" else f"FAIL not_found: {r}")
st = json.load(open(env["FAKE_FORGE_STATE"]))
st["failures"] = [{"op": "workitem.label.add", "kind": "timeout", "outcome": "outcome_unknown", "apply": True}]
json.dump(st, open(env["FAKE_FORGE_STATE"], "w"))
subject = {"kind": "issue", "ref": dict(ref, number=9)}
code, r = call("forge", "workitem.label.add", data={"subject": subject, "name": "bdd-foundation"})
code2, v = call("forge", "workitem.view", data={"ref": dict(ref, number=9)})
ok = code == 1 and r["mutation"]["outcome"] == "outcome_unknown" and "bdd-foundation" in v["result"]["value"]["labels"]
print("ok   an injected failure after the write: outcome_unknown, and the label landed" if ok else f"FAIL injected: {r} {v}")
code, r = call("forge", "workitem.view", data={"ref": ref}, FAKE_FORGE_LOG=os.path.join(os.path.dirname(w), "outside.log"))
ok = code == 3 and not os.path.exists(os.path.join(os.path.dirname(w), "outside.log"))
print("ok   a log outside the state's folder is refused, and not written" if ok else f"FAIL outside log: {code}")
asked = [json.loads(l) for l in open(env["FAKE_FORGE_LOG"])]
print("ok   every call is logged" if len(asked) == 5 else f"FAIL ask.log holds {len(asked)} calls")
PY

echo "== $fails failed"
exit $((fails ? 1 : 0))
