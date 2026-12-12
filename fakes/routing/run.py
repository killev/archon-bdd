"""Two kinds of sprint, routed (plan step 5). Runs inside fakes/run's wall; every file is in
$FAKE_ROOT. Four parts:

  A. sprint.py: choose (no foundation, a delivered foundation, the same answer twice before it
     merges, nothing left) and sections (the packing mode, zero features only for a foundation);
  B. the pack's scripts against the fake host (fake.host()): bdd-split files the foundation, a
     rerun recovers it, a run stopped between the two links is finished, a closed sprint is not
     filed again; the requirements' facts read the kind, and their publish writes the sprint order
     (C4) for a foundation with no feature, twice the same; bdd-sprint-ship's claim refuses it;
     E46's way up (rc.23): an answer a feature interview handed upward reaches the product ticket,
     stops bdd-split until bdd-requirements (redo=features) settles it; plan_shape.py keeps a
     delivered feature's id and scope;
  C. Archon's own dry run (the pinned binary, a home of its own): a zero-feature
     bdd-foundation-requirements reaches publish through an empty fan-out; a failure before
     publish keeps it from running; each outcome is in the schema;
  D. `archon pack bindings` into a temporary folder: each outcome starts exactly one build.

A run stopped between publication and its outcome is the same script run again (B2, B8): it ends
the same and writes nothing twice.
"""
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

SPRINT = f"{PACK}/.shared/gates/sprint.py"

# ---------------------------------------------------------------------------------------------
# A. sprint.py
P = f"{FAKE_ROOT}/product"
write(f"{P}/docs/requirements/plan/features.yaml", '''features:
  - id: home
    scope: the home page a visitor sees first
  - id: cases
    scope: the list of cases
    depends_on: [home]
  - id: contact
    scope: the contact form
''')
write(f"{P}/docs/requirements/plan/rules.md", "Every page loads in a second.\n")
write(f"{P}/docs/requirements/product.brief.md", "A small site.\n")
write(f"{P}/docs/requirements/home.brief.md", "The home page.\n")
write(f"{P}/docs/requirements/cases.brief.md", "The cases.\n")


def branch(name, *files):
    """A default branch as fetched: a folder holding the given files."""
    d = f"{FAKE_ROOT}/main-{name}"
    os.makedirs(d, exist_ok=True)
    for f in files:
        write(f"{d}/{f}", "{}\n")
    return d


def choose(d, product=P):
    r = run(["python3", SPRINT, "choose", product], cwd=d, merge=True)
    r.out = r.out.rstrip("\n")
    return r


def expect_choice(why, d, path, feats):
    r = choose(d)
    if r.rc != 0:
        fail(f"{why}: choose failed: {r.out}")
        return
    judge(r'''import json, sys
why, got, path, feats = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3], json.loads(sys.argv[4])
ok = got["path"] == path and got["features"] == feats
print(f"ok   {why}: {path} {feats}" if ok else f"FAIL {why}: {got}")
''', why, r.out, path, feats)


M0 = branch("none")
expect_choice("no foundation on the default branch: the foundation, with no feature", M0, "foundation", "[]")
expect_choice("a docs/pack/frozen.json alone is no foundation", branch("legacy", "docs/pack/frozen.json"), "foundation", "[]")
r = choose(branch("rc17", "docs/foundation.json", "docs/frozen.json"))
if r.rc == 1 and r.out == "this product's records are where rc.17 kept them; move them to docs/pack/ (CHANGELOG, rc.18)":
    ok("a default branch with rc.17's docs/foundation.json and no docs/pack/: refused, no sprint chosen")
else:
    fail(f"rc.17's records: {r.rc} {r.out}")
M1 = branch("delivered", "docs/pack/foundation.json")
expect_choice("a delivered foundation: a coding sprint of up to three ready features", M1, "slice", '["home","cases","contact"]')
expect_choice("the foundation and home delivered: the rest", branch("home", "docs/pack/foundation.json", "docs/requirements/home.yaml"), "slice", '["cases","contact"]')
expect_choice("nothing left: complete", branch("done", "docs/pack/foundation.json", "docs/requirements/home.yaml", "docs/requirements/cases.yaml",
                                                 "docs/requirements/contact.yaml"), "complete", "[]")
expect_choice("nothing left and no foundation: complete, no foundation is filed",
              branch("done-legacy", "docs/requirements/home.yaml", "docs/requirements/cases.yaml", "docs/requirements/contact.yaml"), "complete", "[]")
# Duplicate filing: until the foundation merges, every run chooses it again, the same, so the
# marker is the same and the forge recovers the one ticket (part B) instead of filing another.
a, b = choose(M0).out, choose(M0).out
ok("the same default branch gives the same choice twice") if a == b else fail(f"choose differs: {a} / {b}")


def sections(d, out, *args):
    """sprint.py sections; stdout in <out>.json, stderr in <out>.err; its exit status."""
    r = run(["python3", SPRINT, "sections", P, out, *args], cwd=d)
    write(f"{out}.json", r.out)
    write(f"{out}.err", r.err)
    return r.rc


S0 = f"{FAKE_ROOT}/sections-foundation"
if sections(M0, S0, "--kind", "foundation", "--pack", "product") == 0:
    ok("sections of the foundation, no feature")
else:
    fail(f"foundation sections: {read(S0 + '.err').rstrip()}")
S0b = f"{FAKE_ROOT}/sections-foundation-again"
if sections(M0, S0b, "--kind", "foundation", "--pack", "product") != 0:
    fail(f"foundation sections again: {read(S0b + '.err').rstrip()}")
S1 = f"{FAKE_ROOT}/sections-coding"
if sections(M1, S1, "--kind", "coding", "--pack", "product", "home", "cases") == 0:
    ok("sections of a coding sprint")
else:
    fail(f"coding sections: {read(S1 + '.err').rstrip()}")
S2 = f"{FAKE_ROOT}/sections-features"
if sections(M1, S2, "--kind", "coding", "--pack", "features", "home") == 0:
    ok("sections of a coding sprint, its features only")
else:
    fail(f"features sections: {read(S2 + '.err').rstrip()}")
judge(r'''import json, sys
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
''', S0, S0b, S1, S2)
REFUSED = [
    ("a foundation with a feature", "--kind foundation --pack product home"),
    ("a foundation packing features only", "--kind foundation --pack features"),
    ("a coding sprint with no feature", "--kind coding --pack product"),
    ("a coding sprint of four features", "--kind coding --pack product home cases contact home2"),
    ("the old --foundation flag", "--foundation home"),
    ("no kind", "--pack product home"),
    ("no packing mode", "--kind coding home"),
    ("an unknown kind", "--kind both --pack product home"),
    ("a feature the list lacks", "--kind coding --pack product nosuch"),
    ("a feature named twice", "--kind coding --pack product home home"),
]
for i, (why, args) in enumerate(REFUSED):
    out = f"{FAKE_ROOT}/refused-{i}"
    rc = sections(M0, out, *args.split())
    if rc == 0:
        fail(f"sections accepted {why} ({args})")
    elif rc == 2 and not os.path.exists(f"{out}/sections.json"):
        ok(f"refused, nothing packed: {why}")
    else:
        fail(f"{why}: exit {rc}, {read(out + '.err').rstrip()}")
