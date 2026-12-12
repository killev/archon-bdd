#!/usr/bin/env python3
"""fakes/round's stand-in gates: copied beside round.py as architecture.py, launch.py, order.py,
requirements.py and feasibility.py, so the round's steps are tested apart from the real gates (the
stand runs those). Each reads the checkout it runs in:

- architecture.py --interview: FAIL when docs/architecture/data.yaml holds `BROKEN`, or when a
  lint configuration file (.lintrc) differs from HEAD;
- launch.py form --kind <kind>: passes;
- order.py unsealed: FAIL when docs/architecture/interview/unseal.yaml is there;
- order.py ids: the decisions A1 and A2; exits 1 when $FAKE_ROOT/ids-fail is there;
- requirements.py <file>: FAIL when the file holds `BROKEN`, or `Q7-gone` (a question dropped);
- feasibility.py <file>: FAIL when the file holds `OVER` (past the budget).
"""
import json
import os
import subprocess
import sys

name = os.path.basename(sys.argv[0])
args = sys.argv[1:]


def head(path):
    p = subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else None


if name == "architecture.py":
    problems = []
    if os.path.isfile("docs/architecture/data.yaml") and "BROKEN" in open("docs/architecture/data.yaml").read():
        problems.append("docs/architecture/data.yaml: A999: the decision is broken")
    now = open(".lintrc").read() if os.path.isfile(".lintrc") else None
    if now != head(".lintrc"):
        problems.append("docs/architecture/code.yaml: lint.config: .lintrc is written or changed here: the architecture "
                        "names the lint configuration files and writes none")
    if problems:
        print("\n".join(problems))
        sys.exit(1)
    print("architecture: 2 file(s), 2 decision(s), pass the form check")
elif name == "launch.py":
    print(f"app.yaml: the form of a {args[-1]} sprint: pass")
elif name == "order.py" and args[:1] == ["unsealed"]:
    if os.path.isfile("docs/architecture/interview/unseal.yaml"):
        print("docs/architecture/interview/unseal.yaml: ops/reset.sh: A30 is no decision this sprint adds or changes")
        sys.exit(1)
    print("[]")
elif name == "order.py" and args[:1] == ["ids"]:
    if os.path.exists(os.path.join(os.environ["FAKE_ROOT"], "ids-fail")):
        print("order.py: the base cannot be read")
        sys.exit(1)
    print(json.dumps({"decisions": ["A1", "A2"], "rules": [], "review": [], "operator": []}))
elif name == "requirements.py" and len(args) == 1:
    text = open(args[0]).read() if os.path.isfile(args[0]) else ""
    if "BROKEN" in text:
        print(f"{args[0]}: R999: the rule is not EARS")
        sys.exit(1)
    if "Q7-gone" in text:
        print(f"{args[0]}: Q7 was put to the owner and is neither answered nor still asked: a question is never dropped")
        sys.exit(1)
    print(f"{args[0]}: pass")
elif name == "feasibility.py" and len(args) == 1:
    text = open(args[0]).read() if os.path.isfile(args[0]) else ""
    if "OVER" in text:
        print(f"{args[0]}: the examples' estimated seconds are past the budget")
        sys.exit(1)
    print(f"{args[0]}: fits a sprint")
else:
    sys.exit(f"gates.py: no stand-in for {name} {args}")
