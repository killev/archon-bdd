#!/usr/bin/env python3
"""Gate 1: the form of the requirements, checked by script alone.

Every docs/requirements/<feature>.yaml but the question catalogues (*questions.yaml)
(format: <pack>/.shared/docs/requirements-format.md) must:
- in catalogue mode, answer every question of its catalogue (`catalogue:`, beside it;
  else docs/requirements/questions.yaml) (with `catalogue: none`, the questions the
  writer asked instead): from the brief (its exact words), by the product owner (words
  the owner gave, in the owner's log; or, with `owner_source: <log, relative to the
  feature file>`, in another log the owner or the architect answered: another
  feature's *.owner.md or docs/architecture/architecture.owner.md), or by the
  question's default, which only the owner can choose: for that question, for the
  questions asked so far ("rest: standard") or for all ("all: standard");
- split every answer into the promises it makes, each naming the examples (or the
  rules checked by review) that check it, so that every promise reaches a check and
  every example checks a promise: none lost, none invented;
- trace every sentence of its brief to a rule, an exclusion, an answer or a question;
- state each rule in EARS ("... the <system> shall ..."), with no vague and no
  implementation words outside quotes;
- give each browser-checked rule examples, given each boundary it names and one
  value inside, and one to three mutants, each breaking one of the rule's examples;
  give a rule checked by review (`verify: review`) its `how` and no examples or mutants;
- answer every question it put to the owner (the owner's log), never drop one;
- take every value a rule or an example's `then` promises (a number with a unit, a
  colour, quoted text, a short value in brackets) from the brief, the owner's words or
  a standard answer the owner accepted: no value the writer made up;
- leave no open question (those are for the owner).

What a rule means, and whether the answers are true, is for review.
Usage: requirements.py [docs/requirements/<feature>.yaml ...]   (run from the repository
       root; with no file, every feature)
Prints the problems, one per line; exits 1 when there is any, 2 when the only
thing left is questions for the owner.
"""
import glob
import os
import re
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy

import yaml

REQUIREMENTS = "docs/requirements"
CATALOG = f"{REQUIREMENTS}/questions.yaml"
LOG_HOMES = ("docs/requirements", "docs/architecture")  # where an owner_source log may be
CLASSES = ["boundary", "initial-state", "wrong-step", "ignored-input", "extra-input",
           "persistence", "layout", "style", "accessibility", "text", "health"]
BY = ["brief", "owner", "standard"]
EARS = re.compile(r"^(While .+?, )?(When .+?, |If .+?, then |Where .+?, )?the .*?\bshall\b", re.I)
VAGUE = r"\b(appropriate|appropriately|user-friendly|easy|easily|fast|quickly|quick|nice|" \
        r"properly|adequate|adequately|reasonable|reasonably|etc|and/or|approximately|as needed|" \
        r"if possible|as appropriate|intuitive|seamless|seamlessly|robust|efficient|efficiently)\b"
IMPLEMENTATION = r"\b(div|span|css|selector|dom|classname|localstorage|sessionstorage|react|vue|" \
                 r"onclick|event listener|queryselector|innerhtml|textcontent|api endpoint)\b"
DELEGATE = re.compile(r"^\s*[-*]?\s*(Q\d+|X\d+|rest|all)\s*:\s*standard\b", re.I | re.M)
# A question asked in an owner's log is a line that opens with a bold label made only of its id(s), as
# the workflows ask the writer to write them: "**Q9** text", "- **X7** text", "1. **Q4, Q5** text",
# "**Q4.** text". An id cited anywhere else ("the architect's Q22", a wrapped line starting "Q22 and",
# a bold lead "**Default (as Q22):**") is not asked: counting it made a question "dropped" that was
# never put to the owner (bdd-t20). A question written in another shape is not counted (known limit).
ASKED_LINE = re.compile(r"^[ \t]*(?:[-*+][ \t]+|\d+[.)][ \t]+)?\*\*[ \t]*"
                        r"((?:Q|X)\d+(?:[ \t]*(?:,|&|/|and)[ \t]*(?:Q|X)\d+)*)[ \t]*[.:]?[ \t]*\*\*", re.M)
ASKED_ID = re.compile(r"\b(Q\d+|X\d+)\b")


def asked_ids(block):
    """The ids of the question lines of an "### Asked" block."""
    return {i for label in ASKED_LINE.findall(block) for i in ASKED_ID.findall(label)}
MAX_MUTANTS = 3
UNIT = re.compile(r"[±]?\d+(?:\.\d+)?\s?(?:px|%|ms|s|em|rem|pt|deg)\b")


