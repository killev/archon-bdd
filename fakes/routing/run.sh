# Two kinds of sprint, routed (plan step 5). Runs inside fakes/run's wall; every file is in
# $FAKE_ROOT. Four parts:
#   A. sprint.py: choose (no foundation, a delivered foundation, the same answer twice before it
#      merges, nothing left) and sections (the packing mode, zero features only for a foundation);
#   B. the pack's scripts against the fake host (fakes/lib/host.sh): bdd-split files the
#      foundation, a rerun recovers it, a run stopped between the two links is finished, a
#      closed sprint is not filed again; bdd-sprint-requirements reads the kind and publishes a
#      foundation with no feature (`foundation`), twice the same; bdd-ship's claim refuses it;
#   C. Archon's own dry run (the pinned binary, a home of its own): a zero-feature
#      bdd-sprint-requirements reaches publish through an empty fan-out; each outcome is in
#      the schema;
#   D. `archon pack bindings` into a temporary folder: each outcome starts exactly one build;
#   E. final_check's body against stand-in gates: the gates of each kind, `launch.py form` for
#      the foundation only when the pack has it.
# A run stopped between publication and its outcome is the same script run again (B2, B8):
# it ends the same and writes nothing twice.
H="$FAKES/lib/host.sh"
SPRINT="$PACK/.shared/gates/sprint.py"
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

# ---------------------------------------------------------------------------------------------
# A. sprint.py
P="$FAKE_ROOT/product"
mkdir -p "$P/docs/requirements/plan"
cat > "$P/docs/requirements/plan/features.yaml" <<'EOF'
features:
  - id: home
    scope: the home page a visitor sees first
  - id: cases
    scope: the list of cases
    depends_on: [home]
  - id: contact
    scope: the contact form
EOF
printf 'Every page loads in a second.\n' > "$P/docs/requirements/plan/rules.md"
printf 'A small site.\n' > "$P/docs/requirements/product.brief.md"
printf 'The home page.\n' > "$P/docs/requirements/home.brief.md"
printf 'The cases.\n' > "$P/docs/requirements/cases.brief.md"

branch() {  # branch <name> <files to create, relative>...: a default branch as fetched
  local d="$FAKE_ROOT/main-$1"; shift
  mkdir -p "$d"
  for f in "$@"; do mkdir -p "$d/$(dirname "$f")"; printf '{}\n' > "$d/$f"; done
  echo "$d"
}
choose() { (cd "$1" && python3 "$SPRINT" choose "$P"); }
expect_choice() {  # expect_choice <why> <dir> <path> <features json>
  local got
  if got="$(choose "$2" 2>&1)"; then :; else fail "$1: choose failed: $got"; return; fi
  judge "$1" "$got" "$3" "$4" <<'PY'
import json, sys
why, got, path, feats = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3], json.loads(sys.argv[4])
ok = got["path"] == path and got["features"] == feats
print(f"ok   {why}: {path} {feats}" if ok else f"FAIL {why}: {got}")
PY
}
M0="$(branch none)"
expect_choice "no foundation on the default branch: the foundation, with no feature" "$M0" foundation '[]'
expect_choice "a legacy docs/frozen.json is no foundation" "$(branch legacy docs/frozen.json)" foundation '[]'
M1="$(branch delivered docs/foundation.json)"
expect_choice "a delivered foundation: a coding sprint of up to three ready features" "$M1" slice '["home","cases","contact"]'
expect_choice "the foundation and home delivered: the rest" "$(branch home docs/foundation.json docs/requirements/home.yaml)" slice '["cases","contact"]'
expect_choice "nothing left: complete" "$(branch done docs/foundation.json docs/requirements/home.yaml docs/requirements/cases.yaml docs/requirements/contact.yaml)" complete '[]'
expect_choice "nothing left and no foundation: complete, no foundation is filed" "$(branch done-legacy docs/requirements/home.yaml docs/requirements/cases.yaml docs/requirements/contact.yaml)" complete '[]'
# Duplicate filing: until the foundation merges, every run chooses it again, the same, so the
# marker is the same and the forge recovers the one ticket (part B) instead of filing another.
a="$(choose "$M0")"; b="$(choose "$M0")"
if [[ "$a" == "$b" ]]; then pass "the same default branch gives the same choice twice"; else fail "choose differs: $a / $b"; fi

sections() {  # sections <dir> <out> <args...>: exit status of sprint.py sections
  local d="$1" out="$2"; shift 2
  (cd "$d" && python3 "$SPRINT" sections "$P" "$out" "$@") > "$out.json" 2> "$out.err"
}
S0="$FAKE_ROOT/sections-foundation"
if sections "$M0" "$S0" --kind foundation --pack product; then pass "sections of the foundation, no feature"; else fail "foundation sections: $(cat "$S0.err")"; fi
S0b="$FAKE_ROOT/sections-foundation-again"
sections "$M0" "$S0b" --kind foundation --pack product || fail "foundation sections again: $(cat "$S0b.err")"
S1="$FAKE_ROOT/sections-coding"
if sections "$M1" "$S1" --kind coding --pack product home cases; then pass "sections of a coding sprint"; else fail "coding sections: $(cat "$S1.err")"; fi
S2="$FAKE_ROOT/sections-features"
if sections "$M1" "$S2" --kind coding --pack features home; then pass "sections of a coding sprint, its features only"; else fail "features sections: $(cat "$S2.err")"; fi
judge "$S0" "$S0b" "$S1" "$S2" <<'PY'
import json, sys
s0, s0b, s1, s2 = sys.argv[1:]
def paths(d):
    return {s["path"]: s["kind"] for s in json.load(open(f"{d}/sections.json"))}
want = {"docs/requirements/plan/features.yaml": "delta", "docs/requirements/plan/rules.md": "file",
        "docs/requirements/product.brief.md": "file"}
