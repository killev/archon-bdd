#!/usr/bin/env python3
"""A bash step that declares `output_format` writes its result on one channel, fd 3, and nothing else.

Archon parses such a step's whole stdout as one JSON document; any other line fails the step
(v0.3.0-rc.1's freeze failed on `frozen.py record`'s progress line). The rule that makes this hold
by construction (Fable, 3a-analysis.md, change 2): the body's first line is

    exec 3>&1 1>&2

so everything the body runs writes to stderr, and the result alone is written with `>&3`. This
lint checks two things:

- the first line of the body is that exec line;
- each path through the body writes to fd 3 once: at least one statement ends in `>&3`, and no two
  of them follow each other on the same path (`if … else … fi` branches are alternatives, and an
  `exit` ends the path it is on).

A called program still prints what it prints; it now prints it to fd 3 only where the body says
`>&3`. The exec smoke (tasks/v4-impl/tools/exec_smoke.py) is what proves the engine reads it.

Usage: fakes/lint-stdout.py   (exit 1 on a finding)
"""
import glob
import os
import re
import sys

import yaml

sys.dont_write_bytecode = True
PACK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXEC = "exec 3>&1 1>&2"


def steps():
    """(workflow file, step id, body) of every bash step that declares output_format."""
    def walk(nodes, rel):
        for n in nodes or []:
            if not isinstance(n, dict):
                continue
            if "loop_group" in n:
                yield from walk(n["loop_group"].get("nodes"), rel)
            if "bash" in n and "output_format" in n:
                yield rel, n["id"], n["bash"]
    for f in sorted(glob.glob(os.path.join(PACK, "*", "*.yaml"))):
        doc = yaml.safe_load(open(f))
        if isinstance(doc, dict):
            yield from walk(doc.get("nodes"), os.path.relpath(f, PACK))


def lines_of(body):
    """Logical lines: continuations joined, heredoc bodies skipped, full-line comments dropped."""
    raw = body.split("\n")
    out, i = [], 0
    while i < len(raw):
        line = raw[i]
        while line.endswith("\\") and i + 1 < len(raw):
            i += 1
            line = line[:-1] + " " + raw[i]
        i += 1
        if line.strip().startswith("#") or not line.strip():
            continue
        m = re.search(r"<<-?\s*['\"]?(\w+)['\"]?", line)
        if m:
            while i < len(raw) and raw[i].strip() != m.group(1):
                i += 1
            i += 1
        out.append(line)
    return out


def split(line):
    """Statements of one line, at `;`, `&&` and `||` outside quotes and `$( )`; keywords kept."""
    parts, cur, depth, quote, i = [], "", 0, "", 0
    while i < len(line):
        c = line[i]
        if quote:
            cur += c
            if c == quote:
                quote = ""
        elif c in "'\"":
            quote, cur = c, cur + c
        elif line.startswith("$(", i):
            depth, cur, i = depth + 1, cur + "$(", i + 2
            continue
        elif c == ")" and depth:
            depth, cur = depth - 1, cur + c
        elif depth == 0 and (c == ";" or line.startswith("&&", i) or line.startswith("||", i)):
            parts.append(cur)
            cur = ""
            i += 2 if line[i:i + 2] in ("&&", "||") else 1
            continue
        else:
            cur += c
        i += 1
    parts.append(cur)
    return [p.strip() for p in parts if p.strip()]


def events(body):
    """(kind, path) in order: kind is `result` (a `>&3`) or `exit`; path is the if-branches it sits in."""
    out, stack, counter = [], [], [0]
    for line in lines_of(body):
        for text in split(line):
            words = text.split()
            while words and words[0] in ("if", "then", "else", "elif", "fi", "{", "}", "do", "done", "while", "for"):
                w = words.pop(0)
                if w == "if":
                    counter[0] += 1
                    stack.append([counter[0], 0])
                elif w in ("else", "elif") and stack:
                    stack[-1][1] += 1
                elif w == "fi" and stack:
                    stack.pop()
            if not words:
                continue
            path = tuple(tuple(s) for s in stack)
            if words[0] == "exit":
                out.append(("exit", path))
            elif re.search(r"(^|\s)>&3(\s|$)", " ".join(words)) and words[0] != "exec":
                out.append(("result", path))
    return out


def alternatives(a, b):
    for x, y in zip(a, b):
        if x[0] == y[0] and x[1] != y[1]:
            return True
        if x != y:
            return False
    return False


def findings_of(body):
    first = next((l.strip() for l in body.split("\n") if l.strip()), "")
    found = [] if first == EXEC else [f"the first line is not `{EXEC}`"]
    seq = events(body)
    results = [(i, p) for i, (k, p) in enumerate(seq) if k == "result"]
    if not results:
        found.append("writes no result to fd 3 (`>&3`)")
    for n, (i, path) in enumerate(results):
        for j, later in results[n + 1:]:
            if alternatives(path, later):
                continue
            ended = any(k == "exit" and path[:len(p)] == p and i < e < j for e, (k, p) in enumerate(seq))
            if not ended:
                found.append("writes to fd 3 twice on one path")
                break
    return found


def main():
    findings, n = [], 0
    for rel, sid, body in steps():
        n += 1
        findings += [f"{rel} {sid}: {f}" for f in findings_of(body)]
    for f in findings:
        print(f"lint-stdout: {f}")
    print(f"lint-stdout: {len(findings)} finding(s) in {n} bash step(s) with output_format")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
