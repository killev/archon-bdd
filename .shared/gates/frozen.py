#!/usr/bin/env python3
"""The frozen set: what a sprint's tests and code may not change unnoticed, by hash.

The frozen set is every file under docs/requirements/ and docs/architecture/, and the named
files: the lint configuration files docs/architecture/code.yaml names (lint.config), the files
docs/architecture/app.yaml (version 2) names (its Compose file, the script each lifecycle
command and each deploy command runs, every file those scripts source, its `helpers`, the deploy
section's `files`), and, when they are there, .alint.yml, docs/pack/foundation.json and
docs/pack/deploy.json (an older product's record, written by the pack before rc.20 and read by
nobody since; once recorded, a later absence is a change). A sealed file stays sealed: every path
the record on disk holds outside the two trees, .alint.yml and docs/pack/ (`held`) stays in the
set while its file is there, also once app.yaml or code.yaml no longer names it; a file of it that
is gone is `removed`, refused unless allowed (an `unseal` entry), and leaves the record at the
next `record`. The tests are not in it: the code may correct a
wrong test, and `tests.py history` holds every change to tests/ after the code started to a
reason in tests/changes.md (<pack>/.shared/docs/tests-format.md); a change to a frozen file after
the code started needs its `requirements:` line there too.

Every file of the set is a regular file reached without a link: a link (a file, or a folder on
the way) is refused, never hashed as its target or its text. A named file that is not there is
refused too, unless it is named after --allow, or is unsealed (below).

The unsealed set: what a foundation writes after its architecture and before its seal (the
bdd-foundation-ship step `seal`): the lint configuration files code.yaml names (the architecture
names them and writes none) and the files app.yaml names (the Compose file, the lifecycle and
deploy scripts and what they source, the helpers, the deploy files). `record --unsealed` leaves them out of the record (the architecture's commit);
`check --unsealed` lets one that the record does not hold be added or changed, and holds every
recorded one as it was. `check --committed` also requires docs/pack/frozen.json to be the one
committed at HEAD (validate.sh foundation: the author's own uncommitted record counts for nothing). After the seal (a plain `record`) every one is recorded, so `check
--unsealed` is as strict as `check`.

  frozen.py record [--unsealed] [--allow <path>...]   write docs/pack/frozen.json: {path: sha256} of every file
                                         of the frozen set; refused (nothing written) while a
                                         named file is missing (but an allowed one, left out)
                                         or any file of the set is a link
  frozen.py check [--unsealed] [--committed] [--allow <path>...]    compare the frozen set with docs/pack/frozen.json and
                                         print every path added, removed or changed; a path
                                         named after --allow may differ (a clarification on
                                         record, the deploy files before the seal); a path
                                         ending in / allows everything below it
  frozen.py paths                        the named files (JSON list), for the history's order
  frozen.py held [--at <commit>]         the sealed paths the record holds (JSON list): of the
                                         record on disk, or of the one committed at <commit>
                                         (none when it holds no record)
  frozen.py unsealed                     the unsealed set (JSON list)
  frozen.py deploy-files                 app.yaml's deploy.files (JSON list)
  frozen.py deploy-target                `true` when app.yaml (version 2) has a deploy block, its
                                         files empty or not; `false` otherwise (JSON)
  frozen.py lint-value command|install|config   a value of code.yaml's lint block, as JSON
  frozen.py lint-none                    `yes` when code.yaml says `lint: none` (the product has no
                                         linter: base question C1), `no` otherwise

Usage: run from the repository root. Prints one line per path that differs; exits 1
when one that is not allowed does (or nothing is recorded yet), 0 otherwise.
"""
import hashlib
import json
import os
import sys

sys.dont_write_bytecode = True  # no cache folder beside the gates: the pack is a frozen copy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import yaml  # noqa: E402

import appform  # noqa: E402
import run  # noqa: E402

PACK = "docs/pack"  # the pack's own records, written only by its scripts
RECORD = f"{PACK}/frozen.json"
TREES = ("docs/requirements", "docs/architecture")
CODE_YAML = "docs/architecture/code.yaml"
APP_YAML = "docs/architecture/app.yaml"
WHEN_THERE = (f"{PACK}/foundation.json", f"{PACK}/deploy.json")