# Features left and none ready: said, exit 1.
CYC = f"{FAKE_ROOT}/product-cycle"
write(f"{CYC}/docs/requirements/plan/features.yaml",
      "features:\n  - id: a\n    scope: a\n    depends_on: [b]\n  - id: b\n    scope: b\n    depends_on: [a]\n")
r = choose(M0, CYC)
if r.rc == 0:
    fail(f"choose accepted a cycle: {r.out}")
elif "none has all its dependencies delivered" in r.out:
    ok("features left, none ready: refused, saying why")
else:
    fail(f"cycle: {r.out}")

# ---------------------------------------------------------------------------------------------
# B. The scripts against the fake host.
W = f"{FAKE_ROOT}/forge"
os.makedirs(W)
STATE = f"{W}/state.json"
os.environ["FAKE_FORGE_STATE"] = STATE
write(STATE, r'''{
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
''')
REPO = {"repo_host": "github.com", "repo_path": "acme/shop"}


def same_world(a, b):
    """The same repositories, items and links."""
    x, y = jload(a), jload(b)
    return all(x.get(k) == y.get(k) for k in ("repos", "items", "links"))


def h(name, script, *args, cwd=W, inputs=None, engine=None):
    """A pack script against the fake host; out/err/log in W/<name>.*; True when it exited 0."""
    r = host(script, *args, state=STATE, log=f"{W}/{name}.log", cwd=cwd, inputs=inputs, engine=engine)
    write(f"{W}/{name}.out", r.out)
    write(f"{W}/{name}.err", r.err)
    return r.rc == 0


def err(name):
    return read(f"{W}/{name}.err", "").rstrip("\n")


def cp(a, b):
    shutil.copyfile(a, b)


def edit_state(program, *args):
    must(["python3", "-", STATE, *[str(a) for a in args]], input=program)


# The product ticket as bdd-requirements publishes it: its files, a complete manifest.
write(f"{W}/publish-product.ts", f'''import {{ readFileSync }} from 'node:fs';
import {{ emit }} from 'archon:script';
import {{ publish }} from '{PACK}/.bdd/tickets.ts';
const paths = process.argv.slice(3);
emit(publish({{ repo: {{ host: 'github.com', path: 'acme/shop' }}, number: 3 }},
  paths.map(path => ({{ path, kind: 'file' as const, content: readFileSync(`${{process.argv[2]}}/${{path}}`, 'utf8') }}))));
''')
product_files = sorted(os.path.relpath(os.path.join(b_, f), P) for b_, _, fs in os.walk(f"{P}/docs") for f in fs)
if h("product", f"{W}/publish-product.ts", P, *product_files):
    ok("the product ticket #3 is published")
else:
    fail(f"product: {err('product')}")

CHOICE_F = '{"path":"foundation","features":[],"delivered":[],"remaining":["home","cases","contact"],"missing":[]}'


def split_facts(name, run_id):
    return h(name, "bdd-split/scripts/facts.ts", inputs=REPO, engine={"WORKFLOW_ID": run_id, "ARTIFACTS_DIR": f"{W}/art-{name}"})


def split_publish(name, run_id, choice, partial):
    return h(name, "bdd-split/scripts/publish.ts", inputs={**REPO, "choice": choice, "out": S0, "partial": partial},
             engine={"WORKFLOW_ID": run_id})


# B1. A run stopped right after it created the foundation's issue: no manifest, no link, so
# facts does not see it; publish recovers it by its marker and finishes filing it.
edit_state(r'''import json, sys
st = json.load(open(sys.argv[1]))
st["repos"][0]["issues"].append({"number": 11, "title": "Foundation (sprint of #3)", "labels": [],
    "body": "<!-- bdd:sprint 3 @foundation -->\n\nA run stopped right after creating this."})
json.dump(st, open(sys.argv[1], "w"), indent=1)
''')
ok("bdd-split facts reads the product") if split_facts("facts1", "split-1") else fail(f"facts1: {err('facts1')}")
# A run on no item files nothing: its links and outcome would start nothing.
cp(STATE, f"{W}/state-before-noitem.json")
if h("publish0", "bdd-split/scripts/publish.ts", inputs={**REPO, "number": 3, "choice": CHOICE_F, "out": S0, "partial": "null"},
     engine={"WORKFLOW_ID": "no-item-run"}):
    fail("publish filed on a run with no item")
elif "this run is on no item" in err("publish0") and same_world(STATE, f"{W}/state-before-noitem.json"):
    ok("a run on no item files nothing")
else:
    fail(f"publish0: {err('publish0')}")
ok("bdd-split publish files the foundation") if split_publish("publish1", "split-1", CHOICE_F, "null") else fail(f"publish1: {err('publish1')}")
judge(r'''import json, os, sys
w = sys.argv[1]
facts = json.load(open(os.path.join(w, "facts1.out")))
print("ok   facts: no sprint filed in part" if facts["partial"] is None else f"FAIL facts: {facts}")
out = json.load(open(os.path.join(w, "publish1.out")))
st = json.load(open(os.path.join(w, "state.json")))
repo = st["repos"][0]
sprints = [i for i in repo["issues"] if i["body"].startswith("<!-- bdd:sprint 3 ")]
ok = len(sprints) == 1 and out == {"outcome": "foundation", "number": 3, "sprint": sprints[0]["number"],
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
''', W)
N = read(f"{W}/sprint-number", "").strip()
cp(STATE, f"{W}/state-after-filing.json")

# B2. The same run again (a resume after it stopped before its outcome): the same sprint,
# nothing filed or published twice.
ok("bdd-split publish again") if split_publish("publish2", "split-1", CHOICE_F, "null") else fail(f"publish2: {err('publish2')}")
judge(r'''import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
out = json.load(open(os.path.join(w, "publish2.out")))
print("ok   the same sprint and outcome" if out["sprint"] == n and out["outcome"] == "foundation" else f"FAIL {out}")
st, before = (json.load(open(os.path.join(w, f))) for f in ("state.json", "state-after-filing.json"))
issues = lambda s: [(i["number"], i["body"], sorted(i["labels"]), len(i.get("comments", []))) for i in s["repos"][0]["issues"]]
print("ok   no second issue; the sprint's body, labels and comments as they were" if issues(st) == issues(before) else "FAIL the issues changed")
print("ok   no link added" if st["links"] == before["links"] else "FAIL links changed")
log = [json.loads(l) for l in open(os.path.join(w, "publish2.log"))]
touched = [e["op"] for e in log if e["write"] and e.get("changed") and str(e.get("request", {}).get("ref", {}).get("number", e.get("request", {}).get("subject", {}).get("ref", {}).get("number"))) == str(n)]
print("ok   no write changed the sprint ticket" if not touched else f"FAIL writes on the sprint: {touched}")
''', W, N)

