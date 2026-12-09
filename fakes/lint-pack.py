#!/usr/bin/env python3
"""The pack's own lint: what could repeat the 7 December loss may not come back unnoticed.

Fails on, anywhere in the pack outside fakes/ and the allow-list (fakes/lint-allow.txt):
- a recursive delete: `rm -r…`, `shutil.rmtree`, a recursive `rmSync`/`rm`, `git clean`,
  `docker … prune`, `tailscale serve reset`, `vercel remove` / `vercel rm`;
  (the one deleter is .shared/gates/safe.py, and .shared/safe.ts for scripts);
- a `retry:` block on a `bash:` or `script:` node (they do not retry unless told; a step with
  side effects must not run twice);
- a `bash:` or `until_bash:` block without `set -euo pipefail`.

The allow-list holds one entry per line: `<path> | <rule> | <what> | <reason>`, where <what> is
the node id (for the bash and retry rules) or a piece of the offending line (for the delete
rule). An entry that no longer matches anything is reported, so the list only shrinks.

Usage: fakes/lint-pack.py            (from anywhere; exit 1 on a finding)
       fakes/lint-pack.py --write-allow   rewrite the allow-list with every current finding
                                          (for the first run only: each reason must then be read)
"""
import os
import re
import sys

import yaml

sys.dont_write_bytecode = True
FAKES = os.path.dirname(os.path.abspath(__file__))
PACK = os.path.dirname(FAKES)
ALLOW = os.path.join(FAKES, "lint-allow.txt")

DELETES = [
    ("rm -r", re.compile(r"\brm\b(?=[^\n;|&]*\s(-[A-Za-z]*[rR][A-Za-z]*|--recursive)(\s|$))")),
    ("rmtree", re.compile(r"\bshutil\.rmtree\b|\brmtree\(")),
    ("recursive rmSync", re.compile(r"\brm(Sync)?\([^)]*recursive\s*:\s*true")),
    ("git clean", re.compile(r"\bgit\b(\s+-C\s+\S+)?(\s+-c\s+\S+)*\s+clean\b|[\"']clean[\"']")),
    ("git worktree remove", re.compile(r"\bworktree[\"',\s]+remove\b")),
    ("prune", re.compile(r"\bdocker\b.*\bprune\b|\bsystem\s+prune\b|\bvolume\s+prune\b")),
    ("tailscale serve reset", re.compile(r"\btailscale\s+serve\s+reset\b")),
    ("vercel delete", re.compile(r"\bvercel\s+(remove|rm|project\s+rm|env\s+rm)\b")),
]
STRICT_LINE = re.compile(r"^\s*set\s+-euo\s+pipefail\s*(#.*)?$")


class _Strict:
    """A block is strict when its first line that is neither empty nor a comment is
    `set -euo pipefail`: before it, a command runs without it. The result-channel line
    `exec 3>&1 1>&2` (fakes/lint-stdout.py) may come first: it only rebinds descriptors."""

    @staticmethod
    def search(body):
        for line in body.splitlines():
            if not line.strip() or line.strip().startswith("#") or line.strip() == "exec 3>&1 1>&2":
                continue
            return bool(STRICT_LINE.match(line))
        return False


STRICT = _Strict()
SKIP_DIRS = {".git", "node_modules", "fakes", "__pycache__"}
SKIP_FILES = {os.path.join(".shared", "gates", "safe.py"), os.path.join(".shared", "safe.ts")}


def files():
    for base, dirs, names in os.walk(PACK):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for n in names:
            p = os.path.relpath(os.path.join(base, n), PACK)
            if p in SKIP_FILES or not n.endswith((".py", ".ts", ".mjs", ".cjs", ".js", ".sh", ".yaml", ".yml")):
                continue
            yield p


def nodes(obj, path_id=None):
    """Every (node id, node dict) in a workflow document, loop groups and their bodies included."""
    if isinstance(obj, dict):
        nid = obj.get("id") if isinstance(obj.get("id"), str) else path_id
        if "id" in obj:
            yield nid, obj
        for v in obj.values():
            yield from nodes(v, nid)
    elif isinstance(obj, list):
        for v in obj:
            yield from nodes(v, path_id)


def findings():
    out = []
    for p in files():
        text = open(os.path.join(PACK, p), encoding="utf-8", errors="replace").read()
        for i, line in enumerate(text.splitlines(), 1):
            stripped = line.strip()
            if stripped.startswith(("#", "//", "*")) and "rm" not in stripped[:3]:
                continue  # a comment that names a rule is not the rule
            for rule, rx in DELETES:
                if rx.search(line):
                    out.append((p, rule, stripped[:80], i))
        if p.endswith((".yaml", ".yml")):
            try:
                doc = yaml.safe_load(text)
            except yaml.YAMLError:
                continue
            for nid, node in nodes(doc):
                for key in ("bash", "until_bash"):
                    body = node.get(key)
                    if isinstance(body, str) and not STRICT.search(body):
                        out.append((p, f"{key} without set -euo pipefail", str(nid), 0))
                loop = node.get("loop_group") if isinstance(node.get("loop_group"), dict) else {}
                body = loop.get("until_bash")
                if isinstance(body, str) and not STRICT.search(body):
                    out.append((p, "until_bash without set -euo pipefail", str(nid), 0))
                if "retry" in node and ("bash" in node or "script" in node):
                    out.append((p, "retry on a bash or script node", str(nid), 0))
    return out


def load_allow():
    allow = []
    if os.path.isfile(ALLOW):
        for line in open(ALLOW):
            line = line.rstrip("\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = [x.strip() for x in line.split("|")]
            if len(parts) < 4 or not parts[3]:
                print(f"lint-pack: an allow-list entry without a reason: {line}", file=sys.stderr)
                sys.exit(2)
            allow.append(tuple(parts[:3]) + (parts[3],))
    return allow


def main(argv):
    found = findings()
    if argv[:1] == ["--write-allow"]:
        with open(ALLOW, "w") as f:
            f.write("# fakes/lint-pack.py allow-list: <path> | <rule> | <what> | <reason>. It only shrinks.\n")
            for p, rule, what, _ in sorted(set((a, b, c, 0) for a, b, c, _ in found)):
                f.write(f"{p} | {rule} | {what} | pre-existing before the safety step (7 Dec 2026); to be made strict or routed through safe.py\n")
        print(f"lint-pack: wrote {ALLOW}")
        return 0
    allow = load_allow()
    used, bad = set(), []
    for p, rule, what, line in found:
        by_node = rule.startswith(("bash", "until_bash", "retry"))  # a node id: exact
        hit = next((a for a in allow if a[0] == p and a[1] == rule
                    and (a[2] == what if by_node else (a[2] and a[2] in what))), None)
        if hit:
            used.add(hit)
        else:
            bad.append((p, rule, what, line))
    stale = [a for a in allow if a not in used]
    for p, rule, what, line in bad:
        print(f"lint-pack: {p}{':' + str(line) if line else ''}: {rule}: {what}")
    for a in stale:
        print(f"lint-pack: the allow-list entry no longer matches (remove it): {' | '.join(a[:3])}")
    print(f"lint-pack: {len(bad)} finding(s), {len(stale)} stale allow-list entr(ies), "
          f"{len(used)} allowed")
    return 1 if bad or stale else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
