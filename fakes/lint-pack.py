#!/usr/bin/env python3
"""The pack's own lint: a failure stays loud, and a step with side effects runs once.

Fails on, anywhere in the pack outside fakes/ and the allow-list (fakes/lint-allow.txt):
- a `retry:` block on a `bash:` or `script:` node (they do not retry unless told; a step with
  side effects must not run twice);
- a `bash:` or `until_bash:` block without `set -euo pipefail`;
- a script that imports `forge` from `archon:script` but .shared/forge.ts, which tries a transient
  forge failure again (rc.18): every other script imports it from there, so no call skips that;
- a deploy provider's name, in any file of the pack (fakes/ included) but CHANGELOG.md and
  ORIGIN.md (rc.20): how to commit is the pack's, how to deploy is the product's, so no sentence
  or line of the pack knows a provider. The words are held below in pieces, so this file passes
  its own rule;
- context7 for the writers (rc.20, plan section 10): W is every node whose prompt, or whose
  `command:` file, holds the writers' git sentence ("Do not stage, commit, stash or push"). A node
  of W whose id is `apply` (it applies a settled result: an answer) declares no `mcp` and holds
  none of the three sentences; every other
  node of W is in a workflow of the role table, holds its role's sentence exactly once (whitespace
  folded), neither of the other two, and declares exactly
  `mcp: { path: /etc/bdd/mcp/context7.json, optional: true }`. No node outside W declares `mcp`
  or holds any of the three; no `loop:` node declares `mcp` (Archon drops it there). The shared
  round (rc.23) renders its writers' prompts from `bdd-round/texts/<place>.<what>.md`: a text that
  holds the git sentence is a writer's, its role the place's (architecture: A; feature, source,
  product: R; tests, deliver: C); a `*.write.md` text is the block's `write` node's and holds its
  role's sentence exactly once and no other; any other writer text is `apply`'s and holds none;
  `first.md` and `again.md` are the delivery's code writer's (rc.23 S7: the block's `code`, an
  include of bdd-implement, whose `turn` holds the role's sentence and the `mcp`) and hold none;
  a text without the git sentence holds none. In the block, `write` declares exactly that `mcp`
  and no other node declares one;
- the watching tool for the writers (rc.23 S8, plan A3): W here is every node whose prompt or
  `command:` file holds the git sentence, the round's `write` and `apply` (their texts hold it), and
  bdd-mutate's `write_mutants` (it writes the mutants outside the checkout and runs their gate). A
  node of W without `Monitor` in `denied_tools` is a finding; no node outside W declares
  `denied_tools`. A writer waited 21 minutes on its own monitor in snf-site-5; without the tool a
  command past the ten-minute cap goes to the background and its end wakes the writer;
- the base question T9 (rc.24 S3): the screen sizes its default names, in
  .shared/docs/architecture-base.yaml, are settings.yaml's `standard_sizes`, the ones the standard
  checks read when a product's tests.yaml names none.
- the removed rules (rc.24 S5): no file under .shared/ or a bdd-*/ folder says again what rc.24
  took out of the pack: that a deploy script deletes nothing, that the build runs on the provider,
  `restart: unless-stopped`, that a lens must never ask it, or that the standards are written
  without asking. The words may wrap across lines. The code holds them in pieces, as it holds the
  providers' names; CHANGELOG.md and fakes/ may name them.

The allow-list holds one entry per line: `<path> | <rule> | <what> | <reason>`, where <what> is
the node id. An entry that no longer matches anything is reported, so the list only shrinks.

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
FORGE_WRAPPER = ".shared/forge.ts"
FORGE_IMPORT = re.compile(r"import\s+(?:type\s+)?\{([^}]*)\}\s*from\s*['\"]archon:script['\"]")


def imports_forge(text):
    """Whether a script imports `forge` itself (also as another name) from archon:script."""
    for m in FORGE_IMPORT.finditer(text):
        names = [n.strip() for n in m.group(1).split(",")]
        if any(re.fullmatch(r"forge(\s+as\s+\w+)?", n) for n in names):
            return True
    return False
SKIP_DIRS = {".git", "node_modules", "fakes", "__pycache__"}
SKIP_FILES = set()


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


# rc.20: the providers the pack knew before (rc.19 and earlier), as pieces of words.
PROVIDER_WORDS = re.compile("(?<![a-z])(" + "|".join(("ver" + "cel", "ne" + "on", "net" + "lify")) + ")(?![a-z])", re.I)
PROVIDER_FREE_EXCEPT = {"CHANGELOG.md", "ORIGIN.md"}


def provider_findings():
    """(path, line number, word) of every provider's name in a file of the pack (fakes/ too)."""
    out = []
    for base, dirs, names in os.walk(PACK):
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
        for n in names:
            p = os.path.relpath(os.path.join(base, n), PACK)
            if p in PROVIDER_FREE_EXCEPT:
                continue
            try:
                text = open(os.path.join(PACK, p), encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            for i, line in enumerate(text.splitlines(), 1):
                m = PROVIDER_WORDS.search(line)
                if m:
                    out.append((p, "a deploy provider's name", m.group(1), i))
    return out


# rc.20, section 10: the three sentences, word for word, and which workflow's writers say which.
CONTEXT7 = {
    "R": "When the brief or the architecture names the platform the product is built on, check in context7 "
         "(the `mcp__context7__*` tools) what that platform already does out of the box and what it cannot "
         "do as asked. What it already does is configuration: say so, and do not write it as new work to "
         "build. What conflicts with it you name, with what the documentation says, in the place this "
         "prompt already gives you for what you found or for what the owner must decide, before a rule is "
         "written on it. When those tools are not in your tool list or a lookup fails, go on and say in "
         "your reply what you assumed; a lookup is never a reason to stop, and it adds no question but the "
         "conflict itself.",
    "A": "Before you fix a version, an adapter, a provider's resource or its kind, or rely on two of them "
         "working together, check it in context7 (the `mcp__context7__*` tools): which versions exist and "
         "fit each other, what kind of thing each resource is at its provider and how it is created. Go by "
         "what the documentation says over what you remember. When those tools are not in your tool list "
         "or a lookup fails, decide as before and say in your reply what you assumed; a lookup is never a "
         "reason to stop or to ask the architect.",
    "C": "Before you rely on how a call, a flag, a configuration key or a default of a library, a "
         "framework, a CLI or a provider behaves, check it in context7 (the `mcp__context7__*` tools) for "
         "the version this repository pins, whatever you write it into, a script under `ops/` included. "
         "When those tools are not in your tool list or a lookup fails, go on and say in your reply what "
         "you assumed; a lookup is never a reason to stop or to ask a person.",
}
ROLES = {"bdd-requirements": "R", "bdd-interview-product": "R", "bdd-interview-feature": "R",
         "bdd-interview-architecture": "A", "bdd-tests": "C", "bdd-mutate": "C", "bdd-implement": "C"}
MCP = {"path": "/etc/bdd/mcp/context7.json", "optional": True}
GIT_SENTENCE = "Do not stage, commit, stash or push"
NO_LOOKUP = {"apply"}  # writers that apply a settled result: no context7 (plan 10.2)


def _fold(text):
    return re.sub(r"\s+", " ", text or "")


def context7_findings():
    out = []
    for p in files():
        if not p.endswith((".yaml", ".yml")) or "/" not in p:
            continue
        try:
            doc = yaml.safe_load(open(os.path.join(PACK, p), encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            continue
        if not isinstance(doc, dict) or not isinstance(doc.get("nodes"), list):
            continue
        wf = doc.get("name")
        for nid, node in nodes(doc["nodes"]):
            if not isinstance(nid, str) or not isinstance(node, dict):
                continue
            text = node.get("prompt") if isinstance(node.get("prompt"), str) else ""
            cmd = node.get("command")
            if cmd is None and isinstance(node.get("loop"), dict):
                cmd = node["loop"].get("command")
            if isinstance(cmd, str):
                f = os.path.join(PACK, os.path.dirname(p), "commands", f"{cmd}.md")
                if os.path.isfile(f):
                    text += "\n" + open(f, encoding="utf-8").read()
            folded = _fold(text)
            counts = {r: folded.count(_fold(t)) for r, t in CONTEXT7.items()}
            where = f"{wf}: {nid}"
            if wf == ROUND_WF:
                continue  # its prompts are texts of bdd-round/texts/ (round_text_findings)
            if "mcp" in node and "loop" in node:
                out.append((p, "context7: mcp on a loop: node (Archon drops it)", where, 0))
            if GIT_SENTENCE not in folded:
                if "mcp" in node or any(counts.values()):
                    out.append((p, "context7: mcp or a context7 sentence on a node that is no writer", where, 0))
                continue
            if nid in NO_LOOKUP:
                if "mcp" in node or any(counts.values()):
                    out.append((p, "context7: an apply node declares mcp or holds a context7 sentence", where, 0))
                continue
            role = ROLES.get(wf)
            if role is None:
                out.append((p, "context7: a writer in a workflow with no role", where, 0))
                continue
            if counts[role] != 1 or any(n for r, n in counts.items() if r != role):
                out.append((p, f"context7: a writer without its role's sentence ({role}) exactly once, or with another's",
                            f"{where} {counts}", 0))
            if node.get("mcp") != MCP:
                out.append((p, "context7: a writer whose mcp is not exactly the optional context7 config", where, 0))
    return out


CODE_TEXTS = ("first.md", "again.md")  # the code writer's: its role's sentence is bdd-implement's command's
TEXT_ROLES = {"architecture": "A", "feature": "R", "source": "R", "product": "R", "tests": "C", "deliver": "C"}
ROUND_WF = "bdd-round"


def round_text_findings():
    """The shared round's texts (bdd-round/texts/) and the block's writer nodes."""
    out = []
    texts = os.path.join(PACK, ROUND_WF, "texts")
    for f in sorted(os.listdir(texts)) if os.path.isdir(texts) else []:
        if not f.endswith(".md"):
            continue
        rel = f"{ROUND_WF}/texts/{f}"
        folded = _fold(open(os.path.join(texts, f), encoding="utf-8").read())
        counts = {r: folded.count(_fold(t)) for r, t in CONTEXT7.items()}
        place, what = ("deliver", "code") if f in CODE_TEXTS else (f[:-3].split(".", 1) + [""])[:2]
        if GIT_SENTENCE not in folded:
            if any(counts.values()):
                out.append((rel, "context7: a context7 sentence in a text that is no writer's", f, 0))
            continue
        role = TEXT_ROLES.get(place)
        if role is None:
            out.append((rel, "context7: a writer's text of a place with no role", f, 0))
        elif what == "write":
            if counts[role] != 1 or any(n for r, n in counts.items() if r != role):
                out.append((rel, f"context7: a writer's text without its role's sentence ({role}) exactly once, or with another's",
                            f"{f} {counts}", 0))
        elif any(counts.values()):
            out.append((rel, "context7: an apply text (no context7) holds a context7 sentence", f, 0))
    path = os.path.join(PACK, ROUND_WF, f"{ROUND_WF}.yaml")
    doc = yaml.safe_load(open(path, encoding="utf-8")) if os.path.isfile(path) else {}
    rel = f"{ROUND_WF}/{ROUND_WF}.yaml"
    for node in (doc or {}).get("nodes") or []:
        nid = node.get("id") if isinstance(node, dict) else None
        if not isinstance(nid, str):
            continue
        if nid == "write" and node.get("mcp") != MCP:
            out.append((rel, "context7: the round's write node does not declare exactly the optional context7 config", nid, 0))
        if nid != "write" and "mcp" in node:
            out.append((rel, "context7: a node of the round other than write declares mcp", nid, 0))
    return out


# rc.23 S8: the writers that hold no git sentence in their own node, by workflow.
MONITOR_W = {ROUND_WF: {"write", "apply"}, "bdd-mutate": {"write_mutants"}}


def monitor_findings():
    """W's nodes deny the watching tool (`denied_tools: [Monitor]`); no other node denies a tool."""
    out = []
    for p in files():
        if not p.endswith((".yaml", ".yml")) or "/" not in p:
            continue
        try:
            doc = yaml.safe_load(open(os.path.join(PACK, p), encoding="utf-8"))
        except (OSError, yaml.YAMLError):
            continue
        if not isinstance(doc, dict) or not isinstance(doc.get("nodes"), list):
            continue
        wf = doc.get("name")
        for nid, node in nodes(doc["nodes"]):
            if not isinstance(node, dict) or node.get("id") != nid or not isinstance(nid, str):
                continue  # an output form's `id` property, not a node
            text = node.get("prompt") if isinstance(node.get("prompt"), str) else ""
            cmd = node.get("command")
            if cmd is None and isinstance(node.get("loop"), dict):
                cmd = node["loop"].get("command")
            if isinstance(cmd, str):
                f = os.path.join(PACK, os.path.dirname(p), "commands", f"{cmd}.md")
                if os.path.isfile(f):
                    text += "\n" + open(f, encoding="utf-8").read()
            writer = GIT_SENTENCE in _fold(text) or nid in MONITOR_W.get(wf, ())
            denied = node.get("denied_tools")
            where = f"{wf}: {nid}"
            if writer and not (isinstance(denied, list) and "Monitor" in denied):
                out.append((p, "monitor: a writer without Monitor in denied_tools", where, 0))
            if not writer and "denied_tools" in node:
                out.append((p, "monitor: denied_tools on a node that is no writer", where, 0))
    return out


def base_sizes_findings():
    """rc.24 S3: T9's default in architecture-base.yaml names exactly settings.yaml's standard_sizes."""
    base = yaml.safe_load(open(os.path.join(PACK, ".shared", "docs", "architecture-base.yaml"), encoding="utf-8"))
    t9 = next((b for b in base if isinstance(b, dict) and b.get("base") == "T9"), {})
    named = [[int(w), int(h)] for w, h in re.findall(r"(\d+)×(\d+)", str(t9.get("default", "")))]
    want = yaml.safe_load(open(os.path.join(PACK, ".shared", "gates", "settings.yaml"), encoding="utf-8"))["standard_sizes"]
    if named == want:
        return []
    return [(".shared/docs/architecture-base.yaml", "T9's default names other sizes than settings.yaml standard_sizes",
             f"{named} vs {want}", 0)]


# rc.24 S5: the sentences of rules rc.24 removed, as pieces of words (a space between two pieces
# matches any run of whitespace, a line break included).
REMOVED = (("del" + "etes", "nothing"), ("on", "the", "prov" + "ider"), ("unless-" + "stopped",),
           ("never", "ask", "it"), ("written", "without", "ask" + "ing"))
REMOVED_WORDS = re.compile("|".join(r"(?<![\w-])" + r"\s+".join(map(re.escape, ws)) + r"(?![\w-])" for ws in REMOVED),
                           re.I)


def removed_findings(root=PACK):
    """(path, rule, words, line) of every removed rule's sentence under .shared/ and bdd-*/."""
    out = []
    tops = [d for d in sorted(os.listdir(root)) if d == ".shared" or d.startswith("bdd-")]
    for top in tops:
        for base, dirs, names in os.walk(os.path.join(root, top)):
            dirs[:] = sorted(d for d in dirs if d not in ("node_modules", "__pycache__"))
            for n in sorted(names):
                p = os.path.relpath(os.path.join(base, n), root)
                try:
                    text = open(os.path.join(root, p), encoding="utf-8").read()
                except (OSError, UnicodeDecodeError):
                    continue
                for m in REMOVED_WORDS.finditer(text):
                    out.append((p, "a rule rc.24 removed", " ".join(m.group(0).split()),
                                text.count("\n", 0, m.start()) + 1))
    return out


def findings():
    out = (provider_findings() + context7_findings() + round_text_findings() + monitor_findings()
           + base_sizes_findings() + removed_findings())
    for p in files():
        text = open(os.path.join(PACK, p), encoding="utf-8", errors="replace").read()
        if p.endswith((".ts", ".mjs", ".cjs", ".js")) and p != FORGE_WRAPPER and imports_forge(text):
            out.append((p, "forge imported from archon:script", "forge", 0))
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