def values(text):
    """The concrete values a text promises: quoted text, colours, numbers with units,
    and short values in brackets (an aside of three words or more is prose)."""
    out = [next(g for g in m.groups() if g) for m in re.finditer(r'"([^"]+)"|“([^”]+)”|`([^`]+)`', text)]
    for m in re.finditer(r"\(([^()]*)\)", text):
        inner = m.group(1).strip()
        if re.fullmatch(r"\d+\s*,\s*\d+\s*,\s*\d+", inner):
            out.append(f"({inner})")
        elif not re.match(r"(as|e\.g\.|for example|see|from|like)\b", inner) and ".design/" not in inner:
            if len(inner.split()) >= 4 and not (UNIT.search(inner) or re.search(r"[\"“`]", inner)):
                continue
            out += [x.strip() for x in re.split(r"[;,]", inner) if x.strip() and (re.search(r"\d", x) or len(x.split()) < 3)]
    return out + UNIT.findall(text)


def vnorm(s):
    s = str(s).lower().replace("\u2212", "-").replace("\u2013", "-").replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", s).strip()


def features():
    """The feature files: every docs/requirements/*.yaml but the questions."""
    return sorted(f for f in glob.glob(f"{REQUIREMENTS}/*.yaml")
                  if os.path.normpath(f) != os.path.normpath(CATALOG) and not f.endswith("questions.yaml"))


def unquoted(text):
    """The text with quoted parts removed: quotes may name anything."""
    text = re.sub(r'"[^"]*"|“[^”]*”|`[^`]*`', " ", text)
    return re.sub(r"(?<!\w)'[^']*'(?!\w)", " ", text)


def units(brief):
    """The brief's sentences, list items and table rows; headings, blank lines and
    code fences left out."""
    out, para = [], []
    def flush():
        if para:
            text = " ".join(para)
            out.extend(s for s in re.split(r"(?<=[.!?;])\s+", text) if s)
            para.clear()
    for line in brief.splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "```", "---")) or re.fullmatch(r"\|?[\s:|-]+\|?", s):
            flush(); continue
        if re.match(r"^([-*+]|\d+[.)])\s|^\|", s):
            flush()
        para.append(re.sub(r"^([-*+]|\d+[.)])\s+", "", s))
    flush()
    return [u for u in out if len(re.sub(r"\W", "", u)) >= 3]


def norm(s):
    return re.sub(r"\s+", " ", str(s).replace("**", "").replace("`", "")).strip().lower()


def owner_rounds(log):
    """The owner's log as rounds: (question ids asked, the owner's answer)."""
    rounds = []
    for part in re.split(r"^## Round \d+\s*$", log, flags=re.M)[1:]:
        asked, _, answered = part.partition("### Answered")
        rounds.append((asked_ids(asked), answered))
    return rounds


def answered_text(path):
    """What was answered in a log: the text under each round's "### Answered"."""
    return "\n".join(answer for _, answer in owner_rounds(open(path).read()))


def other_log(here, source):
    """The log an `owner_source` names, relative to the feature file's folder: its path,
    or None and why it may not be quoted."""
    path = os.path.relpath(os.path.normpath(os.path.join(here, str(source))))
    if not path.endswith(".owner.md"):
        return None, "is not an owner's log (*.owner.md)"
    if os.path.dirname(path) not in [os.path.normpath(h) for h in LOG_HOMES]:
        return None, f"is not in {' or '.join(h + '/' for h in LOG_HOMES)}"
    if not os.path.isfile(path):
        return None, "is not there"
    return path, None


