#!/usr/bin/env python3
"""Look at the reference: the source the work copies, as `reference` in
docs/architecture/app.yaml names it (a `url`, or a local app it starts with `cwd`/`start`, as
the gates start the app, its data reset first). The requirements' steps that observe the source
use it; run it from the repository root.

  look.py kind                        {"kind": "url"|"local"|"none", "where": <url or cwd>}
  look.py page <path> [<w>x<h> ...] [--touch] [--out <file>]
                                      opens <path> on the reference at each size (default: the
                                      pack's standard sizes) and gives, per size, as JSON: the page's
                                      title, size and viewport, and every visible landmark, heading,
                                      link, button, field, picture and block of text with its box
                                      (x, y in CSS pixels from the page's top left, width, height;
                                      `clipped` where an ancestor cuts it), read twice half a second
                                      apart (`moving` where they differ, `changed` how many), after
                                      scrolling through it once; `truncated` when there were more
                                      parts than it lists, `cut` on a landmark's text, cut at 300
                                      characters (its parts are listed on their own, each whole),
                                      and on any other text longer than 20000. A page that does not
                                      come back as itself (not 2xx, another address or origin, a bot
                                      check in its place) is `"seen":false` with why, never
                                      measured; a 403, 429 or 503 is tried once more in a visible
                                      browser. Viewport only unless --touch (a phone: touch and
                                      mobile emulation). With --out the whole result goes to <file>
                                      and a short summary is printed.
  look.py run <script.cjs> [args]     runs your own Node script against the reference, for what a
                                      page shows after an action (a press, a hover, a key): it gets
                                      REFERENCE_URL (no trailing slash) and BDD_PLAYWRIGHT, the
                                      Playwright package to require (`const { chromium } =
                                      require(process.env.BDD_PLAYWRIGHT)`); print what it saw
  look.py record <feature|-> <json> [--round <n>]
                                      writes a source check (<json>: {"examples": [{id, verdict:
                                      holds|differs|not_seen, seen, at}]}) into the parts of each
                                      example's feature (`-`: found by its rule's id), section
                                      "Examples checked on the source", after what earlier checks
                                      wrote there (nothing measured is ever dropped); an example
                                      marked on_reference that the check left out is recorded
                                      `not_seen`, an id that is not one is left out with a note.
                                      Prints the counts it wrote: {"examples", "holds", "differs",
                                      "not_seen", "missing", "unknown"}
  look.py marked <feature>            the fingerprint of the feature's examples marked
                                      on_reference (ids, given, when, then): a source check is for
                                      those words only
  look.py unmarked <feature|-> <json> checks each example a fixer unmarked ({"unmarked": [{id, by,
                                      quote}]}): its quote, word for word, is in the brief, the
                                      feature's answers, an owner's log or the product's rules, and
                                      the example is no longer marked; records each in the parts;
                                      exits 1 naming any that is not so

The browser is the pack's own Playwright (settings.yaml `reference.playwright`), installed apart
from the project under ~/.cache/bdd-pack the first time; tests/ need not exist. Exits 1 when the
reference cannot be looked at at all (none, it does not start, the browser cannot be installed),
with why.
"""
import datetime
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import serve  # noqa: E402
import safe  # noqa: E402  the one deleter
import run as R  # noqa: E402  product and agent code runs through it
import tests as T  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SECTION = "## Examples checked on the source"
REQ = os.path.join("docs", "requirements")


class Failure(Exception):
    """The reference cannot be looked at: why, for the caller."""


def kind():
    ref = serve.spec("reference")
    if not ref:
        return {"kind": "none", "where": ""}
    if ref.get("url") and not ref.get("start"):
        return {"kind": "url", "where": str(ref["url"]).rstrip("/")}
    return {"kind": "local", "where": str(ref.get("cwd", "."))}