def _yaml(path):
    try:
        doc = yaml.safe_load(open(path)) if os.path.isfile(path) else {}
    except (OSError, yaml.YAMLError):
        return {}
    return doc if isinstance(doc, dict) else {}


def lint_config(root="."):
    """The lint configuration files docs/architecture/code.yaml names."""
    lint = _yaml(os.path.join(root, CODE_YAML)).get("lint")
    files = lint.get("config") if isinstance(lint, dict) else None
    return [str(f) for f in files] if isinstance(files, list) else []


def clean(path):
    return os.path.normpath(path).replace(os.sep, "/")


def app_paths(root=".", problems=None):
    """The files app.yaml version 2 names, with every file their scripts source (the lifecycle
    scripts' and the deploy scripts')."""
    doc = _yaml(os.path.join(root, APP_YAML))
    if appform.version(doc) != 2:
        return []
    out = appform.paths_v2(doc)
    app = doc.get("app") or {}
    cwd = os.path.join(root, app.get("cwd", ".") if isinstance(app.get("cwd", "."), str) else ".")
    scripts = []
    for key in appform.COMMANDS:
        cmd = app.get(key)
        if isinstance(cmd, list) and cmd and all(isinstance(a, str) and a for a in cmd):
            scripts.append((f"app.{key}", cwd, appform._script(cmd)))
    # The deploy commands run from the repository's root.
    scripts += [(f"deploy.{k}", root, s) for k, s in appform.deploy_scripts(doc).items()]
    for key, cwd, script in scripts:
        full = os.path.join(cwd, script) if script else None
        if not full or not os.path.isfile(full) or os.path.islink(full):
            continue
        try:
            lexical = []
            for rel, _, _ in run.sourced(full, cwd, root, lexical):
                out.append(rel)
            # the path the script names too: a link on it is refused below, never followed
            real_root = os.path.realpath(root)
            for lx in lexical:
                rel = os.path.relpath(lx, os.path.abspath(root))
                if rel.split(os.sep)[0] == "..":
                    rel = os.path.relpath(lx, real_root)
                out.append(rel)
        except run.Refused as e:
            if problems is not None:
                problems.append(f"{key}: {e}")
    seen, res = set(), []
    for p in out:
        c = clean(p)
        if c not in seen:
            seen.add(c)
            res.append(c)
    return res


def deploy_paths(root="."):
    """The files app.yaml's deploy section names (the deploy files)."""
    doc = _yaml(os.path.join(root, APP_YAML))
    return appform.deploy_files(doc) if appform.version(doc) == 2 else []


def unsealed(root="."):
    """What a foundation writes between its architecture and its seal: the lint configuration
    code.yaml names and every file app.yaml names."""
    out = [clean(p) for p in [*lint_config(root), *app_paths(root), *deploy_paths(root)]]
    return list(dict.fromkeys(out))


def named(root=".", problems=None):
    """(required, when_there): the named files of the frozen set. A name that is not a path inside
    the repository (absolute, or with '..') is a problem, never read."""
    required = []
    for p in [*lint_config(root), *app_paths(root, problems), *deploy_paths(root)]:
        if os.path.isabs(p) or ".." in p.replace(os.sep, "/").split("/") or not p.strip():
            if problems is not None:
                problems.append(f"{p}: a named file must be a path inside the repository (relative, no '..')")
            continue
        required.append(clean(p))
    return list(dict.fromkeys(required)), [".alint.yml", *WHEN_THERE]


def extra_paths(root="."):
    """Every named file (required or recorded when there), for the history's order (tests.py kind)."""
    req, there = named(root)
    return {*req, *there}


def _link_on_way(path):
    """The first link on the way to `path` (relative to the repository root), or None."""
    parts = clean(path).split("/")
    for i in range(1, len(parts) + 1):
        p = "/".join(parts[:i])
        if os.path.islink(p):
            return p
    return None