def check(path, catalog, seen, problems, questions):
    p = lambda msg: problems.append(f"{path}: {msg}")
    try:
        doc = yaml.safe_load(open(path)) or {}
    except yaml.YAMLError as e:
        return p(f"not YAML: {e}")
    for key in ("feature", "brief", "rules", "answers"):
        if key not in doc:
            p(f"missing top-level key '{key}'")
    if problems:
        return
    here = os.path.dirname(path)
    brief_path = os.path.join(here, str(doc["brief"]))
    brief = open(brief_path).read() if os.path.isfile(brief_path) else None
    if brief is None:
        p(f"brief file {doc['brief']} not found next to it")
    if doc.get("owner_log") and doc["owner_log"] != f"{doc['feature']}.owner.md":
        p(f"owner_log must be {doc['feature']}.owner.md, the log the requirements workflow writes")
    log_path = os.path.join(here, f"{doc['feature']}.owner.md")
    rounds = owner_rounds(open(log_path).read()) if os.path.isfile(log_path) else []
    said = "\n".join(answer for _, answer in rounds)  # only the owner's own words
    delegated, asked_so_far = set(), set()
    for asked, answer in rounds:
        asked_so_far |= asked
        for m in DELEGATE.finditer(answer):
            who = m.group(1).upper()
            delegated |= {"ALL"} if who == "ALL" else set(asked_so_far) if who == "REST" else {who}
    in_brief = lambda q: brief is not None and bool(norm(q)) and norm(q) in norm(brief)

    open_mode = doc.get("catalogue") == "none"
    if open_mode:
        catalog = {}
    elif doc.get("catalogue"):  # the questions made for this feature, beside it
        cpath = os.path.join(here, str(doc["catalogue"]))
        if not os.path.isfile(cpath):
            return p(f"catalogue {doc['catalogue']} not found next to it")
        catalog = {str(q["id"]): q for q in yaml.safe_load(open(cpath)) or []}
    rules = doc.get("rules") or []
    ids, checks = set(), {}  # rule ids; what a promise may name: example id or review rule id -> rule id
    for r in rules:
        rid = str(r.get("id", ""))
        where = f"rule {rid or '?'}"
        if not re.fullmatch(r"R\d+", rid):
            p(f"{where}: id must be R<number>")
        if rid in ids or rid in seen:
            p(f"{where}: id used twice" + (f" (also in {seen[rid]})" if rid in seen else ""))
        seen.setdefault(rid, path)
        ids.add(rid)
        text = str(r.get("rule", ""))
        if not EARS.match(text):
            p(f"{where}: not EARS (\"[While …, ][When …, |If …, then |Where …, ]the … shall …\"): {text!r}")
        for m in re.finditer(VAGUE, unquoted(text), re.I):
            p(f"{where}: vague word '{m.group(0)}' in the rule")
        for m in re.finditer(IMPLEMENTATION, unquoted(text), re.I):
            p(f"{where}: implementation word '{m.group(0)}' in the rule")
        for q in r.get("source") or []:
            if not in_brief(q):
                p(f"{where}: source quote not found in the brief: {norm(q)[:80]!r}")
        if r.get("verify") == "review":
            if not str(r.get("how", "")).strip():
                p(f"{where}: verify: review needs 'how' it is checked")
            for part in ("examples", "mutants"):
                if r.get(part):
                    p(f"{where}: verify: review has no {part}: a browser-checked promise is a rule of its own")
            checks[rid] = rid
            continue
        exs = r.get("examples") or []
        if not exs:
            p(f"{where}: no examples")
        own = set()
        for e in exs:
            eid = str(e.get("id", ""))
            if not re.fullmatch(rf"{rid}\.[a-z0-9]+", eid):
                p(f"{where}: example id {eid!r} must be {rid}.<letter or digit>")
            if eid in own:
                p(f"{where}: example id {eid} used twice")
            own.add(eid)
            for k in ("given", "when", "then"):
                if not str(e.get(k, "")).strip():
                    p(f"{where}: example {eid} has no '{k}'")
            if "on_reference" in e and not isinstance(e["on_reference"], bool):
                p(f"{where}: example {eid} on_reference must be true or false")
            checks[eid] = rid
        bounds = r.get("boundaries") or []
        toks = [re.compile(rf"(?<![\w.])(?<!\d,){re.escape(str(x))}(?![\w.]|,\d)") for x in bounds]
        for x, tok in zip(bounds, toks):
            if not any(tok.search(str(e.get("given", ""))) for e in exs):
                p(f"{where}: no example is given the boundary {x!r} (it must be in an example's 'given')")
        if bounds and all(any(tok.search(str(e.get("given", ""))) for tok in toks) for e in exs):
            p(f"{where}: no example inside the range: every example is given a boundary")
        muts = r.get("mutants") or []
        if not muts:
            p(f"{where}: no mutants")
        if len(muts) > MAX_MUTANTS:
            p(f"{where}: {len(muts)} mutants, at most {MAX_MUTANTS}")
        for m in muts:
            mid = str(m.get("id", ""))
            if not re.fullmatch(rf"{rid}\.m\d+", mid):
                p(f"{where}: mutant id {mid!r} must be {rid}.m<number>")
            if m.get("breaks") not in own:
                p(f"{where}: mutant {mid} breaks {m.get('breaks')!r}, not one of this rule's examples")
            if m.get("class") not in CLASSES:
                p(f"{where}: mutant {mid} class {m.get('class')!r} not one of {', '.join(CLASSES)}")
            if not str(m.get("sees", "")).strip():
                p(f"{where}: mutant {mid} does not say what a visitor sees")
            if not re.search(r"<(script|style)[\s>]", str(m.get("inject", ""))):
                p(f"{where}: mutant {mid} has no <script> or <style> to inject")
            if not str(m.get("route", "/")).startswith("/"):
                p(f"{where}: mutant {mid} route {m.get('route')!r} must be a path starting with /")

    # Every question answered, by someone allowed to answer it.
    answered, cited, promised = set(), set(), set()
    elsewhere = []  # the answered text of the other logs this file quotes (owner_source)
    for a in doc.get("answers") or []:
        q = str(a.get("q", ""))
        where = f"answer to {q or '?'}"
        if open_mode and not re.fullmatch(r"[QX]\d+", q):
            p(f"{where}: a question id is Q<n> or X<n>")
        elif not open_mode and q not in catalog and not re.fullmatch(r"X\d+", q):
            p(f"{where}: not a question of {doc.get('catalogue') or CATALOG} (nor an extra X<n>)")
        if a.get("owner_source") and a.get("by") != "owner":
            p(f"{where}: owner_source goes only with by: owner")
        if not str(a.get("answer", "")).strip():
            p(f"{where}: no answer")
        by = a.get("by")
        if by not in BY:
            p(f"{where}: by must be one of {', '.join(BY)}")
        elif by == "brief":
            if not in_brief(a.get("quote", "")):
                p(f"{where}: by: brief needs a quote of the brief's exact words")
        elif by == "owner" and a.get("owner_source"):  # an answer given in another log
            src, why = other_log(here, a["owner_source"])
            if src is None:
                p(f"{where}: owner_source {a['owner_source']} {why}")
            else:
                given = answered_text(src)
                elsewhere.append(given)
                if not str(a.get("owner", "")).strip() or norm(a["owner"]) not in norm(given):
                    p(f"{where}: by: owner needs the owner's words as they stand in an answer of {a['owner_source']}")
        elif by == "owner":
            if not str(a.get("owner", "")).strip() or norm(a["owner"]) not in norm(said):
                p(f"{where}: by: owner needs the owner's words as they stand in an answer of {doc['feature']}.owner.md")
        elif by == "standard" and open_mode:
            if not str(a.get("standard", "")).strip():
                p(f"{where}: by: standard needs the public standard it follows, named")
        elif by == "standard":
            default = (catalog.get(q) or {}).get("default")
            if not default:
                p(f"{where}: by: standard, but {q} has no default: only the brief or the owner answers it")
            elif norm(a.get("answer", "")) != norm(default):
                p(f"{where}: by: standard must give {q}'s default word for word: {default!r}")
            if not ({q.upper(), "ALL"} & delegated):
                p(f"{where}: by: standard, but the owner has not left {q} to its default "
                  f"('{q}: standard', 'rest: standard' after it was asked, or 'all: standard')")
        for rid in a.get("rules") or []:
            if rid not in ids:
                p(f"{where}: names {rid}, no such rule")
            cited.add(rid)
        promises = a.get("promises") or []
        if not promises and not str(a.get("no_rule", "")).strip():
            p(f"{where}: makes no promises, and no 'no_rule' says why none is needed")
        for i, pr in enumerate(promises, 1):
            if not str(pr.get("says", "")).strip():
                p(f"{where}: promise {i} does not say what it promises")
            named = pr.get("examples") or []
            if not named:
                p(f"{where}: promise {i} ({str(pr.get('says', ''))[:60]!r}) names no example or review rule that checks it")
            for x in named:
                if x not in checks:
                    p(f"{where}: promise {i} names {x}, no such example or rule checked by review")
                else:
                    cited.add(checks[x]); promised.add(x)
        answered.add(q)
    pending = {str(x.get("q", "")) for x in doc.get("questions") or []}
    for q in catalog:
        if q not in answered and q not in pending:
            p(f"{q} is neither answered nor asked: {catalog[q]['ask'][:90]}")
    for q in sorted(asked_so_far - answered - pending):
        p(f"{q} was put to the owner and is neither answered nor still asked: a question is never dropped")
    if open_mode and not answered and not pending:
        p("no question answered and none asked: with catalogue: none, the writer finds the questions")

    # Every value promised comes from somewhere the owner stands behind: the brief,
    # the owner's words (in this feature's log or another it quotes), an accepted
    # standard answer, or what was found in the source the work copies (parts.md,
    # each fact with where it was found).
    parts_path = os.path.join(here, f"{doc['feature']}.parts.md")
    parts = open(parts_path).read() if os.path.isfile(parts_path) else ""
    if re.search(r"https?://\S*(github|gitlab|bitbucket)\S*|\.git\b", parts) and not re.search(r"\b[0-9a-f]{7,40}\b", parts):
        p(f"{doc['feature']}.parts.md names a source repository but not the revision it was read at (a commit id)")
    rules_path = os.path.join(here, "plan", "rules.md")  # the product's rules, approved with the feature list
    product_rules = open(rules_path).read() if os.path.isfile(rules_path) else ""
    known = vnorm("\n".join([brief or "", said, parts, product_rules] + elsewhere + [str(q.get("default") or "") for q in catalog.values()]
                             + [str(a.get("answer", "")) for a in doc.get("answers") or [] if a.get("by") == "standard"]))
    known += " " + " ".join(f"{w} px {h} px" for w, h in re.findall(r"(\d+)x(\d+)", known))
    for r in rules:
        texts = [("rule", str(r.get("rule", "")))] + [(e.get("id"), str(e.get("then", ""))) for e in r.get("examples") or []]
        for where, t in texts:
            for v in values(t):
                if vnorm(v) not in known:
                    p(f"rule {r.get('id')} {where}: {v!r} comes from no brief, owner's answer or accepted standard")
            if where != "rule":
                for m in re.finditer(IMPLEMENTATION, unquoted(t), re.I):
                    p(f"rule {r.get('id')} {where}: implementation word '{m.group(0)}' in the example")
    for r in rules:
        if r.get("id") not in cited:
            p(f"rule {r.get('id')}: no answer names it, so nothing authorises what it promises")
    for x in sorted(set(checks) - promised):
        p(f"{x}: no promise of any answer names it, so it checks what nobody promised")
    if doc.get("status", "active") not in ("active", "deferred"):
        p("status must be active (being built) or deferred (gathered, built later)")
    b = doc.get("budget")
    if b is not None and not (isinstance(b, dict) and all(isinstance(b.get(k, 1), (int, float)) for k in ("suite_seconds", "test_seconds"))):
        p("budget must be {suite_seconds: <n>, test_seconds: <n>}")

    for ref in sorted(set(re.findall(rf"{re.escape(str(doc['feature']))}\.design/[\w./-]*\w", open(path).read()))):
        if not os.path.exists(os.path.join(here, ref)):
            p(f"names {ref}, which is not in {REQUIREMENTS}/")
    if brief is not None:
        quotes = [norm(q) for r in rules for q in (r.get("source") or [])]
        quotes += [norm(a.get("quote", "")) for a in doc.get("answers") or [] if a.get("by") == "brief"]
        quotes += [norm(x.get("quote", "")) for x in (doc.get("excluded") or []) + (doc.get("questions") or [])]
        for x in doc.get("excluded") or []:
            if not in_brief(x.get("quote", "")):
                p(f"excluded quote not found in the brief: {norm(x.get('quote', ''))[:80]!r}")
        for u in (norm(u) for u in units(brief)):
            if not any(q and len(q) >= min(12, len(u)) and (q in u or u in q) for q in quotes):
                p(f"brief text traced to no rule, answer, exclusion or question: {u[:100]!r}")
    for x in doc.get("questions") or []:
        questions.append(f"{path}: question for the owner: {x.get('q', '?')}: {x.get('ask', x)}")


