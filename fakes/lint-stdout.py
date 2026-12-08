#!/usr/bin/env python3
"""A bash step that declares `output_format` prints one JSON document on stdout, and nothing else.

Archon parses such a step's whole stdout as one JSON document; any other line fails the step
(v0.3.0-rc.1's freeze failed on `frozen.py record`'s progress line). This lint reads every bash
step with `output_format` and finds a command that writes to stdout and is not the last to do so
on its path through the body.

How it reads a body (a static reading, sound for the shapes the pack writes):
- line continuations are joined, heredoc bodies kept with the line that opens them, full-line
  comments dropped; a line is split into statements at `;`, `&&`, `||` and `|`, outside quotes,
  `$(…)` and backticks;
- a statement **prints** when its command writes to stdout and stdout is not redirected (`>&2`,
  `>/dev/null`, `> file`, `>> file`; `2>` alone does not count). Silent: assignments, `export`,
  `set`, `cd`, `cp`, `mv`, `mkdir`, `rm`, `test`/`[`/`[[`, `exit`, `true`, `grep -q`, `cmp -s`,
  `git add|checkout|fetch|clean|commit|worktree|merge` (git writes their chatter to stderr), and an
  inline Python (`python3 -c` or a heredoc) whose code has no `print(` and no `sys.stdout`;
- in a pipeline only its last command writes to the step's stdout;
- `if … then … else … fi` branches are alternatives, and an `exit` ends the path it is on.

A finding is a printing statement followed, on the same path, by another printing one. A step
with no printing statement is a finding too: it prints no result.

Limits: what a called program prints is not read (a `python3 x.py` that prints two documents is
not caught; the exec smoke catches it, tasks/v4-impl/tools/exec_smoke.py); `case` arms, loops and
functions are read as straight-line code; a quote or `$(` the scanner misreads gives a wrong
statement split. A finding that is not one is fixed by redirecting the call's stdout (`>&2`),
which costs nothing.

Usage: fakes/lint-stdout.py   (exit 1 on a finding)
"""
import glob
import os
import re
import sys

import yaml

sys.dont_write_bytecode = True
PACK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SILENT = {"set", "cd", "cp", "mv", "mkdir", "rm", "export", "unset", "local", "test", "[", "[[",
          "true", "false", "exit", "return", "shift", "trap", "wait", "read", ":", "shopt"}
GIT_SILENT = {"add", "checkout", "fetch", "clean", "commit", "worktree", "merge", "config"}
KEYWORDS = {"then", "else", "elif", "do"}
OPENERS = {"if", "while", "until", "for"}
CLOSERS = {"fi", "done"}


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
        if isinstance(doc, dict) and "nodes" in doc:
            yield from walk(doc["nodes"], os.path.relpath(f, PACK))


def lines_of(body):
    """Logical lines: continuations joined, heredoc bodies attached, full-line comments dropped."""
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
        doc = ""
        if m:
            end, kept = m.group(1), []
            while i < len(raw) and raw[i].strip() != end:
                kept.append(raw[i])
                i += 1
            i += 1
            doc = "\n".join(kept)
        out.append((line, doc))
    return out


def scan(text):
    """(i, char, top-level) for each character: top-level when outside quotes, $( ), ( ) and
    backticks. Quotes nest inside $( ) and $( ) inside double quotes, as bash reads them."""
    stack, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        top = stack[-1] if stack else None
        if top == "'":
            if c == "'":
                stack.pop()
            yield i, c, False
            i += 1
            continue
        if c == "\\":
            yield i, c, False
            if i + 1 < n:
                yield i + 1, text[i + 1], False
            i += 2
            continue
        if top in ('"', "`"):
            if c == top:
                stack.pop()
            elif top == '"' and text.startswith("$(", i):
                stack.append("$(")
                yield i, c, False
                yield i + 1, "(", False
                i += 2
                continue
            yield i, c, False
            i += 1
            continue
        level = not stack
        if c in "'\"`":
            stack.append(c)
            level = False
        elif text.startswith("$(", i):
            stack.append("$(")
            yield i, c, False
            yield i + 1, "(", False
            i += 2
            continue
        elif c == "(":
            stack.append("(")
            level = False
        elif c == ")" and stack:
            stack.pop()
            level = False
        yield i, c, level
        i += 1