def digest(path):
    h = hashlib.sha256()
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 16), b""):
            h.update(chunk)
    return h.hexdigest()


def allowed(path, allow):
    return path in allow or any(a.endswith("/") and path.startswith(a) for a in allow)


def held(record):
    """The paths a record ({path: sha256}) holds outside the two trees, .alint.yml (the
    architecture's own) and docs/pack/ (the pack's records): the sealed files it recorded. Only a
    path inside the repository (relative, no '..') counts."""
    out = []
    for p in record if isinstance(record, dict) else ():
        if not isinstance(p, str) or not p.strip() or os.path.isabs(p) or ".." in p.split("/"):
            continue
        c = clean(p)
        if c == ".alint.yml" or c.startswith(f"{PACK}/") or any(c.startswith(f"{t}/") for t in TREES):
            continue
        out.append(c)
    return sorted(set(out))


def recorded(at=None):
    """The record on disk, or the one committed at `at`: {path: sha256}; {} when there is none or
    it is no JSON object."""
    try:
        if at is None:
            if not os.path.isfile(RECORD) or os.path.islink(RECORD):
                return {}
            doc = json.load(open(RECORD))
        else:
            import subprocess
            p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "show", f"{at}:{RECORD}"],
                               capture_output=True, timeout=60)
            if p.returncode:
                return {}
            doc = json.loads(p.stdout)
    except (OSError, ValueError):
        return {}
    return doc if isinstance(doc, dict) else {}


def frozen_set(allow=(), skip=()):
    """({path: sha256} of every file of the frozen set as it is on disk now, problems). A path in
    `skip` (the unsealed set, for `record --unsealed`) is left out, whether it is there or not. A
    sealed path the record on disk holds is in the set while its file is there (`held`)."""
    problems, paths = [], set()
    for top in TREES:
        if os.path.islink(top):
            problems.append(f"{top} is a link: the frozen set holds no link")
            continue
        for here, dirs, files in os.walk(top):
            for d in list(dirs):
                if os.path.islink(os.path.join(here, d)):
                    problems.append(f"{clean(os.path.join(here, d))} is a link: the frozen set holds no link")
                    dirs.remove(d)
            paths.update(os.path.join(here, f) for f in files)
    req, there = named(".", problems)
    for p in req:
        if os.path.lexists(p):
            paths.add(p)
        elif not allowed(p, allow) and p not in skip:
            problems.append(f"missing {p}: the frozen set names it")
    paths.update(p for p in there if os.path.lexists(p))
    paths.update(p for p in held(recorded()) if os.path.lexists(p))
    out = {}
    for p in sorted(clean(x) for x in paths):
        if p in skip:
            continue
        link = _link_on_way(p)
        if link:
            problems.append(f"{p} is reached through a link ({link}): the frozen set holds no link")
            continue
        if not os.path.isfile(p):
            problems.append(f"{p} is not a regular file")
            continue
        out[p] = digest(p)
    return out, problems


