#!/usr/bin/env python3
"""The reviewers' principles stay what the design made them (plan, step 10's lints for step 7).

Fails when:
- a principles file (.shared/principles/foundation.md, sprint.md) is longer than LIMIT lines;
- the two share a paragraph: they hold no judgment text in common (design 1.4);
- the foundation's names `tests/` or a browser: a foundation has no user and no tests of a
  feature (design 1.2). One sentence is allowed (rc.17, text 9): it tells the reviewer that the
  validation ran the placeholder page's one test in a browser and that the reviewer needs none;
- a reviewer's input written by the pack (the principles, the report's form, the verify text, the
  prompts of both reviewer workflows, the given list review-pin writes) names
  `docs/architecture/` or `docs/requirements/` as a whole folder: a reviewer reads the order's
  files, never the whole architecture (bdd-t53's cause 1);
- a reviewer workflow's agent prompt does not start with the principles (`$pin.output.principles`)
  or the verify text, word for word from the pack.

Usage: fakes/lint-principles.py      (exit 1 on a finding)
"""
import os
import re
import sys

import yaml

sys.dont_write_bytecode = True
PACK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(PACK, ".shared", "principles")
LIMIT = 40
WHOLE_FOLDER = re.compile(r"docs/(architecture|requirements)/?(?=[`'\")\s,.;:]|$)")
problems = []


def text(path):
    return open(os.path.join(PACK, path)).read()


def paragraphs(t):
    return {p.strip() for p in re.split(r"\n\s*\n|\n(?=\d+\. )", t) if len(p.strip()) > 40}


f, s = text(".shared/principles/foundation.md"), text(".shared/principles/sprint.md")
for name, t in (("foundation.md", f), ("sprint.md", s)):
    if len(t.splitlines()) > LIMIT:
        problems.append(f"{name}: {len(t.splitlines())} lines, more than {LIMIT}")
for shared in paragraphs(f) & paragraphs(s):
    problems.append(f"foundation.md and sprint.md share a paragraph: {shared[:80]}…")
# rc.17's text 9 says the reviewer needs no browser; it is the one mention allowed (t53 cause 1 is
# a rule nobody can meet, which this sentence lifts rather than sets).
NO_BROWSER = ("The placeholder page's test is one of those cases: the validation ran it in a browser, "
              "and you need none.")
if re.search(r"tests/|\bbrowser", f.replace(NO_BROWSER, ""), re.I):
    problems.append("foundation.md names tests/ or a browser")

inputs = {name: text(f".shared/principles/{name}") for name in ("foundation.md", "sprint.md", "report-form.md", "verify.md")}
inputs["review-pin.ts"] = text(".shared/scripts/review-pin.ts")
for wf in ("bdd-review-foundation", "bdd-review-sprint"):
    doc = yaml.safe_load(text(f"{wf}/{wf}.yaml"))
    for node in doc["nodes"]:
        if "prompt" not in node:
            continue
        inputs[f"{wf}:{node['id']}"] = node["prompt"]
        first = node["prompt"].lstrip().splitlines()[0].strip()
        if first not in ("$pin.output.principles", "$pin.output.verify_text"):
            problems.append(f"{wf}:{node['id']}: the prompt starts with {first!r}, not the principles or the verify text")
for name, t in inputs.items():
    for m in WHOLE_FOLDER.finditer(t):
        problems.append(f"{name}: names {m.group(0)} as a whole folder")

for p in problems:
    print(f"FAIL {p}")
print(f"lint-principles: {len(problems)} finding(s)")
sys.exit(1 if problems else 0)