# B3. A run stopped between the two links: the next run's facts finishes it, not refuses it.
edit_state(r'''import json, sys
p, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(p))
st["links"] = [l for l in st["links"] if not (l["kind"] == "depends_on" and l["to"]["key"] == f"issue-{n}")]
json.dump(st, open(p, "w"), indent=1)
''', N)
ok("facts lets a sprint filed in part through") if split_facts("facts3", "split-3") else fail(f"facts3: {err('facts3')}")
judge(r'''import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
facts = json.load(open(os.path.join(w, "facts3.out")))
print(f"ok   partial is #{n}" if facts["partial"] == n else f"FAIL partial {facts}")
st = json.load(open(os.path.join(w, "state.json")))
p = next(i for i in st["repos"][0]["issues"] if i["number"] == 3)
print("ok   no stop comment on the product" if not any(c["body"].startswith("<!-- bdd:split-stopped -->") for c in p.get("comments", [])) else "FAIL a stop comment")
''', W, N)
ok("publish finishes the sprint filed in part") if split_publish("publish3", "split-3", CHOICE_F, N) else fail(f"publish3: {err('publish3')}")
judge(r'''import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(os.path.join(w, "state.json")))
links = sorted((l["kind"], l["from"]["key"], l["to"]["key"]) for l in st["links"] if l["ended"] is None)
want = sorted([("part_of", f"issue-{n}", "issue-3"), ("depends_on", "issue-3", f"issue-{n}")])
print("ok   both links again, one sprint" if links == want and sum(i["body"].startswith("<!-- bdd:sprint 3 ") for i in st["repos"][0]["issues"]) == 1 else f"FAIL {links}")
out = json.load(open(os.path.join(w, "publish3.out")))
print("ok   filed, the same sprint" if out["outcome"] == "foundation" and out["sprint"] == n else f"FAIL {out}")
''', W, N)

# B4. Filed in full, stopped before its outcome: the ticket holds nothing a later stage saved
# (progress exactly `filed`), so a new run files it again the same way, writing nothing.
cp(STATE, f"{W}/state-before4.json")
ok("facts lets a filed sprint with no later stage through") if split_facts("facts4", "split-4") else fail(f"facts4: {err('facts4')}")
try:  # as Python prints it (an int, or None), as the bash version passed it on
    partial4 = str(jload(f"{W}/facts4.out")["partial"])
except (OSError, ValueError, KeyError):
    partial4 = ""
ok("and publish records filed again") if split_publish("publish4", "split-4", CHOICE_F, partial4) else fail(f"publish4: {err('publish4')}")
judge(r'''import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
f = json.load(open(os.path.join(w, "facts4.out")))
o = json.load(open(os.path.join(w, "publish4.out")))
st, before = (json.load(open(os.path.join(w, x))) for x in ("state.json", "state-before4.json"))
sprint = lambda s: next(i for i in s["repos"][0]["issues"] if i["number"] == n)
ok = f["partial"] == n and o["outcome"] == "foundation" and o["sprint"] == n and sprint(st) == sprint(before) and st["links"] == before["links"]
print("ok   the same sprint filed, its ticket and links untouched" if ok else f"FAIL {f} {o}")
''', W, N)
# A later stage saved into it (the requirements run is under way): open, refused, saying why.
edit_state(r'''import json, re, sys
p, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(p))
i = next(i for i in st["repos"][0]["issues"] if i["number"] == n)
head, rest = i["body"].split("~~~~json\n", 1)
m, tail = rest.split("\n~~~~", 1)
m = json.loads(m)
m["progress"], m["complete"] = ["filed", "architecture"], False
i["body"] = head + "~~~~json\n" + json.dumps(m, indent=1) + "\n~~~~" + tail
json.dump(st, open(p, "w"), indent=1)
''', N)
if split_facts("facts4b", "split-4"):
    fail("facts accepted a product whose sprint is open and under way")
elif f"sprint #{N} of this product is still open" in err("facts4b"):
    ok("an open sprint a later stage saved into: refused")
else:
    fail(f"facts4b: {err('facts4b')}")
judge(r'''import json, os, sys
st = json.load(open(os.path.join(sys.argv[1], "state.json")))
p = next(i for i in st["repos"][0]["issues"] if i["number"] == 3)
print("ok   the stop comment says why" if any(c["body"].startswith("<!-- bdd:split-stopped -->") for c in p.get("comments", [])) else "FAIL no stop comment")
''', W)

# B5. A partial sprint that is another sprint than this run would file: refused before any write.
CHOICE_C = '{"path":"slice","features":["home"],"delivered":[],"remaining":["home","cases","contact"],"missing":[]}'
cp(STATE, f"{W}/state-before5.json")
if split_publish("publish5", "split-5", CHOICE_C, N):
    fail("publish filed a coding sprint over a partial foundation")
elif "filed in part as another sprint" in err("publish5"):
    ok("a partial sprint of another marker: refused")
else:
    fail(f"publish5: {err('publish5')}")
ok("nothing was written") if same_world(STATE, f"{W}/state-before5.json") else fail("publish5 changed the forge")

# B6. The foundation was filed and closed (its sprint ended); the same marker is not filed again.
edit_state(r'''import json, sys
p, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(p))
for i in st["repos"][0]["issues"]:
    if i["number"] == n:
        i["state"], i["close_reason"] = "closed", "completed"
for l in st["links"]:
    l["ended"] = l["ended"] or "2026-01-01T00:00:00.000Z"
json.dump(st, open(p, "w"), indent=1)
''', N)
cp(STATE, f"{W}/state-before6.json")
if split_publish("publish6", "split-6", CHOICE_F, "null"):
    fail("publish filed a closed foundation again")
elif "was filed before and is closed" in err("publish6"):
    ok("a closed sprint with this marker: refused")
else:
    fail(f"publish6: {err('publish6')}")
judge(r'''import json, os, sys
w = sys.argv[1]
st, before = (json.load(open(os.path.join(w, f))) for f in ("state.json", "state-before6.json"))
print("ok   no issue, link or comment written" if st["repos"][0]["issues"] == before["repos"][0]["issues"] and st["links"] == before["links"] else "FAIL the forge changed")
''', W)
# Reopen it for the rest: the foundation sprint, open, its requirements not yet gathered.
cp(f"{W}/state-after-filing.json", STATE)


# B6b. A product plan that is not whole (C2, checked at both ends): bdd-split's facts runs the
# product interview's own shape check on the ticket's files and refuses, saying why on the ticket,
# instead of failing later in sprint.py.
BAD = f"{FAKE_ROOT}/product-bad"
shutil.copytree(P, BAD)
write(f"{BAD}/docs/requirements/plan/features.yaml",
      "features:\n  - id: home\n    scope: the first page\n    depends_on: [nowhere]\n  - id: Cases\n    scope: cases\n")