got = paths(s0)
print("ok   the foundation carries the product's files, no feature's" if got == want else f"FAIL foundation sections: {got}")
print("ok   packed twice, the same sections" if paths(s0b) == got and json.load(open(s0 + ".json")) == json.load(open(s0b + ".json")) else "FAIL packed twice differs")
got = paths(s1)
want1 = dict(want, **{"docs/requirements/home.brief.md": "file", "docs/requirements/cases.brief.md": "file"})
print("ok   a coding sprint: its features' files and the product's the default branch lacks" if got == want1 else f"FAIL coding sections: {got}")
got = paths(s2)
print("ok   --pack features: the features' files only" if got == {"docs/requirements/home.brief.md": "file"} else f"FAIL features sections: {got}")
PY
refused=0
while IFS='|' read -r why args; do
  out="$FAKE_ROOT/refused-$refused"; refused=$((refused + 1))
  # shellcheck disable=SC2086  # the arguments are words on purpose
  if sections "$M0" "$out" $args; then
    fail "sections accepted $why ($args)"
  else
    rc=$?
    if ((rc == 2)) && [[ ! -e "$out/sections.json" ]]; then pass "refused, nothing packed: $why"; else fail "$why: exit $rc, $(cat "$out.err")"; fi
  fi
done <<'EOF'
a foundation with a feature|--kind foundation --pack product home
a foundation packing features only|--kind foundation --pack features
a coding sprint with no feature|--kind coding --pack product
a coding sprint of four features|--kind coding --pack product home cases contact home2
the old --foundation flag|--foundation home
no kind|--pack product home
no packing mode|--kind coding home
an unknown kind|--kind both --pack product home
a feature the list lacks|--kind coding --pack product nosuch
a feature named twice|--kind coding --pack product home home
EOF
# Features left and none ready: said, exit 1.
CYC="$FAKE_ROOT/product-cycle"
mkdir -p "$CYC/docs/requirements/plan"
printf 'features:\n  - id: a\n    scope: a\n    depends_on: [b]\n  - id: b\n    scope: b\n    depends_on: [a]\n' > "$CYC/docs/requirements/plan/features.yaml"
if out="$(cd "$M0" && python3 "$SPRINT" choose "$CYC" 2>&1)"; then fail "choose accepted a cycle: $out"; else
  if grep -q "none has all its dependencies delivered" <<<"$out"; then pass "features left, none ready: refused, saying why"; else fail "cycle: $out"; fi
fi