def write_record(now):
    """docs/pack/frozen.json, replaced whole: written beside it under a new name, opened without
    following a link in a docs/ and a docs/pack/ that are no links (each made when it is missing),
    then renamed over it (a link there is replaced, never followed)."""
    for folder in ("docs", PACK):
        if not os.path.lexists(folder):
            os.mkdir(folder)
        if os.path.islink(folder) or not os.path.isdir(folder):
            raise SystemExit(f"frozen: {folder}/ is a link or not a folder: nothing recorded")
    if os.path.lexists(RECORD) and (os.path.islink(RECORD) or not os.path.isfile(RECORD)):
        raise SystemExit(f"frozen: {RECORD} is a link or not a regular file: nothing recorded")
    top = os.open("docs", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        dfd = os.open(os.path.basename(PACK), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=top)
    finally:
        os.close(top)
    try:
        tmp = f".frozen.json.{os.getpid()}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644, dir_fd=dfd)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(now, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, os.path.basename(RECORD), src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        os.close(dfd)


FLAGS = ("--unsealed", "--committed")


def _allow_args(args):
    """({flag given}, the paths after --allow)."""
    flags = set()
    while args and args[0] in FLAGS:
        flags.add(args[0])
        args = args[1:]
    if args and args[0] != "--allow":
        raise ValueError
    return flags, {clean(a) + ("/" if a.endswith("/") else "") for a in args[1:]}


def main():
    args = sys.argv[1:]
    try:
        if len(args) == 2 and args[0] == "lint-value" and args[1] in ("command", "install", "config"):
            # A value of code.yaml's lint block as JSON (or nothing), for validate.sh and bdd-sprint-ship:
            # read here, by the pack's own script, never by a `python3 -c` started in the checkout
            # (which would import a module the checkout holds before the pack's).
            lint = _yaml(CODE_YAML).get("lint")
            v = lint.get(args[1]) if isinstance(lint, dict) else None
            print(json.dumps(v) if isinstance(v, (str, list)) and v else "")
            return 0
        if args == ["lint-none"]:
            print("yes" if _yaml(CODE_YAML).get("lint") == "none" else "no")
            return 0
        if args == ["paths"]:
            print(json.dumps(sorted(extra_paths())))
            return 0
        if args == ["unsealed"]:
            print(json.dumps(unsealed()))
            return 0
        if args[:1] == ["held"]:
            if not (len(args) == 1 or (len(args) == 3 and args[1] == "--at" and args[2] and not args[2].startswith("-"))):
                raise ValueError
            print(json.dumps(held(recorded(args[2] if len(args) == 3 else None))))
            return 0
        if args == ["deploy-files"]:
            print(json.dumps(deploy_paths()))
            return 0
        if args == ["deploy-target"]:
            print(json.dumps(appform.deploy_target(_yaml(APP_YAML))))
            return 0
        if args[:1] == ["record"]:
            flags, allow = _allow_args(args[1:])
            now, problems = frozen_set(allow, skip=set(unsealed()) if "--unsealed" in flags else ())
            # Callers are bash steps whose stdout is a JSON result: say everything on stderr.
            if problems:
                for line in problems:
                    print(line, file=sys.stderr)
                print(f"frozen: nothing recorded: {len(problems)} problem(s)", file=sys.stderr)
                return 1
            write_record(now)
            print(f"frozen: recorded {len(now)} files in {RECORD}", file=sys.stderr)
            return 0
        if args[:1] != ["check"]:
            raise ValueError
        flags, allow = _allow_args(args[1:])
        loose = "--unsealed" in flags
    except ValueError:
        print(__doc__)
        return 2
    if not os.path.isfile(RECORD):
        print(f"nothing recorded: {RECORD} is not there (frozen.py record)")
        return 1
    try:
        old = json.load(open(RECORD))
    except ValueError as e:
        print(f"{RECORD} is not JSON: {e}")
        return 1
    if "--committed" in flags:
        # The record is the committed one: a record rewritten in the working tree (by the code it
        # holds to account) would let a changed file through with its new hash.
        import subprocess
        p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "show", f"HEAD:{RECORD}"], capture_output=True, timeout=60)
        if p.returncode or p.stdout != open(RECORD, "rb").read():
            print(f"{RECORD} differs from the committed record (or none is committed): the record is written only by the pack's commit nodes")
            return 1
    free = {p for p in unsealed() if p not in old} if loose else set()
    now, problems = frozen_set(allow, skip=free)
    let = [f"unsealed {p}" for p in sorted(free) if os.path.lexists(p)]
    for p in sorted(set(old) | set(now)):
        what = "added" if p not in old else "removed" if p not in now else "changed" if old[p] != now[p] else None
        if what:
            (let if allowed(p, allow) else problems).append(f"{what} {p}")
    for line in let:
        print(f"{line} (allowed)")
    for line in problems:
        print(line)
    if problems:
        print(f"frozen: {len(problems)} path(s) of the frozen set differ from {RECORD}")
        return 1
    print(f"frozen: {len(let)} allowed path(s) differ, every other file as recorded" if let
          else f"frozen: {len(now)} files as recorded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
