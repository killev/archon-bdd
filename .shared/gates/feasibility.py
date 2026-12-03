#!/usr/bin/env python3
"""Whether each feature fits one sprint and its time budget, checked by script alone,
before anyone builds it.

For every docs/requirements/<feature>.yaml but the question catalogues
(*questions.yaml), deferred or not:
- it holds at most `feature.max_rules` rules and `feature.max_examples` examples a
  browser checks (<pack>/.shared/gates/settings.yaml);
- its examples fit its budget: the sum, over its browser-checked examples, of the
  cost of each one's kind (the example's `kind:`, else `default`; the `costs` of
  docs/architecture/tests.yaml) is at most its `budget.suite_seconds` (else the
  budget of tests.yaml);
- every example can run in the one environment the gates start (tests.yaml's
  `environment`): an example whose `given` names a change of environment (an
  environment variable, a key or a secret set, the app started with something else)
  is refused unless its rule is checked by review (`verify: review`).

Usage: feasibility.py [docs/requirements/<feature>.yaml ...]   (run from the repository
       root; with no file, every feature)
Prints each feature's estimate, then the problems, one per line; exits 1 when there
is any.
"""
import glob
import os
import re
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = yaml.safe_load(open(os.path.join(HERE, "settings.yaml")))
REQUIREMENTS = "docs/requirements"
TESTS_YAML = "docs/architecture/tests.yaml"
# What, in an example's `given`, asks for another environment than the one the gates start.
ENVIRONMENT = re.compile(r"\benv(ironment)?\b|\bkeys? (is|are) (set|unset|not set|missing|given)\b|\bsecrets?\b|"
                         r"\bvariables?\b|\b(re)?started with\b", re.I)


def number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def features():
    return sorted(f for f in glob.glob(f"{REQUIREMENTS}/*.yaml") if not f.endswith("questions.yaml"))


def main():
    files = sys.argv[1:] or features()
    if any(f.startswith("-") for f in files):
        print(__doc__)
        return 2
    if not files:
        print(f"no {REQUIREMENTS}/<feature>.yaml")
        return 1
    limits = SETTINGS.get("feature") or {}
    max_rules, max_examples = limits.get("max_rules", 40), limits.get("max_examples", 120)
    problems, notes = [], []
    try:
        tests = yaml.safe_load(open(TESTS_YAML)) if os.path.isfile(TESTS_YAML) else None
    except yaml.YAMLError as e:
        tests = None
        problems.append(f"{TESTS_YAML}: not YAML: {e}")
    tests = tests if isinstance(tests, dict) else {}
    costs = tests.get("costs") if isinstance(tests.get("costs"), dict) else {}
    if not number(costs.get("default")):
        problems.append(f"{TESTS_YAML} gives no costs.default, the seconds of an example: nothing to estimate with")
    budget = tests.get("budget") if isinstance(tests.get("budget"), dict) else {}
    default_suite = budget.get("suite_seconds", SETTINGS["suite_seconds"])

    for path in files:
        p = lambda msg: problems.append(f"{path}: {msg}")  # noqa: E731
        try:
            doc = yaml.safe_load(open(path))
        except (OSError, yaml.YAMLError) as e:
            p(f"cannot be read: {e}")
            continue
        if not isinstance(doc, dict):
            p("is not a mapping of keys")
            continue
        rules = [r for r in doc.get("rules") or [] if isinstance(r, dict)]
        own = doc.get("budget") if isinstance(doc.get("budget"), dict) else {}
        suite = own.get("suite_seconds", default_suite)
        examples, estimate, priced = 0, 0.0, True
        for r in rules:
            if r.get("verify") == "review":
                continue
            for e in r.get("examples") or []:
                if not isinstance(e, dict):
                    continue
                examples += 1
                eid = e.get("id", "?")
                kind = e.get("kind", "default")
                if not number(costs.get(kind)):
                    priced = False
                    if kind != "default":
                        p(f"example {eid}: kind {kind!r} has no cost in {TESTS_YAML} costs")
                else:
                    estimate += costs[kind]
                m = ENVIRONMENT.search(str(e.get("given", "")))
                if m:
                    p(f"example {eid}: its given names another environment ({m.group(0)!r}) than the one the gates "
                      f"start ({TESTS_YAML} environment); every example runs against that one instance: give rule "
                      f"{r.get('id', '?')} `verify: review`, or say the state the visitor meets instead")
        if len(rules) > max_rules:
            p(f"{len(rules)} rules, over the {max_rules} one sprint holds: split the feature")
        if examples > max_examples:
            p(f"{examples} browser-checked examples, over the {max_examples} one sprint holds: split the feature")
        if not number(suite) or suite <= 0:
            p(f"budget.suite_seconds {suite!r} is not seconds")
        elif priced and estimate > suite:
            p(f"its {examples} examples take about {estimate:g} s, over its budget of {suite:g} s: "
              "raise budget.suite_seconds, or split the feature")
        notes.append(f"{path}: {len(rules)} rules (at most {max_rules}), {examples} browser-checked examples "
                     f"(at most {max_examples}), about {estimate:g} s of {suite if not number(suite) else f'{suite:g}'} s"
                     + ("" if priced else " (some examples have no cost)"))
    for line in notes + problems:
        print(line)
    if problems:
        return 1
    print(f"feasibility: {len(files)} feature(s) fit a sprint and their budget")
    return 0


if __name__ == "__main__":
    sys.exit(main())