def playwright():
    """The pack's own Playwright package folder, installed the first time with its Chromium."""
    ver = str((T.SETTINGS.get("reference") or {}).get("playwright") or "")
    if not ver:
        raise Failure("settings.yaml names no reference.playwright version")
    home = os.path.join(os.path.expanduser("~"), ".cache", "bdd-pack", f"playwright-{ver}")
    pkg = os.path.join(home, "node_modules", "playwright")
    if not os.path.isfile(os.path.join(pkg, "package.json")):
        os.makedirs(os.path.dirname(home), exist_ok=True)
        new = safe.make("playwright-install", parent=os.path.dirname(home))
        try:
            p = subprocess.run(["npm", "install", "--prefix", new, "--no-audit", "--no-fund", "--loglevel=error",
                                f"playwright@{ver}"], capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired) as e:
            safe.discard_quietly(new)
            raise Failure(f"Playwright {ver} could not be installed: {e}")
        if p.returncode:
            safe.discard_quietly(new)
            raise Failure(f"Playwright {ver} could not be installed: {p.stderr[-300:]}")
        try:
            os.rename(new, home)  # whole or not at all; another run that got there first wins
            safe.release(new)
        except OSError:
            safe.discard_quietly(new)
    # Its Chromium (a shared cache; nothing is downloaded when it is there already).
    try:
        p = subprocess.run(["node", os.path.join(pkg, "cli.js"), "install", "chromium"],
                           capture_output=True, text=True, timeout=900)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Failure(f"Playwright's Chromium could not be installed: {e}")
    if p.returncode:
        raise Failure(f"Playwright's Chromium could not be installed: {(p.stderr or p.stdout)[-300:]}")
    return pkg


def sizes_of(args):
    out = []
    for a in args:
        m = re.fullmatch(r"(\d+)x(\d+)", a)
        if not m:
            raise Failure(f"a size is <width>x<height>, not {a!r}")
        out.append([int(m.group(1)), int(m.group(2))])
    return out or [list(s) for s in T.SETTINGS["standard_sizes"]]


def with_reference(fn):
    """Run fn(url) with the reference up: a url as it is; a local app started, its data reset
    as the reference gate resets it, and stopped after."""
    ref = serve.spec("reference")
    if not ref:
        raise Failure(f"{serve.APP_YAML} has no reference: this product copies nothing")
    try:
        with serve.App(ref) as r:
            r.reset()
            return fn(r.url.rstrip("/"))
    except (RuntimeError, FileNotFoundError, subprocess.TimeoutExpired) as e:
        raise Failure(f"the reference does not start: {e}")


def page(path, sizes, touch=False, out=None):
    pkg = playwright()

    def go(url):
        env = dict(os.environ, BDD_PLAYWRIGHT=pkg)
        try:
            p = subprocess.run(["node", os.path.join(HERE, "look.mjs"), url, path, json.dumps(sizes), "1" if touch else "0"],
                               capture_output=True, text=True, timeout=60 + 200 * len(sizes), env=env)
        except subprocess.TimeoutExpired:
            raise Failure("the page could not be read in time")
        if p.returncode or not p.stdout.strip():
            raise Failure("the page could not be read: " + (p.stderr or p.stdout)[-400:])
        return p.stdout.strip().splitlines()[-1]
    result = with_reference(go)
    if not out:
        print(result)
        return
    with open(out, "w") as f:
        f.write(result + "\n")
    d = json.loads(result)
    print(json.dumps({"path": d["path"], "file": out, "sizes": [
        {k: s.get(k) for k in ("size", "seen", "why", "title", "width", "height", "truncated", "changed") if k in s}
        | {"items": len(s.get("items") or [])} for s in d["sizes"]]}))


