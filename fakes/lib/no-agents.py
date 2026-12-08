#!/usr/bin/env python3
"""Copy the pack for Archon's dry run with no agent provider installed (a fake's home has none):
every AI node (`prompt:`, `command:`, `loop:`) becomes a bash node with the same id, edges,
condition, trigger rule and output format, so the graph routes exactly as before and every such
node is stubbed or given a schema placeholder (--default-stubs). The agents' own work is what a
fake never runs; the graph is what it checks.

    no-agents.py <pack> <copy>
"""
import os
import shutil
import sys

import yaml

KEEP = {"id", "depends_on", "when", "trigger_rule", "output_format", "always_run", "display", "timeout"}


def strip(obj):
    if isinstance(obj, dict):
        if isinstance(obj.get("id"), str) and any(k in obj for k in ("prompt", "command", "loop")):
            node = {k: v for k, v in obj.items() if k in KEEP}
            node["bash"] = "set -euo pipefail\necho '{}'\n"
            return node
        return {k: strip(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [strip(v) for v in obj]
    return obj


def main(src, dst):
    for base, dirs, files in os.walk(src):
        dirs[:] = [d for d in dirs if d not in (".git", ".archon", "fakes", "__pycache__", "node_modules")]
        rel = os.path.relpath(base, src)
        os.makedirs(os.path.join(dst, rel), exist_ok=True)
        for f in files:
            p, q = os.path.join(base, f), os.path.join(dst, rel, f)
            if f.endswith(".yaml") and rel != "." and not rel.startswith(".") and "nodes:" in open(p).read():
                doc = yaml.safe_load(open(p))
                if isinstance(doc, dict) and isinstance(doc.get("nodes"), list):
                    doc.pop("model", None)
                    doc.pop("provider", None)
                    doc["nodes"] = strip(doc["nodes"])
                    yaml.safe_dump(doc, open(q, "w"), sort_keys=False, allow_unicode=True)
                    continue
            shutil.copy2(p, q)


if __name__ == "__main__":
    main(*sys.argv[1:3])