# Where an installed pack sits inside one run (Archon's capture of the run's source), or in an
# install: a path only that run or that machine has. Docs name the pack's files as
# `bdd pack: .shared/...` instead.
RUN_LOCAL = re.compile(r"/installed/[A-Za-z0-9_.-]+\.bdd\b|/plugins/packs/[^\s`'\"]*")


def run_local_paths(problems):
    """No file under docs/ names the bdd pack by a path of one run or one install."""
    for top in ("docs/requirements", "docs/architecture"):
        for d, _, names in os.walk(top):
            for name in names:
                path = os.path.join(d, name)
                try:
                    text = open(path, encoding="utf-8").read()
                except (UnicodeDecodeError, OSError):
                    continue
                for n, line in enumerate(text.splitlines(), 1):
                    if RUN_LOCAL.search(line):
                        problems.append(f"{path}:{n}: names the bdd pack by a path of one run; "
                                        "write `bdd pack: .shared/...` instead")


def main():
    catalog = {str(q["id"]): q for q in yaml.safe_load(open(CATALOG))} if os.path.isfile(CATALOG) else {}
    files = sys.argv[1:] or features()
    if not files:
        print(f"no {REQUIREMENTS}/<feature>.yaml"); return 1
    problems, questions, seen = [], [], {}
    for f in files:
        check(f, catalog, seen, problems, questions)
    run_local_paths(problems)
    for line in problems + questions:
        print(line)
    if problems:
        return 1
    if questions:
        return 2
    print(f"requirements: {len(files)} file(s) pass the form check")
    return 0


if __name__ == "__main__":
    sys.exit(main())