def run(script, args):
    """Run a script an agent wrote (under $ARTIFACTS_DIR) against the reference, through the
    runner, with the pack's Playwright."""
    pkg = playwright()
    art = os.environ.get("ARTIFACTS_DIR")
    if not art:
        raise Failure("no $ARTIFACTS_DIR: a script runs only from this run's artifacts")
    art = os.path.realpath(art)
    if os.path.islink(script) or not os.path.isfile(script):
        raise Failure(f"no script at {script} (a regular file, not a link)")
    script = os.path.realpath(script)
    if not script.startswith(art + os.sep):
        raise Failure(f"{script} is not under this run's artifacts ({art})")
    browsers = os.environ.get("PLAYWRIGHT_BROWSERS_PATH") or os.path.join(os.path.expanduser("~"), ".cache", "ms-playwright")

    def go(url):
        scratch = safe.make("reference-script")
        try:
            p = R.Command(["node", script], scratch,
                          {"BDD_PLAYWRIGHT": pkg, "REFERENCE_URL": url, "PLAYWRIGHT_BROWSERS_PATH": browsers,
                           "OUT_DIR": scratch},
                          root=os.path.dirname(script), args=args,
                          label="the reference script").run(timeout=900)
        except R.Refused as e:
            raise Failure(f"the script was refused, not run: {e}")
        except subprocess.TimeoutExpired:
            raise Failure("the script took more than 900 s")
        finally:
            safe.discard_quietly(scratch)
        sys.stdout.write(p.stdout)
        sys.stderr.write(p.stderr)
        return p.returncode
    return with_reference(go)


def features():
    """{feature: its requirements} of every feature file."""
    out = {}
    for f in sorted(glob.glob(os.path.join(REQ, "*.yaml"))):
        if f.endswith(".questions.yaml") or f.endswith(".lens-questions.yaml"):
            continue
        try:
            doc = T.yaml.safe_load(open(f)) or {}
        except T.yaml.YAMLError:
            continue
        if isinstance(doc, dict) and isinstance(doc.get("rules"), list):
            out[os.path.basename(f)[:-5]] = doc
    return out


def marked_examples(doc):
    return [e for r in doc.get("rules") or [] if isinstance(r, dict) for e in r.get("examples") or []
            if isinstance(e, dict) and e.get("on_reference") is True]


def fingerprint(doc):
    words = [[str(e.get(k, "")) for k in ("id", "given", "when", "then")] for e in marked_examples(doc)]
    return hashlib.sha256(json.dumps(sorted(words)).encode()).hexdigest()[:16]


def feature_of(eid, docs):
    rid = str(eid).split(".")[0]
    return next((f for f, d in docs.items() for r in d.get("rules") or [] if isinstance(r, dict) and str(r.get("id")) == rid), None)


def append_lines(feature, lines):
    """Lines into the feature's parts, at the end of the section (made when absent); what is
    there already stays."""
    path = os.path.join(REQ, f"{feature}.parts.md")
    text = open(path).read() if os.path.isfile(path) else ""
    head = ["Each example marked `on_reference`, looked at on the reference by a source check, each "
            "line with its day and check: `holds` (the source shows what it says), `differs` (it shows "
            "what follows), `not_seen` (it could not be looked at; the delivery's reference gate "
            "decides). A later line of an example is its latest verdict; earlier lines stay as measured.", ""]
    lines = [l for l in lines if l not in text.splitlines()]
    if not lines:
        return
    at = text.find("\n" + SECTION + "\n") if not text.startswith(SECTION + "\n") else 0
    if at == -1:
        text = text.rstrip("\n") + ("\n\n" if text.strip() else "") + SECTION + "\n\n" + "\n".join(head) + "\n".join(lines) + "\n"
    else:
        nxt = text.find("\n## ", at + len(SECTION) + 1)
        end = len(text) if nxt == -1 else nxt
        text = text[:end].rstrip("\n") + "\n" + "\n".join(lines) + "\n" + ("\n" + text[nxt + 1:] if nxt != -1 else "")
    with open(path, "w") as f:
        f.write(text)