edit_state(r'''import json, sys
st = json.load(open(sys.argv[1]))
st["repos"][0]["issues"].append({"number": 20, "title": "A broken plan", "labels": ["bdd-product"], "body": "A plan."})
st["items"].append({"key": "issue-20", "projectKey": "acme/shop", "runs": ["split-20"]})
json.dump(st, open(sys.argv[1], "w"), indent=1)
''')
write(f"{W}/publish-product-20.ts", open(f"{W}/publish-product.ts").read().replace("number: 3 }", "number: 20 }"))
bad_files = sorted(os.path.relpath(os.path.join(b_, f), BAD) for b_, _, fs in os.walk(f"{BAD}/docs") for f in fs)
if not h("product20", f"{W}/publish-product-20.ts", BAD, *bad_files):
    fail(f"product20: {err('product20')}")
elif split_facts("facts20", "split-20"):
    fail("bdd-split facts took a product plan that is not whole")
elif "the product plan this ticket carries is not whole" in err("facts20") and "depends on 'nowhere'" in err("facts20") \
        and "'Cases'" in err("facts20") and "Traceback" not in err("facts20"):
    ok("a product plan that is not whole: facts refuses with the shape check's reasons, not a Python error")
else:
    fail(f"facts20: {err('facts20')}")
judge(r'''import json, os, sys
st = json.load(open(os.path.join(sys.argv[1], "state.json")))
p = next(i for i in st["repos"][0]["issues"] if i["number"] == 20)
c = [c["body"] for c in p.get("comments", []) if c["body"].startswith("<!-- bdd:split-plan-shape -->")]
print("ok   the product ticket says why the plan is refused, and how to fix it" if c and "nowhere" in c[0] and "redo" in c[0] else f"FAIL no shape comment: {p.get('comments')}")
''', W)

# B7. bdd-sprint-requirements facts: the kind from the marker.
def req_facts(name, run_id, expect, **more):
    return h(name, ".shared/scripts/requirements-facts.ts", inputs={**REPO, "expect": expect, **more}, engine={"WORKFLOW_ID": run_id})


edit_state(r'''import json, sys
p, n = sys.argv[1], int(sys.argv[2])
st = json.load(open(p))
st["items"].append({"key": f"issue-{n}", "projectKey": "acme/shop", "runs": ["req-f", "pub-f", "claim-f"]})
json.dump(st, open(p, "w"), indent=1)
''', N)
if not req_facts("rfacts-f", "req-f", "foundation"):
    fail(f"facts on the foundation: {err('rfacts-f')}")
if not req_facts("rfacts-9", "req-9", "coding"):
    fail(f"facts on a legacy sprint: {err('rfacts-9')}")
if req_facts("rfacts-10", "req-10", "coding"):
    fail("facts accepted a malformed marker")
else:
    ok(f"a malformed sprint marker: refused ({read(f'{W}/rfacts-10.err').encode()[:120].decode(errors='ignore').rstrip(chr(10))})")
judge(r'''import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
f = json.load(open(os.path.join(w, "rfacts-f.out")))
print("ok   the foundation: kind foundation, no feature" if f == {"number": n, "product": 3, "kind": "foundation", "features": []} else f"FAIL {f}")
f = json.load(open(os.path.join(w, "rfacts-9.out")))
print("ok   a legacy first sprint with a feature (labelled bdd-foundation) reads as coding" if f == {"number": 9, "product": 8, "kind": "coding", "features": ["home"]} else f"FAIL {f}")
''', W, N)