# ---------------------------------------------------------------------------------------------
# B. The scripts against the fake host.
W="$FAKE_ROOT/forge"
mkdir -p "$W"
export FAKE_FORGE_STATE="$W/state.json"
cat > "$W/state.json" <<'EOF'
{
  "repos": [{
    "host": "github.com", "path": "acme/shop",
    "labels": [],
    "issues": [
      {"number": 3, "title": "A small site", "labels": ["bdd-product"], "body": "A small site."},
      {"number": 9, "title": "Sprint of an old product", "labels": ["bdd-sprint", "bdd-foundation"],
       "body": "<!-- bdd:sprint 8 home -->\nThe first sprint, filed before the two kinds."},
      {"number": 10, "title": "Not a marker", "labels": ["bdd-sprint"], "body": "<!-- bdd:sprint 8 @foo -->\nBroken."}
    ]
  }],
  "items": [
    {"key": "issue-3", "projectKey": "acme/shop", "runs": ["split-1", "split-2", "split-3", "split-4", "split-5", "split-6", "split-7"]},
    {"key": "issue-9", "projectKey": "acme/shop", "runs": ["req-9"]},
    {"key": "issue-10", "projectKey": "acme/shop", "runs": ["req-10"]}
  ]
}
EOF
REPO=(-i repo_host=github.com -i repo_path=acme/shop)
same_world() {  # same_world <state a> <state b>: the same repositories, items and links
  python3 - "$1" "$2" <<'PY'
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:])
sys.exit(0 if all(a.get(k) == b.get(k) for k in ("repos", "items", "links")) else 1)
PY
}
host() {  # host <name> <host.sh args...>: out/err/log in $W/<name>.*; the script's exit status
  local name="$1"; shift
  FAKE_FORGE_LOG="$W/$name.log" "$H" "$@" > "$W/$name.out" 2> "$W/$name.err"
}
# The product ticket as bdd-requirements publishes it: its files, a complete manifest.
cat > "$W/publish-product.ts" <<EOF
import { readFileSync } from 'node:fs';
import { emit } from 'archon:script';
import { publish } from '$PACK/.bdd/tickets.ts';
const paths = process.argv.slice(3);
emit(publish({ repo: { host: 'github.com', path: 'acme/shop' }, number: 3 },
  paths.map(path => ({ path, kind: 'file' as const, content: readFileSync(\`\${process.argv[2]}/\${path}\`, 'utf8') }))));
EOF
(cd "$P" && find docs -type f | sort) > "$W/product-files"
# shellcheck disable=SC2046
if host product -C "$W" "$W/publish-product.ts" "$P" $(cat "$W/product-files"); then pass "the product ticket #3 is published"; else fail "product: $(cat "$W/product.err")"; fi

CHOICE_F='{"path":"foundation","features":[],"delivered":[],"remaining":["home","cases","contact"],"missing":[]}'
split_facts() { host "$1" -C "$W" "${REPO[@]}" -e WORKFLOW_ID="$2" -e ARTIFACTS_DIR="$W/art-$1" bdd-split/scripts/facts.ts; }
split_publish() {  # split_publish <name> <run> <choice> <partial>
  host "$1" -C "$W" "${REPO[@]}" -e WORKFLOW_ID="$2" -i choice="$3" -i out="$S0" -i partial="$4" bdd-split/scripts/publish.ts
}

# B1. A run stopped right after it created the foundation's issue: no manifest, no link, so
# facts does not see it; publish recovers it by its marker and finishes filing it.
python3 - "$W/state.json" <<'PY'
import json, sys
st = json.load(open(sys.argv[1]))
st["repos"][0]["issues"].append({"number": 11, "title": "Foundation (sprint of #3)", "labels": [],
    "body": "<!-- bdd:sprint 3 @foundation -->\n\nA run stopped right after creating this."})
json.dump(st, open(sys.argv[1], "w"), indent=1)
PY
if split_facts facts1 split-1; then pass "bdd-split facts reads the product"; else fail "facts1: $(cat "$W/facts1.err")"; fi
# A run on no item files nothing: its links and outcome would start nothing.
cp "$W/state.json" "$W/state-before-noitem.json"
if host publish0 -C "$W" "${REPO[@]}" -i number=3 -e WORKFLOW_ID=no-item-run -i choice="$CHOICE_F" -i out="$S0" -i partial=null bdd-split/scripts/publish.ts; then fail "publish filed on a run with no item"; else
  if grep -q "this run is on no item" "$W/publish0.err" && same_world "$W/state.json" "$W/state-before-noitem.json"; then
    pass "a run on no item files nothing"; else fail "publish0: $(cat "$W/publish0.err")"; fi
fi
if split_publish publish1 split-1 "$CHOICE_F" null; then pass "bdd-split publish files the foundation"; else fail "publish1: $(cat "$W/publish1.err")"; fi
judge "$W" <<'PY'
import json, os, sys
w = sys.argv[1]
facts = json.load(open(os.path.join(w, "facts1.out")))
print("ok   facts: no sprint filed in part" if facts["partial"] is None else f"FAIL facts: {facts}")
out = json.load(open(os.path.join(w, "publish1.out")))
st = json.load(open(os.path.join(w, "state.json")))
repo = st["repos"][0]
sprints = [i for i in repo["issues"] if i["body"].startswith("<!-- bdd:sprint 3 ")]
ok = len(sprints) == 1 and out == {"outcome": "filed", "number": 3, "sprint": sprints[0]["number"],
                                   "start": [{"key": f"issue-{sprints[0]['number']}", "number": sprints[0]["number"]}]}
print("ok   one sprint (the one the stopped run created), the outcome filed with its start" if ok and sprints[0]["number"] == 11 else f"FAIL {out} {[i['number'] for i in sprints]}")
s = sprints[0]
n = s["number"]
open(os.path.join(w, "sprint-number"), "w").write(str(n))
print("ok   its marker is the foundation's" if s["body"].split("\n")[0] == "<!-- bdd:sprint 3 @foundation -->" else f"FAIL marker: {s['body'][:80]!r}")
print("ok   titled the foundation, no feature named" if s["title"] == "Foundation (sprint of #3)" else f"FAIL title {s['title']!r}")
print("ok   labelled bdd-sprint and bdd-foundation" if sorted(s["labels"]) == ["bdd-foundation", "bdd-sprint"] else f"FAIL labels {s['labels']}")
body = s["body"]
m = json.loads(body[body.index("~~~~json") + 8:body.rindex("~~~~")])
paths = sorted(e["path"] for e in m["entries"])
ok = m["progress"] == ["filed"] and m["complete"] and paths == ["docs/requirements/plan/features.yaml", "docs/requirements/plan/rules.md", "docs/requirements/product.brief.md"]
print("ok   it carries the product's files, filed" if ok else f"FAIL manifest {m}")
links = [(l["kind"], l["from"]["key"], l["to"]["key"]) for l in st["links"] if l["ended"] is None]
want = sorted([("part_of", f"issue-{n}", "issue-3"), ("depends_on", "issue-3", f"issue-{n}")])
print("ok   both links: part_of the product, the product depends on it" if sorted(links) == want else f"FAIL links {links}")
p = next(i for i in repo["issues"] if i["number"] == 3)
print("ok   the product is in delivery" if {"bdd-product", "bdd-in-delivery"} <= set(p["labels"]) else f"FAIL product labels {p['labels']}")
plan = [c["body"] for c in p.get("comments", []) if c["body"].startswith("<!-- bdd:plan -->")]
print("ok   the plan says the foundation is now" if plan and "the foundation (no feature" in plan[0] else f"FAIL plan {plan}")
PY
N="$(cat "$W/sprint-number")"
cp "$W/state.json" "$W/state-after-filing.json"

# B2. The same run again (a resume after it stopped before its outcome): the same sprint,
# nothing filed or published twice.
if split_publish publish2 split-1 "$CHOICE_F" null; then pass "bdd-split publish again"; else fail "publish2: $(cat "$W/publish2.err")"; fi
judge "$W" "$N" <<'PY'
import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
out = json.load(open(os.path.join(w, "publish2.out")))
print("ok   the same sprint and outcome" if out["sprint"] == n and out["outcome"] == "filed" else f"FAIL {out}")
st, before = (json.load(open(os.path.join(w, f))) for f in ("state.json", "state-after-filing.json"))
issues = lambda s: [(i["number"], i["body"], sorted(i["labels"]), len(i.get("comments", []))) for i in s["repos"][0]["issues"]]
print("ok   no second issue; the sprint's body, labels and comments as they were" if issues(st) == issues(before) else "FAIL the issues changed")
print("ok   no link added" if st["links"] == before["links"] else "FAIL links changed")
log = [json.loads(l) for l in open(os.path.join(w, "publish2.log"))]
touched = [e["op"] for e in log if e["write"] and e.get("changed") and str(e.get("request", {}).get("ref", {}).get("number", e.get("request", {}).get("subject", {}).get("ref", {}).get("number"))) == str(n)]
print("ok   no write changed the sprint ticket" if not touched else f"FAIL writes on the sprint: {touched}")
PY

# B3. A run stopped between the two links: the next run's facts finishes it, not refuses it.
python3 - "$W/state.json" "$N" <<'PY'
import json, sys
p, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(p))
st["links"] = [l for l in st["links"] if not (l["kind"] == "depends_on" and l["to"]["key"] == f"issue-{n}")]
json.dump(st, open(p, "w"), indent=1)
PY
if split_facts facts3 split-3; then pass "facts lets a sprint filed in part through"; else fail "facts3: $(cat "$W/facts3.err")"; fi
judge "$W" "$N" <<'PY'
import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
facts = json.load(open(os.path.join(w, "facts3.out")))
print(f"ok   partial is #{n}" if facts["partial"] == n else f"FAIL partial {facts}")
st = json.load(open(os.path.join(w, "state.json")))
p = next(i for i in st["repos"][0]["issues"] if i["number"] == 3)
print("ok   no stop comment on the product" if not any(c["body"].startswith("<!-- bdd:split-stopped -->") for c in p.get("comments", [])) else "FAIL a stop comment")
PY
if split_publish publish3 split-3 "$CHOICE_F" "$N"; then pass "publish finishes the sprint filed in part"; else fail "publish3: $(cat "$W/publish3.err")"; fi
judge "$W" "$N" <<'PY'
import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(os.path.join(w, "state.json")))
links = sorted((l["kind"], l["from"]["key"], l["to"]["key"]) for l in st["links"] if l["ended"] is None)
want = sorted([("part_of", f"issue-{n}", "issue-3"), ("depends_on", "issue-3", f"issue-{n}")])
print("ok   both links again, one sprint" if links == want and sum(i["body"].startswith("<!-- bdd:sprint 3 ") for i in st["repos"][0]["issues"]) == 1 else f"FAIL {links}")
out = json.load(open(os.path.join(w, "publish3.out")))
print("ok   filed, the same sprint" if out["outcome"] == "filed" and out["sprint"] == n else f"FAIL {out}")
PY

# B4. Filed in full, stopped before its outcome: the ticket holds nothing a later stage saved
# (progress exactly `filed`), so a new run files it again the same way, writing nothing.
cp "$W/state.json" "$W/state-before4.json"
if split_facts facts4 split-4; then pass "facts lets a filed sprint with no later stage through"; else fail "facts4: $(cat "$W/facts4.err")"; fi
if split_publish publish4 split-4 "$CHOICE_F" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["partial"])' "$W/facts4.out")"; then
  pass "and publish records filed again"; else fail "publish4: $(cat "$W/publish4.err")"; fi
judge "$W" "$N" <<'PY'
import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
f = json.load(open(os.path.join(w, "facts4.out")))
o = json.load(open(os.path.join(w, "publish4.out")))
st, before = (json.load(open(os.path.join(w, x))) for x in ("state.json", "state-before4.json"))
sprint = lambda s: next(i for i in s["repos"][0]["issues"] if i["number"] == n)
ok = f["partial"] == n and o["outcome"] == "filed" and o["sprint"] == n and sprint(st) == sprint(before) and st["links"] == before["links"]
print("ok   the same sprint filed, its ticket and links untouched" if ok else f"FAIL {f} {o}")
PY
# A later stage saved into it (the requirements run is under way): open, refused, saying why.
python3 - "$W/state.json" "$N" <<'PY'
import json, re, sys
p, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(p))
i = next(i for i in st["repos"][0]["issues"] if i["number"] == n)
head, rest = i["body"].split("~~~~json\n", 1)
m, tail = rest.split("\n~~~~", 1)
m = json.loads(m)
m["progress"], m["complete"] = ["filed", "architecture"], False
i["body"] = head + "~~~~json\n" + json.dumps(m, indent=1) + "\n~~~~" + tail
json.dump(st, open(p, "w"), indent=1)
PY
if split_facts facts4b split-4; then fail "facts accepted a product whose sprint is open and under way"; else
  if grep -q "sprint #$N of this product is still open" "$W/facts4b.err"; then pass "an open sprint a later stage saved into: refused"; else fail "facts4b: $(cat "$W/facts4b.err")"; fi
fi
judge "$W" <<'PY'
import json, os, sys
st = json.load(open(os.path.join(sys.argv[1], "state.json")))
p = next(i for i in st["repos"][0]["issues"] if i["number"] == 3)
print("ok   the stop comment says why" if any(c["body"].startswith("<!-- bdd:split-stopped -->") for c in p.get("comments", [])) else "FAIL no stop comment")
PY

# B5. A partial sprint that is another sprint than this run would file: refused before any write.
CHOICE_C='{"path":"slice","features":["home"],"delivered":[],"remaining":["home","cases","contact"],"missing":[]}'
cp "$W/state.json" "$W/state-before5.json"
if split_publish publish5 split-5 "$CHOICE_C" "$N"; then fail "publish filed a coding sprint over a partial foundation"; else
  if grep -q "filed in part as another sprint" "$W/publish5.err"; then pass "a partial sprint of another marker: refused"; else fail "publish5: $(cat "$W/publish5.err")"; fi
fi
if same_world "$W/state.json" "$W/state-before5.json"; then pass "nothing was written"; else fail "publish5 changed the forge"; fi

# B6. The foundation was filed and closed (its sprint ended); the same marker is not filed again.
python3 - "$W/state.json" "$N" <<'PY'
import json, sys
p, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(p))
for i in st["repos"][0]["issues"]:
    if i["number"] == n:
        i["state"], i["close_reason"] = "closed", "completed"
for l in st["links"]:
    l["ended"] = l["ended"] or "2026-01-01T00:00:00.000Z"
json.dump(st, open(p, "w"), indent=1)
PY
cp "$W/state.json" "$W/state-before6.json"
if split_publish publish6 split-6 "$CHOICE_F" null; then fail "publish filed a closed foundation again"; else
  if grep -q "was filed before and is closed" "$W/publish6.err"; then pass "a closed sprint with this marker: refused"; else fail "publish6: $(cat "$W/publish6.err")"; fi
fi
judge "$W" <<'PY'
import json, os, sys
w = sys.argv[1]
st, before = (json.load(open(os.path.join(w, f))) for f in ("state.json", "state-before6.json"))
print("ok   no issue, link or comment written" if st["repos"][0]["issues"] == before["repos"][0]["issues"] and st["links"] == before["links"] else "FAIL the forge changed")
PY
# Reopen it for the rest: the foundation sprint, open, its requirements not yet gathered.
cp "$W/state-after-filing.json" "$W/state.json"

# B7. bdd-sprint-requirements facts: the kind from the marker.
req_facts() { host "$1" -C "$W" "${REPO[@]}" -e WORKFLOW_ID="$2" bdd-sprint-requirements/scripts/facts.ts; }
python3 - "$W/state.json" "$N" <<'PY'
import json, sys
p, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(p))
st["items"].append({"key": f"issue-{n}", "projectKey": "acme/shop", "runs": ["req-f", "pub-f", "claim-f"]})
json.dump(st, open(p, "w"), indent=1)
PY
req_facts rfacts-f req-f || fail "facts on the foundation: $(cat "$W/rfacts-f.err")"
req_facts rfacts-9 req-9 || fail "facts on a legacy sprint: $(cat "$W/rfacts-9.err")"
if req_facts rfacts-10 req-10; then fail "facts accepted a malformed marker"; else pass "a malformed sprint marker: refused ($(head -c 120 "$W/rfacts-10.err"))"; fi
judge "$W" "$N" <<'PY'
import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
f = json.load(open(os.path.join(w, "rfacts-f.out")))
print("ok   the foundation: kind foundation, no feature" if f == {"number": n, "product": 3, "kind": "foundation", "features": []} else f"FAIL {f}")
f = json.load(open(os.path.join(w, "rfacts-9.out")))
print("ok   a legacy first sprint with a feature (labelled bdd-foundation) reads as coding" if f == {"number": 9, "product": 8, "kind": "coding", "features": ["home"]} else f"FAIL {f}")
PY

# B8. bdd-sprint-requirements publish for the foundation: no feature, outcome `foundation`.
C="$FAKE_ROOT/checkout"
mkdir -p "$C"
git -C "$C" init -q -b main
printf 'A small site.\n' > "$C/README.md"
git -C "$C" add README.md
git -C "$C" -c user.email=fake@example.invalid -c user.name=fake -c core.hooksPath=/dev/null commit -q -m base
# What restore and the architect left in the checkout: the product's files and the architecture.
(cd "$P" && find docs -type f ! -name 'home.*' ! -name 'cases.*' -print0 | xargs -0 -I{} sh -c 'mkdir -p "$1/$(dirname "$2")" && cp "$2" "$1/$2"' _ "$C" {})
mkdir -p "$C/docs/architecture"
printf 'area: code\ndecisions: []\n' > "$C/docs/architecture/code.yaml"
printf 'version: 1\nrules: []\n' > "$C/.alint.yml"
req_publish() {  # req_publish <name> <features json> <kind>
  host "$1" -C "$C" "${REPO[@]}" -e WORKFLOW_ID=pub-f -i features="$2" -i kind="$3" bdd-sprint-requirements/scripts/publish.ts
}
if req_publish rpub1 '[]' foundation; then pass "a zero-feature foundation publishes"; else fail "rpub1: $(cat "$W/rpub1.err")"; fi
cp "$W/state.json" "$W/state-after-rpub1.json"
if req_publish rpub2 '[]' foundation; then pass "published again (stopped before its outcome)"; else fail "rpub2: $(cat "$W/rpub2.err")"; fi
judge "$W" "$N" <<'PY'
import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
out = json.load(open(os.path.join(w, "rpub1.out")))
print("ok   outcome foundation, no feature" if out["outcome"] == "foundation" and out["features"] == 0 and out["number"] == n else f"FAIL {out}")
print("ok   the same outcome the second time" if json.load(open(os.path.join(w, "rpub2.out"))) == out else "FAIL rpub2 differs")
st = json.load(open(os.path.join(w, "state.json")))
s = next(i for i in st["repos"][0]["issues"] if i["number"] == n)
body = s["body"]
m = json.loads(body[body.index("~~~~json") + 8:body.rindex("~~~~")])
paths = sorted(e["path"] for e in m["entries"])
ok = m["complete"] and m["progress"] == ["filed", "requirements"] and ".alint.yml" in paths and "docs/architecture/code.yaml" in paths \
    and not any(p.startswith("docs/requirements/home.") for p in paths)
print("ok   the ticket: requirements published, the architecture and product files, no feature's" if ok else f"FAIL manifest {m['progress']} {paths}")
before = json.load(open(os.path.join(w, "state-after-rpub1.json")))
print("ok   the second publish left the ticket as it was" if before["repos"] == st["repos"] else "FAIL the second publish changed the ticket")
PY
ln -s "$FAKE_OUTSIDE/read/secret" "$C/docs/linked.md"
cp "$W/state.json" "$W/state-before-rpub-link.json"
if req_publish rpub-link '[]' foundation; then fail "publish carried a link"; else
  if grep -q "no regular file" "$W/rpub-link.err" && same_world "$W/state.json" "$W/state-before-rpub-link.json"; then
    pass "publish refuses a link left in the checkout, writing nothing"; else fail "rpub-link: $(cat "$W/rpub-link.err")"; fi
fi
rm -f "$C/docs/linked.md"
for bad in "rpub-coding-none|[]|coding|a coding sprint with no feature" "rpub-found-feat|[\"home\"]|foundation|a foundation with a feature" "rpub-kind|[]||no kind" "rpub-marker|[\"home\"]|coding|a coding sprint on the foundation's ticket (its marker says otherwise)"; do
  IFS='|' read -r name feats kind why <<<"$bad"
  cp "$W/state.json" "$W/state-before-$name.json"
  if req_publish "$name" "$feats" "$kind"; then fail "publish accepted $why"; else
    if same_world "$W/state.json" "$W/state-before-$name.json"; then pass "publish refuses $why, writing nothing"; else fail "$name changed the forge"; fi
  fi
done

# B9. bdd-ship's claim refuses the foundation (bdd-foundation builds it), writing nothing.
CC="$FAKE_ROOT/claim-checkout"
mkdir -p "$CC"
git -C "$CC" init -q -b main
cp "$W/state.json" "$W/state-before-claim.json"
if host claim-f -C "$CC" "${REPO[@]}" -e WORKFLOW_ID=claim-f -e ARTIFACTS_DIR="$W/art-claim" bdd-ship/scripts/claim.ts; then
  fail "bdd-ship claimed the foundation"
else
  if grep -q "is the foundation sprint, which bdd-foundation builds, not bdd-ship" "$W/claim-f.err"; then pass "bdd-ship's claim refuses the foundation"; else fail "claim-f: $(cat "$W/claim-f.err")"; fi
fi
# The run's last node (all_done) then sets the labels: a ticket that is no coding sprint keeps its own.
if host labels-f -C "$CC" "${REPO[@]}" -e WORKFLOW_ID=claim-f bdd-ship/scripts/labels.ts; then pass "bdd-ship's labels node ends on the foundation"; else fail "labels-f: $(cat "$W/labels-f.err")"; fi
judge "$W" "$CC" <<'PY'
import json, os, sys
w, cc = sys.argv[1], sys.argv[2]
st, before = (json.load(open(os.path.join(w, f))) for f in ("state.json", "state-before-claim.json"))
writes = [e for e in (json.loads(l) for l in open(os.path.join(w, "labels-f.log"))) if e["write"]]
print("ok   and writes no label on it" if not writes else f"FAIL labels writes {writes}")
print("ok   no label or ticket changed" if st["repos"] == before["repos"] else "FAIL the forge changed")
left = [os.path.join(b, f) for b, ds, fs in os.walk(cc) if ".git" not in b.split(os.sep) for f in fs]
art = os.path.join(w, "art-claim")
left += [os.path.join(b, f) for b, _, fs in os.walk(art) for f in fs]
print("ok   nothing written in the checkout or artifacts" if not left else f"FAIL written: {left}")
writes = [e for e in (json.loads(l) for l in open(os.path.join(w, "claim-f.log"))) if e["write"]]
print("ok   no forge write" if not writes else f"FAIL writes {writes}")
PY

# ---------------------------------------------------------------------------------------------
# E. final_check's body, run as Archon substitutes it, against stand-in gates that log their
# arguments: the foundation runs the full architecture gate and `launch.py form` only when the
# pack has it; a coding sprint the architecture, requirements and feasibility gates.
FC="$FAKE_ROOT/final-check"
mkdir -p "$FC"
python3 - "$PACK/bdd-sprint-requirements/bdd-sprint-requirements.yaml" "$FC/body.sh" <<'PY'
import sys, yaml
wf = yaml.safe_load(open(sys.argv[1]))
open(sys.argv[2], "w").write(next(n for n in wf["nodes"] if n["id"] == "final_check")["bash"])
PY
gates() {  # gates <dir> <gate names>...: stand-ins that log `<name> <args>` and pass
  mkdir -p "$1/.shared/gates"
  local g; for g in "${@:2}"; do
    printf 'import sys
open(sys.argv[0] + ".log", "a").write(" ".join(sys.argv[1:]) + "\\n")
sys.exit(int(open(sys.argv[0] + ".exit").read()) if __import__("os").path.exists(sys.argv[0] + ".exit") else 0)
' > "$1/.shared/gates/$g"
  done
}
final_check() {  # final_check <pack dir> <kind>: the body with $facts.output.kind as Archon quotes it
  sed "s/\$facts\.output\.kind/'$2'/" "$FC/body.sh" > "$1/run.sh"
  (cd "$1" && PACK_DIR="$1" bash "$1/run.sh") > "$1/out" 2>&1
}
calls() { (cd "$1/.shared/gates" && for f in *.log; do [[ -e "$f" ]] && printf '%s: %s\n' "${f%.log}" "$(tr '\n' ';' < "$f")"; done) | sort | tr '\n' '|'; }
gates "$FC/f1" architecture.py requirements.py feasibility.py
if final_check "$FC/f1" foundation; then
  got="$(calls "$FC/f1")"
  [[ "$got" == "architecture.py: ;|" ]] && pass "foundation, no launch.py: the full architecture gate only, and it says the launch check is missing" || fail "foundation calls: $got"
  grep -q "no launch check yet" "$FC/f1/out" || fail "foundation without launch.py says nothing"
else fail "final_check foundation: $(cat "$FC/f1/out")"; fi
gates "$FC/f2" architecture.py requirements.py feasibility.py launch.py
if final_check "$FC/f2" foundation; then
  got="$(calls "$FC/f2")"
  [[ "$got" == "architecture.py: ;|launch.py: form;|" ]] && pass "foundation with launch.py: the architecture gate, then launch.py form" || fail "foundation calls: $got"
else fail "final_check foundation with launch.py: $(cat "$FC/f2/out")"; fi
gates "$FC/c1" architecture.py requirements.py feasibility.py launch.py
if final_check "$FC/c1" coding; then
  got="$(calls "$FC/c1")"
  [[ "$got" == "architecture.py: ;|feasibility.py: ;|requirements.py: ;|" ]] && pass "coding: architecture, requirements, feasibility; no launch form" || fail "coding calls: $got"
else fail "final_check coding: $(cat "$FC/c1/out")"; fi
gates "$FC/x1" architecture.py requirements.py feasibility.py launch.py
echo 1 > "$FC/x1/.shared/gates/launch.py.exit"
if final_check "$FC/x1" foundation; then fail "final_check passed with launch.py form failing"; else pass "a failing launch.py form fails final_check"; fi
gates "$FC/x2" architecture.py requirements.py feasibility.py
if final_check "$FC/x2" other; then fail "final_check passed an unknown kind"; else pass "an unknown kind fails final_check"; fi

# ---------------------------------------------------------------------------------------------
# C, D. Archon itself: the pinned binary, run directly with a home of its own. The wall denies
# every path under a `.archon` folder, so it reads a copy of the pack without one (the pack's
# own .archon/config.yaml only keeps the bundled workflows out of a validation).
A="$FAKE_WORKSHOP/.archon-home/bin/archon-0.17.1"
if [[ ! -x "$A" ]]; then fail "no pinned Archon at $A (bin/archon downloads it)"; echo "== $fails failed"; exit 1; fi
export ARCHON_HOME="$FAKE_ROOT/archon-home"
mkdir -p "$ARCHON_HOME"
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
R="$FAKE_ROOT/project"
mkdir -p "$R/docs/requirements/plan"
cp "$P/docs/requirements/plan/features.yaml" "$R/docs/requirements/plan/features.yaml"
git -C "$R" init -q -b main
git -C "$R" add -A
git -C "$R" -c user.email=fake@example.invalid -c user.name=fake -c core.hooksPath=/dev/null commit -q -m base
dry() {  # dry <name> <workflow> <stubs file> [--exec-code]: the JSON trace in $FAKE_ROOT/<name>.json
  local name="$1" wf="$2" stubs="$3"; shift 3
  (cd "$R" && "$A" workflow run "$wf" --cwd "$R" --workflow-source "$AP" --dry-run --stubs "$stubs" "$@" --json) \
    > "$FAKE_ROOT/$name.json" 2> "$FAKE_ROOT/$name.err" || true
}

# C1. The foundation: scopes and todo run for real (the whole product's scopes for the
# architect; nothing to do), the fan-out completes with [] and needs no stub, the explicit join
# lets final_check through, publish is reached and the run ends `foundation`.
cat > "$FAKE_ROOT/req-foundation.yaml" <<'EOF'
facts: {number: 4, product: 3, kind: foundation, features: []}
restore: {restored: true, why: continued, files: 3, learnt: false, features: false, architecture: true, done: []}
final_check: "the gates pass"
publish: {outcome: foundation, number: 4, sections: 5, features: 0}
labels: {published: true}
EOF
dry req-foundation bdd-sprint-requirements "$FAKE_ROOT/req-foundation.yaml" --exec-code
# C2. A coding sprint: one feature to do (a stubbed child run), ends `ready`.
cat > "$FAKE_ROOT/req-coding.yaml" <<'EOF'
facts: {number: 5, product: 3, kind: coding, features: [home]}
restore: {restored: false, why: fresh, files: 0, learnt: false, features: false, architecture: true, done: []}
features_each: [{done: true}]
final_check: "the gates pass"
publish: {outcome: ready, number: 5, sections: 2, features: 1}
labels: {published: true}
EOF
dry req-coding bdd-sprint-requirements "$FAKE_ROOT/req-coding.yaml" --exec-code
# C2b. A failure before the join (a foundation whose marker named a feature: scopes refuses
# it) keeps final_check and publish from running.
sed 's/features: \[\]}/features: [home]}/' "$FAKE_ROOT/req-foundation.yaml" > "$FAKE_ROOT/req-fail.yaml"
dry req-fail bdd-sprint-requirements "$FAKE_ROOT/req-fail.yaml" --exec-code
# C3. An outcome outside the enum is refused (the schema names exactly ready and foundation).
sed 's/outcome: foundation/outcome: shipped/' "$FAKE_ROOT/req-foundation.yaml" > "$FAKE_ROOT/req-bad.yaml"
dry req-bad bdd-sprint-requirements "$FAKE_ROOT/req-bad.yaml" --exec-code
# C4. bdd-split: the foundation path files; the complete path skips packing.
cat > "$FAKE_ROOT/split-foundation.yaml" <<'EOF'
facts: {number: 3, url: u, title: t, product: /p, sprint: /s, partial: null}
choose: {path: foundation, features: [], delivered: [], remaining: [home], missing: []}
pack: {sections: 3, paths: [a, b, c]}
publish: {outcome: filed, number: 3, sprint: 4, start: [{key: issue-4, number: 4}]}
EOF
dry split-foundation bdd-split "$FAKE_ROOT/split-foundation.yaml"
cat > "$FAKE_ROOT/split-complete.yaml" <<'EOF'
facts: {number: 3, url: u, title: t, product: /p, sprint: /s, partial: null}
choose: {path: complete, features: [], delivered: [home], remaining: [], missing: []}
publish: {outcome: complete, number: 3, sprint: null, start: []}
EOF
dry split-complete bdd-split "$FAKE_ROOT/split-complete.yaml"
# C5. The placeholder bdd-foundation (plan step 6 builds it) fails at once, saying so.
printf '{}\n' > "$FAKE_ROOT/foundation.yaml"
dry foundation bdd-foundation "$FAKE_ROOT/foundation.yaml" --exec-code
judge "$FAKE_ROOT" <<'PY'
import json, os, sys
r = sys.argv[1]
def load(name):
    try:  # the trace is the first JSON document; a failed simulation prints a second one
        return json.JSONDecoder().raw_decode(open(os.path.join(r, name + ".json")).read().lstrip())[0]
    except ValueError:
        print(f"FAIL {name}: no trace: {open(os.path.join(r, name + '.err')).read()[-600:]}")
        return None
def states(d):
    return {t["nodeId"]: t for t in d.get("trace", [])}
d = load("req-foundation")
if d:
    t = states(d)
    print("ok   foundation: the simulation completed with outcome foundation" if d["outcome"] == "completed" and d["completedOutcome"] == "foundation" else f"FAIL foundation: {d['outcome']} {d['completedOutcome']} {d.get('nodeFailures')}")
    sc = json.loads(t.get("scopes", {}).get("output") or "{}")
    ok = t.get("scopes", {}).get("state") == "completed" and sc.get("ids") == [] and all(f in sc.get("text", "") for f in ("home:", "cases:", "contact:"))
    print("ok   scopes ran: no feature of its own, every feature's scope for the architect" if ok else f"FAIL scopes {t.get('scopes')}")
    print("ok   todo ran: nothing to do" if t.get("todo", {}).get("state") == "completed" and json.loads(t["todo"]["output"]) == [] else f"FAIL todo {t.get('todo')}")
    fe = t.get("features_each", {})
    print("ok   the fan-out completed with [] and no stub" if fe.get("state") == "completed" and json.loads(fe.get("output") or "null") == [] else f"FAIL features_each {fe}")
    arch = {k: v["state"] for k, v in t.items() if k.startswith("architecture__") or k == "save_architecture"}
    ok = arch and all(v == "skipped" for v in arch.values()) and "save_architecture" in arch
    print(f"ok   the architecture was restored, not asked again ({len(arch)} nodes skipped)" if ok else f"FAIL architecture {arch}")
    ok = t.get("final_check", {}).get("state") == "stubbed" and t.get("publish", {}).get("state") == "stubbed"
    print("ok   the explicit join reached final_check, then publish" if ok else f"FAIL final_check/publish {t.get('final_check')} {t.get('publish')}")
    print("ok   no stub left unused or missing" if not d["missingStubs"] and not d["unusedStubs"] else f"FAIL stubs {d['missingStubs']} {d['unusedStubs']}")
d = load("req-coding")
if d:
    t = states(d)
    ok = d["completedOutcome"] == "ready" and json.loads(t["todo"]["output"]) == ["home"] and t["features_each"]["state"] == "stubbed"
    print("ok   coding: one feature to do, a child run, outcome ready" if ok else f"FAIL coding {d['completedOutcome']} {t.get('todo')} {t.get('features_each')}")
    sc = json.loads(t["scopes"]["output"])
    print("ok   coding: the architect sees the sprint's feature only" if sc == {"ids": ["home"], "text": "home: the home page a visitor sees first"} else f"FAIL coding scopes {sc}")
d = load("req-fail")
if d:
    t = states(d)
    ok = d["outcome"] == "failed" and t.get("scopes", {}).get("state") == "failed" \
        and all(t.get(n, {}).get("state", "skipped") in ("skipped", None) for n in ("final_check", "publish", "features_each"))
    print("ok   a failure before the join: final_check and publish do not run" if ok else f"FAIL req-fail {d['outcome']} { {n: t.get(n, {}).get('state') for n in ('scopes', 'features_each', 'final_check', 'publish')} }")
d = load("req-bad")
if d:
    pub = states(d).get("publish", {})
    ok = d["outcome"] == "failed" and d["completedOutcome"] is None and pub.get("state") == "failed" and "output_format" in pub.get("reason", "")
    print("ok   an outcome outside [ready, foundation] fails publish's schema" if ok else f"FAIL bad outcome accepted: {d['outcome']} {d['completedOutcome']} {pub}")
d = load("foundation")
if d:
    t = states(d).get("not_built", {})
    ok = d["outcome"] == "failed" and d["completedOutcome"] is None and t.get("state") == "failed"
    print("ok   the placeholder bdd-foundation fails at once, ending no outcome" if ok else f"FAIL placeholder {d['outcome']} {t}")
d = load("split-foundation")
if d:
    print("ok   bdd-split, foundation: packed and filed" if d["completedOutcome"] == "filed" and states(d)["pack"]["state"] == "stubbed" else f"FAIL split foundation {d['completedOutcome']}")
    text = states(d)["pack"]["resolvedText"]
    print("ok   the pack node passes an explicit packing mode, not --foundation" if "--kind \"$kind\" --pack product" in text and "--foundation" not in text else f"FAIL pack text {text}")
d = load("split-complete")
if d:
    t = states(d)
    print("ok   bdd-split, complete: nothing packed" if d["completedOutcome"] == "complete" and t.get("pack", {}).get("state", "skipped") == "skipped" else f"FAIL split complete {d['completedOutcome']} {t.get('pack')}")
PY

# D. The bindings the pack declares, written for one repository into a temporary folder: every
# outcome of the requirements stage starts exactly one build, and both builds lead back to
# bdd-split.
B="$FAKE_ROOT/bindings"
if (cd "$R" && "$A" pack bindings bdd --repo github.com/acme/shop --host fake-host --run-as fake-user \
      --cwd "$R" --workflow-source "$AP" --out "$B" --json) > "$FAKE_ROOT/bindings.json" 2> "$FAKE_ROOT/bindings.err"; then
  pass "archon pack bindings writes the pack's bindings"
else
  fail "pack bindings: $(tail -c 800 "$FAKE_ROOT/bindings.err")"
fi
judge "$B" "$AP" <<'PY'
import glob, json, os, sys
import yaml
b, ap = sys.argv[1:]
starts, links = {}, {}
for f in sorted(glob.glob(os.path.join(b, "*.json"))):
    d = json.load(open(f))
    on = (d.get("on") or {}).get("runEnded")
    if not on:
        continue
    wf = d["binding"]["launch"]["workflowName"]
    starts.setdefault((on["workflowName"], on["outcome"]), []).append(wf)
    links[(on["workflowName"], on["outcome"])] = on.get("linked")
if not starts:
    print(f"FAIL no run-ended file read in {sorted(os.listdir(b)) if os.path.isdir(b) else b}")
    sys.exit(0)
short = {k: sorted(w.split(":")[-1] for w in v) for k, v in starts.items()}
want = {
    ("bdd-requirements", "ready"): ["bdd-split"],
    ("bdd-split", "filed"): ["bdd-sprint-requirements"],
    ("bdd-sprint-requirements", "ready"): ["bdd-ship"],
    ("bdd-sprint-requirements", "foundation"): ["bdd-foundation"],
    ("bdd-ship", "merged"): ["bdd-split"],
    ("bdd-foundation", "merged"): ["bdd-split"],
}
print("ok   the chain: " + "; ".join(f"{a} {o} -> {', '.join(w)}" for (a, o), w in sorted(want.items())) if short == want else f"FAIL bindings {short}")
enum = yaml.safe_load(open(os.path.join(ap, "bdd-sprint-requirements/bdd-sprint-requirements.yaml")))
pub = next(n for n in enum["nodes"] if n["id"] == "publish")["output_format"]["properties"]["outcome"]["enum"]
same = links.get(("bdd-sprint-requirements", "foundation")) is None and links.get(("bdd-sprint-requirements", "ready")) is None
print("ok   both builds start on the sprint's own item (no link followed)" if same else f"FAIL build links {links}")
want_links = {("bdd-ship", "merged"): {"kind": "part_of", "holder": "to"}, ("bdd-foundation", "merged"): {"kind": "part_of", "holder": "to"},
              ("bdd-split", "filed"): {"kind": "part_of", "holder": "from", "items": "/start"}}
got_links = {k: links.get(k) for k in want_links}
print("ok   bdd-split starts on the product (part_of, holder to) after either build; the requirements on the filed sprint (/start)" if got_links == want_links else f"FAIL links {got_links}")
builds = {"bdd-ship", "bdd-foundation"}
for o in pub:
    got = [w for w in short.get(("bdd-sprint-requirements", o), []) if w in builds]
    print(f"ok   requirements ending {o}: exactly one build starts ({got[0]})" if len(got) == 1 else f"FAIL {o} starts {got}")
PY

echo "== $fails failed"
exit $((fails ? 1 : 0))