def record(feature, source, rnd=None):
    data = json.load(open(source))
    docs = features()
    where = kind()
    day = datetime.date.today().isoformat()
    tag = f"[reference {where['where']}, {day}" + (f", check {rnd}]" if rnd else "]")
    scope = docs if feature == "-" else {feature: docs.get(feature, {})}
    marked = {str(e.get("id")): f for f, d in scope.items() for e in marked_examples(d)}
    counts = {"examples": 0, "holds": 0, "differs": 0, "not_seen": 0, "missing": 0, "unknown": 0}
    lines, done = {}, set()
    for e in data.get("examples") or []:
        eid, verdict = str(e.get("id", "")), str(e.get("verdict", ""))
        if eid not in marked or eid in done or verdict not in ("holds", "differs", "not_seen"):
            counts["unknown"] += 1
            print(f"left out: {eid!r} ({verdict}): not an example marked on_reference of this check, or twice", file=sys.stderr)
            continue
        done.add(eid)
        seen = " ".join(str(e.get("seen", "")).split())
        lines.setdefault(marked[eid], []).append(f"- {eid}: {verdict}" + (f", at {e.get('at')}" if e.get("at") else "")
                                                 + (f": {seen}" if seen else "") + f" {tag}")
        counts["examples"] += 1
        counts[verdict] += 1
    for eid in sorted(set(marked) - done):
        lines.setdefault(marked[eid], []).append(f"- {eid}: not_seen: the check did not report it {tag}")
        counts["missing"] += 1
        counts["not_seen"] += 1
    for f, ls in lines.items():
        append_lines(f, ls)
    print(json.dumps(counts))


def norm(s):
    return " ".join(re.sub(r"[`*\"“”‘’']", "", str(s)).lower().split())


def unmarked(feature, source):
    data = json.load(open(source))
    docs = features()
    bad, lines = [], {}
    day = datetime.date.today().isoformat()
    for u in data.get("unmarked") or []:
        eid, quote = str(u.get("id", "")), norm(u.get("quote", ""))
        f = feature if feature != "-" else feature_of(eid, docs)
        doc = docs.get(f or "", {})
        if not f or not doc:
            bad.append(f"{eid}: no feature holds it"); continue
        if any(str(e.get("id")) == eid for e in marked_examples(doc)):
            bad.append(f"{eid}: still marked on_reference"); continue
        texts = [json.dumps(doc.get("answers") or [], ensure_ascii=False)]
        for p in [os.path.join(REQ, "product.brief.md"), os.path.join(REQ, f"{f}.brief.md"),
                  os.path.join(REQ, "plan", "rules.md"), *glob.glob(os.path.join(REQ, "*.owner.md")),
                  os.path.join("docs", "architecture", "architecture.owner.md")]:
            if os.path.isfile(p):
                texts.append(open(p).read())
        if len(quote) < 12 or not any(quote in norm(t) for t in texts):
            bad.append(f"{eid}: its quote is not, word for word, in the brief, the answers, an owner's log or the product's rules: {u.get('quote', '')!r}")
            continue
        lines.setdefault(f, []).append(f"- {eid}: unmarked, the source's behaviour is not what it promises, by {u.get('by', '')}: "
                                       f"\"{' '.join(str(u.get('quote', '')).split())}\" [{day}]")
    for f, ls in lines.items():
        append_lines(f, ls)
    if bad:
        print("unmarked without a ground:\n" + "\n".join(bad))
        return 1
    print(json.dumps({"unmarked": sum(len(x) for x in lines.values())}))
    return 0


def main():
    serve._stop_on_term()
    a = sys.argv[1:]
    try:
        if a[:1] == ["kind"]:
            print(json.dumps(kind()))
        elif a[:1] == ["page"] and len(a) >= 2:
            rest, touch, out = a[2:], False, None
            if "--touch" in rest:
                rest.remove("--touch"); touch = True
            if "--out" in rest:
                i = rest.index("--out"); out = rest[i + 1]; del rest[i:i + 2]
            page(a[1], sizes_of(rest), touch, out)
        elif a[:1] == ["run"] and len(a) >= 2:
            return run(a[1], a[2:])
        elif a[:1] == ["record"] and len(a) in (3, 5):
            record(a[1], a[2], a[4] if len(a) == 5 and a[3] == "--round" else None)
        elif a[:1] == ["marked"] and len(a) == 2:
            print(fingerprint(features().get(a[1], {})))
        elif a[:1] == ["unmarked"] and len(a) == 3:
            return unmarked(a[1], a[2])
        else:
            print(__doc__)
            return 2
    except Failure as e:
        print(f"look: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