# B8. The requirements publish for the foundation: no feature, the sprint order (C4) with every
# file the run changed whole, outcome `ready`.
C = f"{FAKE_ROOT}/checkout"
os.makedirs(C)
must(["git", "-C", C, "init", "-q", "-b", "main"])
write(f"{C}/README.md", "A small site.\n")
must(["git", "-C", C, "add", "README.md"])
must(["git", "-C", C, "-c", "user.email=fake@example.invalid", "-c", "user.name=fake", "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "base"])
# What restore and the architect left in the checkout: the product's files and the architecture.
for rel in product_files:
    name = os.path.basename(rel)
    if not (name.startswith("home.") or name.startswith("cases.")):
        os.makedirs(os.path.dirname(f"{C}/{rel}"), exist_ok=True)
        shutil.copyfile(f"{P}/{rel}", f"{C}/{rel}")
write(f"{C}/docs/architecture/code.yaml", "area: code\ndecisions: []\n")
write(f"{C}/.alint.yml", "version: 1\nrules: []\n")


def req_publish(name, feats, kind):
    return h(name, ".shared/scripts/requirements-publish.ts", cwd=C, inputs={**REPO, "features": feats, "kind": kind},
             engine={"WORKFLOW_ID": "pub-f"})


ok("a zero-feature foundation publishes") if req_publish("rpub1", "[]", "foundation") else fail(f"rpub1: {err('rpub1')}")
cp(STATE, f"{W}/state-after-rpub1.json")
ok("published again (stopped before its outcome)") if req_publish("rpub2", "[]", "foundation") else fail(f"rpub2: {err('rpub2')}")
judge(r'''import json, os, sys
w, n = sys.argv[1], int(sys.argv[2])
out = json.load(open(os.path.join(w, "rpub1.out")))
print("ok   outcome ready, no feature" if out["outcome"] == "ready" and out["features"] == 0 and out["number"] == n else f"FAIL {out}")
print("ok   the same outcome the second time" if json.load(open(os.path.join(w, "rpub2.out"))) == out else "FAIL rpub2 differs")
st = json.load(open(os.path.join(w, "state.json")))
s = next(i for i in st["repos"][0]["issues"] if i["number"] == n)
body = s["body"]
m = json.loads(body[body.index("~~~~json") + 8:body.rindex("~~~~")])
paths = sorted(e["path"] for e in m["entries"])
ok = m["complete"] and m["progress"] == ["filed", "requirements"] and ".alint.yml" in paths and "docs/architecture/code.yaml" in paths \
    and "docs/order.yaml" in paths and not any(p.startswith("docs/requirements/home.") for p in paths)
print("ok   the ticket: requirements published, the architecture and product files and the order, no feature's" if ok else f"FAIL manifest {m['progress']} {paths}")
import re, yaml
sec = [c["body"] for c in s.get("comments", []) if c["body"].startswith("<!-- bdd:file docs/order.yaml part 1/1")]
m2 = re.search(r"\n(~{4,})\n(.*?)\n?\1", sec[-1], re.S) if sec else None
order = yaml.safe_load(m2.group(2)) if m2 else None
files = {f["path"]: f for f in (order or {}).get("files", [])}
ok = order is not None and order["kind"] == "foundation" and order["features"] == [] and order["sprint"] == n and order["done"] == "foundation" \
    and order["revision"] == 1 and len(order["base"]) == 40 and set(files) == set(paths) - {"docs/order.yaml"} \
    and all(len(f.get("sha256", "")) == 64 for f in files.values())
print("ok   the order: a foundation, no feature, every published file whole with its hash" if ok else f"FAIL order {order}")
before = json.load(open(os.path.join(w, "state-after-rpub1.json")))
print("ok   the second publish left the ticket as it was" if before["repos"] == st["repos"] else "FAIL the second publish changed the ticket")
''', W, N)
# B8b. A published sprint gathered again by hand (the way back from a ship that cannot take the
# order): facts refuses it unless the run was started with `redo` or `reset`; the publish then
# writes the order with its revision raised when anything in it changed.
if req_facts("rfacts-pub", "req-f", "foundation"):
    fail("facts took a published sprint without redo or reset")
elif "to gather them again, start this workflow by hand" in err("rfacts-pub"):
    ok("a published sprint: facts refuses a new run and names the way back (redo or reset)")
else:
    fail(f"rfacts-pub: {err('rfacts-pub')}")
if req_facts("rfacts-redo", "req-f", "foundation", redo="architecture"):
    ok("started by hand with redo=architecture, facts takes the published sprint")
else:
    fail(f"rfacts-redo: {err('rfacts-redo')}")
write(f"{C}/.alint.yml", "rules: [gathered again]\n")
if req_publish("rpub-redo", "[]", "foundation") and req_publish("rpub-redo2", "[]", "foundation"):
    judge(r'''import json, os, re, sys, yaml
w, n = sys.argv[1], int(sys.argv[2])
s = next(i for i in json.load(open(os.path.join(w, "state.json")))["repos"][0]["issues"] if i["number"] == n)
sec = [c["body"] for c in s.get("comments", []) if c["body"].startswith("<!-- bdd:file docs/order.yaml part 1/1")]
m = re.search(r"\n(~{4,})\n(.*?)\n?\1", sec[-1], re.S) if sec else None
order = yaml.safe_load(m.group(2)) if m else {}
print("ok   gathered again with a file changed: the order republished with revision 2, and run again it stays 2"
      if order.get("revision") == 2 else f"FAIL republished order {order}")
''', W, N)
else:
    fail(f"rpub-redo: {err('rpub-redo')}{err('rpub-redo2')}")
write(f"{C}/.alint.yml", "version: 1\nrules: []\n")
write(f"{os.environ['FAKE_OUTSIDE']}/read/secret", "outside the checkout\n")  # the link's target is there
os.symlink(f"{os.environ['FAKE_OUTSIDE']}/read/secret", f"{C}/docs/linked.md")
cp(STATE, f"{W}/state-before-rpub-link.json")
if req_publish("rpub-link", "[]", "foundation"):
    fail("publish carried a link")
elif "no regular file" in err("rpub-link") and same_world(STATE, f"{W}/state-before-rpub-link.json"):
    ok("publish refuses a link left in the checkout, writing nothing")
else:
    fail(f"rpub-link: {err('rpub-link')}")
os.remove(f"{C}/docs/linked.md")
for name, feats, kind, why in (
        ("rpub-coding-none", "[]", "coding", "a coding sprint with no feature"),
        ("rpub-found-feat", '["home"]', "foundation", "a foundation with a feature"),
        ("rpub-kind", "[]", "", "no kind"),
        ("rpub-marker", '["home"]', "coding", "a coding sprint on the foundation's ticket (its marker says otherwise)")):
    cp(STATE, f"{W}/state-before-{name}.json")
    if req_publish(name, feats, kind):
        fail(f"publish accepted {why}")
    elif same_world(STATE, f"{W}/state-before-{name}.json"):
        ok(f"publish refuses {why}, writing nothing")
    else:
        fail(f"{name} changed the forge")

# B9. bdd-sprint-ship's claim refuses the foundation (bdd-foundation-ship builds it), writing nothing.
CC = f"{FAKE_ROOT}/claim-checkout"
os.makedirs(CC)
must(["git", "-C", CC, "init", "-q", "-b", "main"])
cp(STATE, f"{W}/state-before-claim.json")
if h("claim-f", ".shared/scripts/sprint-claim.ts", cwd=CC, inputs={**REPO, "kind": "coding"},
     engine={"WORKFLOW_ID": "claim-f", "ARTIFACTS_DIR": f"{W}/art-claim"}):
    fail("bdd-sprint-ship claimed the foundation")
elif "is the foundation sprint, which bdd-foundation-ship builds, not bdd-sprint-ship" in err("claim-f"):
    ok("bdd-sprint-ship's claim refuses the foundation")
else:
    fail(f"claim-f: {err('claim-f')}")
# The run's last node (all_done) then sets the labels: a ticket that is no coding sprint keeps its own.
if h("labels-f", ".shared/scripts/sprint-labels.ts", cwd=CC, inputs={**REPO, "kind": "coding"}, engine={"WORKFLOW_ID": "claim-f"}):
    ok("bdd-sprint-ship's labels node ends on the foundation")
else:
    fail(f"labels-f: {err('labels-f')}")
judge(r'''import json, os, sys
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
''', W, CC)

# B10. E46's way up (rc.23; rc23-plan.md 5.2). A sprint's feature interview handed an answer of the
# owner upward (docs/requirements/home.upward.json, written by the round's script): the sprint's
# publish carries it to the product ticket (a round of the owner's log, an entry of
# plan/upward.yaml not settled, one comment); bdd-split refuses to file the next sprint, saying why;
# bdd-requirements takes the published ticket only with redo=features; its publish settles the entry,
# and bdd-split goes on.
import yaml  # noqa: E402

edit_state(r'''import json, sys
st = json.load(open(sys.argv[1]))
st["repos"][0]["issues"] += [{"number": 40, "title": "A small site, again", "labels": ["bdd-product"], "body": "A small site."},
                             {"number": 41, "title": "Sprint 2 (home)", "labels": ["bdd-sprint"], "body": "<!-- bdd:sprint 40 home -->\nThe home page."}]
st["items"] += [{"key": "issue-40", "projectKey": "acme/shop", "runs": ["split-40a", "split-40b", "req-40a", "req-40b", "req-40c", "pubp-40"]},
                {"key": "issue-41", "projectKey": "acme/shop", "runs": ["pub-41"]}]
ref = lambda k: {"id": f"item-{k}", "projectKey": "acme/shop", "key": k, "title": None}
st.setdefault("links", []).append({"id": "link-41", "kind": "part_of", "from": ref("issue-41"), "to": ref("issue-40"), "at": "t",
                                   "via": "cli", "by": None, "fromRun": None, "ended": None})
json.dump(st, open(sys.argv[1], "w"), indent=1)
''')
write(f"{W}/publish-product-40.ts", open(f"{W}/publish-product.ts").read().replace("number: 3 }", "number: 40 }"))
if not h("product40", f"{W}/publish-product-40.ts", P, *product_files):
    fail(f"product40: {err('product40')}")
C41 = f"{FAKE_ROOT}/checkout-41"
os.makedirs(C41)
must(["git", "-C", C41, "init", "-q", "-b", "main"])
write(f"{C41}/README.md", "A small site.\n")
must(["git", "-C", C41, "add", "README.md"])
must(["git", "-C", C41, "-c", "user.email=fake@example.invalid", "-c", "user.name=fake", "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "base"])
for rel in product_files:
    if not os.path.basename(rel).startswith(("home.", "cases.")):
        os.makedirs(os.path.dirname(f"{C41}/{rel}"), exist_ok=True)
        shutil.copyfile(f"{P}/{rel}", f"{C41}/{rel}")
QUOTE = 'Split it: "home-editing" becomes its own feature with R21 and R36'
write(f"{C41}/docs/requirements/home.yaml", "feature: home\nrules: []\n")
jdump(f"{C41}/docs/requirements/home.upward.json", [{"what": "home-editing becomes a feature of its own, with R21 and R36", "quote": QUOTE}])


def p40(*paths):
    """The product ticket #40's files as published (read through the pack's own reader)."""
    write(f"{W}/read-40.ts", f'''import {{ emit }} from 'archon:script';
import {{ read, manifestFull }} from '{PACK}/.bdd/tickets.ts';
import {{ viewIssue }} from '{PACK}/.shared/issue.ts';
const issue = {{ repo: {{ host: 'github.com', path: 'acme/shop' }}, number: 40 }};
emit({{ complete: manifestFull(viewIssue(issue).body)?.complete, files: Object.fromEntries(read(issue).map(s => [s.path, s.content])) }});
''')
    h("read40", f"{W}/read-40.ts")
    return json.loads(read(f"{W}/read40.out", "{}").strip() or "{}")


def comments40(marker):
    issue = next(i for i in jload(STATE)["repos"][0]["issues"] if i["number"] == 40)
    return [c["body"] for c in issue.get("comments", []) if c["body"].startswith(marker)]


if not h("pub41", ".shared/scripts/requirements-publish.ts", cwd=C41, inputs={**REPO, "features": '["home"]', "kind": "coding"},
         engine={"WORKFLOW_ID": "pub-41"}):
    fail(f"pub41: {err('pub41')}")
t = p40()
up = yaml.safe_load(t.get("files", {}).get("docs/requirements/plan/upward.yaml", "") or "[]")
log40 = t.get("files", {}).get("docs/requirements/product.owner.md", "")
check(up == [{"sprint": 41, "feature": "home", "what": "home-editing becomes a feature of its own, with R21 and R36", "quote": QUOTE,
             "settled": False}]
      and t.get("complete") is True,
      "E46, the way up: the sprint's publish adds the entry to the product ticket's plan/upward.yaml, not settled; the ticket stays published", str(t)[:400])
check(log40.startswith("# The product owner's answers on the feature list\n") and "## Round 1\n\n<!-- upward sprint 41 home -->\n\n### Asked\n\n"
      "In the requirements of home, sprint 41: home-editing becomes a feature of its own, with R21 and R36\n\n### Answered\n\n" + QUOTE + "\n" in log40,
      "E46, the way up: a round of the product owner's log, written by script, with the owner's words as the answer", log40)
c = comments40("<!-- bdd:upward -->")
check(len(c) == 1 and "once the sprint in work has merged, start bdd-requirements on this issue with the input `redo=features`" in c[0]
      and "| #41 | `home` | home-editing becomes a feature of its own, with R21 and R36 | " + QUOTE.replace('|', '\\|') + " |" in c[0],
      "E46, the way up: one marked comment for people, with the owner's words (Fable's F1, F3)", str(c))
cp(STATE, f"{W}/state-after-pub41.json")
h("pub41b", ".shared/scripts/requirements-publish.ts", cwd=C41, inputs={**REPO, "features": '["home"]', "kind": "coding"},
  engine={"WORKFLOW_ID": "pub-41"})
check(same_world(STATE, f"{W}/state-after-pub41.json"), "E46, the way up: published again (a resume), nothing is written twice")
# Fable's F1: the feature's file names the same answer again in other words (a later turn): no new entry.
jdump(f"{C41}/docs/requirements/home.upward.json", [{"what": "home-editing becomes a feature of its own, with R21 and R36", "quote": QUOTE},
                                                   {"what": "the editing of home is split out", "quote": QUOTE}])
h("pub41c", ".shared/scripts/requirements-publish.ts", cwd=C41, inputs={**REPO, "features": '["home"]', "kind": "coding"},
  engine={"WORKFLOW_ID": "pub-41"})
check(len(yaml.safe_load(p40()["files"]["docs/requirements/plan/upward.yaml"])) == 1,
      "E46, Fable's F1: the same quote under another `what` is the same answer: no second entry, no second round")

# Fable's F3: while the sprint is open (not merged yet), bdd-requirements does not settle the answer.
def req40(name, run_id, **inputs):
    return h(name, "bdd-requirements/scripts/facts.ts", cwd=CP, inputs={**REPO, **inputs}, engine={"WORKFLOW_ID": run_id})


CP = f"{FAKE_ROOT}/checkout-40"
os.makedirs(CP)
must(["git", "-C", CP, "init", "-q", "-b", "main"])
check(not req40("req40c", "req-40c", redo="features") and "sprint 41 is still open; start this again with redo=features once it has merged"
      in err("req40c"), "E46, Fable's F3: bdd-requirements' facts refuses while the product's sprint is open", err("req40c"))
edit_state(r'''import json, sys
st = json.load(open(sys.argv[1]))
next(i for i in st["repos"][0]["issues"] if i["number"] == 41)["state"] = "closed"
json.dump(st, open(sys.argv[1], "w"), indent=1)
''')

# The reader: bdd-split files no sprint on a list the owner changed.
check(not split_facts("facts40", "split-40a") and "bdd-split stopped: the owner answered, in a sprint's requirements, something that changes "
      "the feature list" in err("facts40") and "sprint 41, home: home-editing becomes" in err("facts40")
      and len(comments40("<!-- bdd:upward -->")) == 1 and "bdd-split stopped" in comments40("<!-- bdd:upward -->")[0],
      "E46: bdd-split's facts refuses while an entry is not settled, saying why on the product ticket", err("facts40"))
r = run(["python3", SPRINT, "choose", f"{W}/art-facts40/product"], cwd=M0, merge=True)
check(r.rc == 1 and "the owner's answers change the feature list" in r.out and "start bdd-requirements on the product issue with "
      "redo=features" in r.out, "E46: sprint.py choose refuses the same, naming the way out", r.out)

# Settling it: bdd-requirements with redo=features takes the published ticket; its publish settles.
check(not req40("req40a", "req-40a") and "redo=features" in err("req40a") and "sprint 41, home" in err("req40a"),
      "E46: bdd-requirements' facts refuses the published ticket without redo=features, naming it", err("req40a"))
check(req40("req40b", "req-40b", redo="features"), "E46: started with redo=features, bdd-requirements' facts takes it", err("req40b"))
shutil.copytree(f"{W}/art-facts40/product/docs", f"{CP}/docs", dirs_exist_ok=True)  # as restore writes the ticket's files
FEATS = json.dumps([{"id": "home", "title": "Home", "depends_on": []}, {"id": "home-editing", "title": "Editing home", "depends_on": ["home"]}])
check(h("pubp40", "bdd-requirements/scripts/publish.ts", cwd=CP, inputs={**REPO, "features": FEATS}, engine={"WORKFLOW_ID": "pubp-40"}),
      "E46: the product's publish runs", err("pubp40"))
up = yaml.safe_load(p40().get("files", {}).get("docs/requirements/plan/upward.yaml", "") or "[]")
check([e["settled"] for e in up] == [True], "E46: the product's publish settles the entry", str(up))
c = comments40("<!-- bdd:upward -->")
check(len(c) == 1 and "The feature list took in the owner's answers (the table). bdd-split files the next sprint." in c[0]
      and "redo=features" not in c[0] and "| #41 | `home` |" in c[0],
      "E46, Fable's F5: the one comment now says the list took the answers in", str(c))
check(split_facts("facts40b", "split-40b"), "E46: settled, bdd-split's facts goes on", err("facts40b"))
r = run(["python3", SPRINT, "choose", f"{W}/art-facts40b/product"], cwd=M0, merge=True)
check(r.rc == 0, "E46: and sprint.py choose chooses", r.out)

# plan_shape.py (rc.23): a feature the default branch already holds keeps its id and its scope.
G = f"{FAKE_ROOT}/delivered"
os.makedirs(G)
must(["git", "-C", G, "init", "-q", "-b", "main"])
shutil.copytree(f"{P}/docs", f"{G}/docs")
write(f"{G}/docs/requirements/home.yaml", "feature: home\nrules: []\n")
must(["git", "-C", G, "add", "-A"])
must(["git", "-C", G, "-c", "user.email=fake@example.invalid", "-c", "user.name=fake", "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "home merged"])
SHAPE = f"{PACK}/.shared/gates/plan_shape.py"
for name, text, want in (
        ("kept", "features:\n  - id: home\n    scope: the home page a visitor sees first\n  - id: home-editing\n    scope: editing the home page\n    depends_on: [home]\n", None),
        ("dropped", "features:\n  - id: start\n    scope: the home page a visitor sees first\n", "feature 'home' is delivered"),
        ("rescoped", "features:\n  - id: home\n    scope: the home page, without its editing\n",
         'its scope changed: a delivered feature keeps its scope: put it back as "the home page a visitor sees first"')):
    d = f"{FAKE_ROOT}/shape-{name}"
    shutil.copytree(f"{P}/docs", f"{d}/docs")
    write(f"{d}/docs/requirements/plan/features.yaml", text)
    r = run(["python3", SHAPE, "--strict", d], cwd=G, merge=True)
    check((r.rc == 0) if want is None else (r.rc == 1 and want in r.out),
          f"plan_shape.py: a delivered feature {'kept with its scope, a new one beside it: pass' if want is None else name + ': refused'}", r.out)

# ---------------------------------------------------------------------------------------------
# C, D. Archon itself: the pinned binary, run directly with a home of its own. The wall denies
# every path under a `.archon` folder, so it reads a copy of the pack without one (the pack's
# own .archon/config.yaml only keeps the bundled workflows out of a validation).
A = pinned_archon()
if not os.access(A, os.X_OK):
    fail(f"no pinned Archon at {A} (bin/archon downloads it)")
    finish()
os.environ["ARCHON_HOME"] = f"{FAKE_ROOT}/archon-home"
os.makedirs(os.environ["ARCHON_HOME"])
AP = copy_pack(f"{FAKE_ROOT}/pack")
R = f"{FAKE_ROOT}/project"
os.makedirs(f"{R}/docs/requirements/plan")
shutil.copyfile(f"{P}/docs/requirements/plan/features.yaml", f"{R}/docs/requirements/plan/features.yaml")
must(["git", "-C", R, "init", "-q", "-b", "main"])
must(["git", "-C", R, "add", "-A"])
must(["git", "-C", R, "-c", "user.email=fake@example.invalid", "-c", "user.name=fake", "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", "base"])


def dry(name, wf, stubs, *more):
    """Archon's dry run; the JSON trace in $FAKE_ROOT/<name>.json."""
    r = run([A, "workflow", "run", wf, "--cwd", R, "--workflow-source", AP, "--dry-run", "--stubs", stubs, *more, "--json"], cwd=R)
    write(f"{FAKE_ROOT}/{name}.json", r.out)
    write(f"{FAKE_ROOT}/{name}.err", r.err)


# C1. The foundation, its architecture restored: the feature interviews' fan-out completes with
# [] and needs no stub, publish is reached and the run ends `ready`.
REQ_FOUNDATION = '''facts: {number: 4, product: 3, kind: foundation, features: []}
restore: {restored: true, why: continued, files: 3, learnt: false, features: false, architecture: true, done: []}
publish: {outcome: ready, number: 4, sections: 5, features: 0}
labels: {published: true}
'''
write(f"{FAKE_ROOT}/req-foundation.yaml", REQ_FOUNDATION)
dry("req-foundation", "bdd-foundation-requirements", f"{FAKE_ROOT}/req-foundation.yaml", "--exec-code")
# C2. A coding sprint: one feature to do (a stubbed child run), ends `ready`.
write(f"{FAKE_ROOT}/req-coding.yaml", '''facts: {number: 5, product: 3, kind: coding, features: [home]}
restore: {restored: false, why: fresh, files: 0, learnt: false, features: false, architecture: true, done: []}
features: [{done: true}]
publish: {outcome: ready, number: 5, sections: 2, features: 1}
labels: {published: true}
''')
dry("req-coding", "bdd-sprint-requirements", f"{FAKE_ROOT}/req-coding.yaml", "--exec-code")
# C2b. A failure before publish (a foundation whose facts named a feature: the architecture
# interview's subject refuses it) keeps the feature interviews and publish from running.
write(f"{FAKE_ROOT}/req-fail.yaml", '''facts: {number: 4, product: 3, kind: foundation, features: [home]}
restore: {restored: true, why: continued, files: 3, learnt: false, features: false, architecture: false, done: []}
labels: {published: true}
''')
dry("req-fail", "bdd-foundation-requirements", f"{FAKE_ROOT}/req-fail.yaml", "--exec-code")
# C3. An outcome outside the enum is refused (the schema names exactly ready).
write(f"{FAKE_ROOT}/req-bad.yaml", REQ_FOUNDATION.replace("outcome: ready", "outcome: shipped"))
dry("req-bad", "bdd-foundation-requirements", f"{FAKE_ROOT}/req-bad.yaml", "--exec-code")
# C4. bdd-split: the foundation path files; the complete path skips packing.
write(f"{FAKE_ROOT}/split-foundation.yaml", '''facts: {number: 3, url: u, title: t, product: /p, sprint: /s, partial: null}
choose: {path: foundation, features: [], delivered: [], remaining: [home], missing: []}
pack: {sections: 3, paths: [a, b, c]}
publish: {outcome: foundation, number: 3, sprint: 4, start: [{key: issue-4, number: 4}]}
''')
dry("split-foundation", "bdd-split", f"{FAKE_ROOT}/split-foundation.yaml")
write(f"{FAKE_ROOT}/split-complete.yaml", '''facts: {number: 3, url: u, title: t, product: /p, sprint: /s, partial: null}
choose: {path: complete, features: [], delivered: [home], remaining: [], missing: []}
publish: {outcome: complete, number: 3, sprint: null, start: []}
''')
dry("split-complete", "bdd-split", f"{FAKE_ROOT}/split-complete.yaml")
# (bdd-foundation-ship's own graph: fakes/ships.)
judge(r'''import json, os, sys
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
    print("ok   foundation: the simulation completed with outcome ready" if d["outcome"] == "completed" and d["completedOutcome"] == "ready" else f"FAIL foundation: {d['outcome']} {d['completedOutcome']} {d.get('nodeFailures')}")
    fe = t.get("features", {})
    print("ok   the feature interviews: none; the fan-out completed with [] and no stub" if fe.get("state") == "completed" and json.loads(fe.get("output") or "null") == [] else f"FAIL features {fe}")
    arch = {k: v["state"] for k, v in t.items() if k.startswith("architecture__") or k == "save_architecture"}
    ok = arch and all(v == "skipped" for v in arch.values()) and "save_architecture" in arch
    print(f"ok   the architecture was restored, not asked again ({len(arch)} nodes skipped)" if ok else f"FAIL architecture {arch}")
    print("ok   no final_check: publish is reached after the interviews" if "final_check" not in t and t.get("publish", {}).get("state") == "stubbed" else f"FAIL publish {t.get('publish')} {t.get('final_check')}")
    print("ok   no stub left unused or missing" if not d["missingStubs"] and not d["unusedStubs"] else f"FAIL stubs {d['missingStubs']} {d['unusedStubs']}")
d = load("req-coding")
if d:
    t = states(d)
    ok = d["completedOutcome"] == "ready" and t["features"]["state"] == "stubbed"
    print("ok   coding: one feature, a child run, outcome ready" if ok else f"FAIL coding {d['completedOutcome']} {t.get('features')}")
d = load("req-fail")
if d:
    t = states(d)
    ok = d["outcome"] == "failed" and t.get("architecture__subject", {}).get("state") == "failed" \
        and all(t.get(n, {}).get("state", "skipped") in ("skipped", None) for n in ("publish", "features"))
    print("ok   a failure before publish: the feature interviews and publish do not run" if ok else f"FAIL req-fail {d['outcome']} { {n: t.get(n, {}).get('state') for n in ('architecture__subject', 'features', 'publish')} }")
d = load("req-bad")
if d:
    pub = states(d).get("publish", {})
    ok = d["outcome"] == "failed" and d["completedOutcome"] is None and pub.get("state") == "failed" and "output_format" in pub.get("reason", "")
    print("ok   an outcome outside [ready] fails publish's schema" if ok else f"FAIL bad outcome accepted: {d['outcome']} {d['completedOutcome']} {pub}")
d = load("split-foundation")
if d:
    print("ok   bdd-split, foundation: packed, filed, ends foundation" if d["completedOutcome"] == "foundation" and states(d)["pack"]["state"] == "stubbed" else f"FAIL split foundation {d['completedOutcome']}")
    text = states(d)["pack"]["resolvedText"]
    print("ok   the pack node passes an explicit packing mode, not --foundation" if "--kind \"$kind\" --pack product" in text and "--foundation" not in text else f"FAIL pack text {text}")
d = load("split-complete")
if d:
    t = states(d)
    print("ok   bdd-split, complete: nothing packed" if d["completedOutcome"] == "complete" and t.get("pack", {}).get("state", "skipped") == "skipped" else f"FAIL split complete {d['completedOutcome']} {t.get('pack')}")
''', FAKE_ROOT)

# D. The bindings the pack declares, written for one repository into a temporary folder: every
# outcome of the requirements stage starts exactly one build, and both builds lead back to
# bdd-split.
B = f"{FAKE_ROOT}/bindings"
r = run([A, "pack", "bindings", "bdd", "--repo", "github.com/acme/shop", "--host", "fake-host", "--run-as", "fake-user",
         "--cwd", R, "--workflow-source", AP, "--out", B, "--json"], cwd=R)
write(f"{FAKE_ROOT}/bindings.json", r.out)
write(f"{FAKE_ROOT}/bindings.err", r.err)
if r.rc == 0:
    ok("archon pack bindings writes the pack's bindings")
else:
    fail(f"pack bindings: {r.err[-800:]}")
judge(r'''import glob, json, os, sys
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
    ("bdd-split", "foundation"): ["bdd-foundation-requirements"],
    ("bdd-split", "sprint"): ["bdd-sprint-requirements"],
    ("bdd-foundation-requirements", "ready"): ["bdd-foundation-ship"],
    ("bdd-sprint-requirements", "ready"): ["bdd-sprint-ship"],
    ("bdd-sprint-ship", "merged"): ["bdd-split"],
    ("bdd-foundation-ship", "merged"): ["bdd-split"],
}
print("ok   the chain: " + "; ".join(f"{a} {o} -> {', '.join(w)}" for (a, o), w in sorted(want.items())) if short == want else f"FAIL bindings {short}")
same = links.get(("bdd-foundation-requirements", "ready")) is None and links.get(("bdd-sprint-requirements", "ready")) is None
print("ok   both ships start on the sprint's own item (no link followed)" if same else f"FAIL ship links {links}")
want_links = {("bdd-sprint-ship", "merged"): {"kind": "part_of", "holder": "to"}, ("bdd-foundation-ship", "merged"): {"kind": "part_of", "holder": "to"},
              ("bdd-split", "foundation"): {"kind": "part_of", "holder": "from", "items": "/start"},
              ("bdd-split", "sprint"): {"kind": "part_of", "holder": "from", "items": "/start"}}
got_links = {k: links.get(k) for k in want_links}
print("ok   bdd-split starts on the product (part_of, holder to) after either ship; each requirements workflow on the filed sprint (/start)" if got_links == want_links else f"FAIL links {got_links}")
enum = yaml.safe_load(open(os.path.join(ap, "bdd-split/bdd-split.yaml")))
pub = next(n for n in enum["nodes"] if n["id"] == "publish")["output_format"]["properties"]["outcome"]["enum"]
print("ok   bdd-split ends foundation, sprint or complete: the chain forks at the split" if sorted(pub) == ["complete", "foundation", "sprint"] else f"FAIL split outcomes {pub}")
for o in ("foundation", "sprint"):
    got = short.get(("bdd-split", o), [])
    print(f"ok   bdd-split ending {o}: exactly one requirements workflow starts ({got[0]})" if len(got) == 1 else f"FAIL {o} starts {got}")
''', B, AP)

finish()