def split(line):
    """Statements of a line, split at ; ;; && || | outside quotes, $( ) and backticks, up to an
    unquoted comment. Each is (text, piped): piped when a pipe follows it, so its stdout does not
    reach the step."""
    parts, cur, skip = [], "", 0
    for i, c, level in scan(line):
        if skip:
            skip -= 1
            continue
        if level:
            two = line[i:i + 2]
            if c == "#" and (i == 0 or line[i - 1].isspace()):
                break
            if two in ("&&", "||", ";;"):
                parts.append((cur, False))
                cur, skip = "", 1
                continue
            if c in "|;":
                parts.append((cur, c == "|"))
                cur = ""
                continue
        cur += c
    parts.append((cur, False))
    return [(p.strip(), piped) for p, piped in parts if p.strip()]


def unquote(text):
    """The text with every quoted string, $( ) and backtick span replaced by ''."""
    out, inside = [], False
    for _, c, level in scan(text):
        if level:
            if inside:
                out.append("''")
                inside = False
            out.append(c)
        else:
            inside = True
    if inside:
        out.append("''")
    return "".join(out)


def redirected(text):
    """stdout redirected: >&2, >/dev/null, > file, >> file, &> …; not 2> alone."""
    return bool(re.search(r"(^|[^0-9<>&])(1|&)?>{1,2}\s*\S", unquote(text)))


def prints(text, doc):
    """Does this statement write to stdout? (Before any redirection is looked at.)"""
    words = unquote(text).split()
    while words and words[0] == "!":
        words = words[1:]
    while words and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", words[0]):
        words = words[1:]
    if not words:
        return False  # an assignment, $( ) included
    if any(w in ("-q", "--quiet") for w in words[1:]) and words[0] in ("git", "grep"):
        return False
    cmd = words[0]
    if cmd in SILENT:
        return False
    if cmd == "grep" and any(w.startswith("-") and "q" in w for w in words[1:]):
        return False
    if cmd == "cmp" and "-s" in words:
        return False
    if cmd == "git":
        sub = next((w for w in words[1:] if not w.startswith("-") and "=" not in w and w != "core.hooksPath=/dev/null"), "")
        return sub not in GIT_SILENT
    if cmd in ("python3", "python") and ("-c" in words or doc):
        code = doc if doc else text
        return "print(" in code or "sys.stdout" in code
    return True


def statements(body):
    """(kind, path, text) in order: kind is print, exit, or quiet; path is the if-branches it sits in."""
    out, stack, counter = [], [], [0]
    for line, doc in lines_of(body):
        for text, piped in split(line):
            words = text.split()
            skip = False
            while words and (words[0] in KEYWORDS or words[0] in OPENERS or words[0] in CLOSERS
                             or words[0] in ("{", "}", "(", ")", "case", "esac", ";;")
                             or re.match(r"^[^=()]*\)$", words[0])):
                w = words.pop(0)
                if w in ("if", "while", "until", "for", "case"):
                    counter[0] += 1
                    stack.append([counter[0], 0])
                    if w in ("for", "case"):
                        skip = True  # `for x in …` / `case … in`: words, not a command
                        break
                elif (w in ("else", "elif") or re.match(r"^[^=()]*\)$", w)) and stack:
                    stack[-1][1] += 1  # an else, or a case arm: another alternative
                elif w in CLOSERS + ("esac",) if False else w in ("fi", "done", "esac") and stack:
                    stack.pop()
            text = " ".join(words)
            if skip or not text or text == ";;":
                continue
            path = tuple(tuple(s) for s in stack)
            if words[0] == "exit":
                out.append(("exit", path, text))
            elif not piped and prints(text, doc) and not redirected(text):
                out.append(("print", path, text))
            else:
                out.append(("quiet", path, text))
    return out


def alternatives(a, b):
    """Two paths in different branches of one if."""
    for x, y in zip(a, b):
        if x[0] == y[0] and x[1] != y[1]:
            return True
        if x != y:
            return False
    return False


def findings_of(body):
    seq = statements(body)
    printers = [(i, p, t) for i, (k, p, t) in enumerate(seq) if k == "print"]
    if not printers:
        return ["prints no result on stdout"]
    found = []
    for n, (i, path, text) in enumerate(printers):
        for j, later, ltext in printers[n + 1:]:
            if alternatives(path, later):
                continue
            ended = any(k == "exit" and path[:len(p)] == p and i < e < j
                        for e, (k, p, _) in enumerate(seq))
            if not ended:
                found.append(f"`{text[:90]}` writes to stdout, and `{ltext[:60]}` writes after it")
                break
    return found


def main():
    findings = []
    n = 0
    for rel, sid, body in steps():
        n += 1
        for f in findings_of(body):
            findings.append(f"{rel} {sid}: {f}")
    for f in findings:
        print(f"lint-stdout: {f}")
    print(f"lint-stdout: {len(findings)} finding(s) in {n} bash step(s) with output_format")
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
