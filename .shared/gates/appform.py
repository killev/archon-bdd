#!/usr/bin/env python3
"""The form of docs/architecture/app.yaml version 2 (format: <pack>/.shared/docs/architecture-format.md):
how the gates build, start, probe, reset and stop the app, and the optional deploy target.

Version 1 (no `version`, or `version: 1`) is the older form, still read for older products
(architecture.py checks it). A new foundation writes version 2, where every command is a list of
words. `complete` (launch.py form, for a foundation) also requires everything the launch check
runs: services with a Compose file and the web service, build, start, stop, reset, dirty,
fingerprint, ready, revision and at least one probe.

The deploy target, when there is one, is the product's own: the commands (`provision` and
`deploy`, and `promote` when the environment has a permanent address apart from each
deployment's; each a script in the repository), the names of the credential's variables (none
when it needs none), the scheme and the host every address the commands print must have
(`address`: required in a foundation's form; absent, in a product sealed before rc.24, it reads as
rc.23 did), and what the pack checks (`seed`, `probes`, `files`, which may be empty). The deploy
block of rc.19 and before (`provider`, `project`, `resources`, `secret_names`, `build`) is not
read any more.

`deploy.address` is {scheme, host}, `host` one host or a list of them; or, with `promote`,
{scheme, permanent, deployments}: the hosts of the permanent address (`provision`, `promote`) and
of each deployment's (`deploy`) apart, each one host or a list. An address is checked against the
declaration by `urlsplit`'s `scheme` and `hostname`, which are lower-cased (an IPv6 host without
its brackets), against the declared scheme and host lower-cased; never by the printed text. A
declared host with a leading dot is a suffix.

`app.timeouts` and `deploy.timeouts` give a command its own limit in seconds ({<command>:
<seconds>}), at most the pack's ceiling (settings.yaml `launch`, `deploy`), which is used when
none is given (`limit`).

As a module: version, problems_v2, paths_v2, deploy_files, deploy_scripts, path_problem,
address_problem, address_taken, address_form, ceiling, limit.
"""
import ipaddress
import os
import re
import sys
import urllib.parse

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run  # noqa: E402

APP_YAML = "docs/architecture/app.yaml"
COMMANDS = ("build", "start", "stop", "reset", "dirty", "fingerprint")
APP_KEYS = {"cwd", "compose", "services", "web", "ready", "revision", "probes", "helpers", "timeouts", *COMMANDS}
DEPLOY_COMMANDS = ("provision", "deploy", "promote")
DEPLOY_REQUIRED = ("provision", "deploy")  # `promote` only when there is a permanent address apart
DEPLOY_KEYS = {"credentials", "address", *DEPLOY_COMMANDS, "seed", "probes", "files", "timeouts"}
OLD_DEPLOY_KEYS = {"provider", "project", "resources", "secret_names", "build"}
# Names the runner or the gates set themselves: never a credential's (run.py's placeholders
# $PORT and $NAME, and what the lifecycle commands are given beside them).
RUNNER_NAMES = {"PORT", "NAME", "COMPOSE_PROJECT_NAME", "COMPOSE_FILE"}
_SERVICE = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
_SECRET_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")
# A declared host: a name or an IPv4 address (a leading dot makes it a suffix); an IPv6 address is
# read by `ipaddress` (address_problem).
_HOST = re.compile(r"^\.?[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?$")
SCHEMES = ("http", "https")
LOOPBACK = ("127.0.0.1", "localhost")  # rc.23's `launch.py remote` took plain http on these
ADDRESS_FORM = ("deploy.address must be {scheme: http|https, host: <a host, or a suffix that starts with a dot, "
                "or a list of them>}, or, with `promote`, {scheme: http|https, permanent: <the permanent address's "
                "host or hosts>, deployments: <each deployment's host or hosts>}")
# Which hosts of an address declared apart a command's address must have.
APART = {"provision": "permanent", "promote": "permanent", "deploy": "deployments"}
_SETTINGS = {}


def _settings():
    if not _SETTINGS:
        import yaml
        _SETTINGS.update(yaml.safe_load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "settings.yaml"))) or {})
    return _SETTINGS


def ceiling(block, key):
    """The pack's limit in seconds for a command (`block` app or deploy): settings.yaml's."""
    s = _settings()
    if block == "deploy":
        return int((s.get("deploy") or {}).get(f"{key}_seconds", 600))
    launch = s.get("launch") or {}
    return int(launch.get("build_seconds", 1800)) if key == "build" else int(launch.get("command_seconds", 600))


def limit(entry, key, top):
    """The limit a command runs under: its own (`entry`'s `timeouts`, app.yaml's app or deploy
    block) when it is seconds from 1 to `top`, the pack's ceiling; `top` otherwise."""
    t = entry.get("timeouts") if isinstance(entry, dict) else None
    t = t.get(key) if isinstance(t, dict) else None
    return t if isinstance(t, int) and not isinstance(t, bool) and 1 <= t <= top else top


def _timeouts_problems(block, entry, keys, out):
    if "timeouts" not in entry:
        return
    t = entry["timeouts"]
    if not isinstance(t, dict) or not t:
        out.append(f"{block}.timeouts must be {{<command>: <seconds>}}: a command's own limit, at most the pack's")
        return
    for key, v in t.items():
        if key not in keys:
            out.append(f"{block}.timeouts names {key}, which is none of its commands ({', '.join(keys)})")
            continue
        top = ceiling(block, key)
        if not (isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= top):
            out.append(f"{block}.timeouts: {key} must be seconds, 1 to {top}")


def version(doc):
    """1 or 2, or None when the value is neither."""
    v = doc.get("version", 1) if isinstance(doc, dict) else None
    return v if v in (1, 2) and not isinstance(v, bool) else None


def _text(x):
    return isinstance(x, str) and bool(x.strip())


def path_problem(p, root, what, base="."):
    """Why `p` (relative to `base`, itself relative to the repository root) is not a path inside
    the tree, or None: relative, no '..' as written, and no link on the way to it (a link would
    let the file change without the path changing)."""
    if not _text(p):
        return f"{what} must be a path"
    if os.path.isabs(p) or ".." in p.replace("\\", "/").split("/") or p.startswith("~"):
        return f"{what} ({p}) must be a path inside the repository: relative, no '..'"
    rel = os.path.normpath(os.path.join(base, p))
    parts = rel.replace(os.sep, "/").split("/")
    real_root = os.path.realpath(root)
    for i in range(1, len(parts) + 1):
        here = os.path.join(root, *parts[:i])
        if os.path.islink(here):
            real = os.path.realpath(here)
            if real != real_root and not real.startswith(real_root + os.sep):
                return f"{what} ({p}) leads outside the repository ({real})"
            return f"{what} ({p}) is a link (or is reached through one); it must be the file itself"
        if not os.path.lexists(here):
            break
    return None


def _probe(p, i, where, services, problems, needs_ok):
    if not isinstance(p, dict):
        problems.append(f"{where}.probes[{i}] must be a mapping {{path, status, contains}}")
        return
    extra = set(p) - {"path", "status", "contains"} - ({"needs"} if needs_ok else set())
    if extra:
        problems.append(f"{where}.probes[{i}] has unknown keys: {', '.join(sorted(extra))}")
    if not (isinstance(p.get("path"), str) and p["path"].startswith("/")):
        problems.append(f"{where}.probes[{i}].path must be a path starting with /")
    st = p.get("status")
    if not (isinstance(st, int) and not isinstance(st, bool) and 100 <= st <= 599):
        problems.append(f"{where}.probes[{i}].status must be an HTTP status (100-599)")
    if not _text(p.get("contains")):
        problems.append(f"{where}.probes[{i}].contains must be text the answer holds (a 200 alone proves nothing)")
    if needs_ok and "needs" in p:
        n = p["needs"]
        if not isinstance(n, list) or not n or not all(isinstance(x, str) for x in n):
            problems.append(f"{where}.probes[{i}].needs must be a list of services")
        else:
            for x in n:
                if x not in services:
                    problems.append(f"{where}.probes[{i}].needs names {x}, which is not in app.services")


def _host_ok(h):
    if not isinstance(h, str):
        return False
    if ":" in h:
        try:
            ipaddress.IPv6Address(h.strip("[]"))
        except ValueError:
            return False
        return True
    return bool(_HOST.match(h))


def _hosts_ok(v):
    """One host, or a list of at least one."""
    return _host_ok(v) or (isinstance(v, list) and bool(v) and all(_host_ok(h) for h in v))


def address_problem(a):
    """Why a `deploy.address` is not {scheme: http|https, host: <a host, or a suffix that starts
    with a dot, or a list of them>} or {scheme, permanent: <hosts>, deployments: <hosts>}, or
    None."""
    if not isinstance(a, dict) or not isinstance(a.get("scheme"), str) or a["scheme"].lower() not in SCHEMES:
        return ADDRESS_FORM
    if set(a) == {"scheme", "host"}:
        return None if _hosts_ok(a["host"]) else ADDRESS_FORM
    if set(a) == {"scheme", "permanent", "deployments"}:
        return None if _hosts_ok(a["permanent"]) and _hosts_ok(a["deployments"]) else ADDRESS_FORM
    return ADDRESS_FORM


def _declared(a, command=None):
    """(scheme, [hosts]) of a declaration that has its form, lower-cased, an IPv6 host without
    brackets: the hosts `command`'s address may have (every declared host when it is None)."""
    if "host" in a:
        hosts = a["host"]
    elif command in APART:
        hosts = a[APART[command]]
    else:
        hosts = [*(a["permanent"] if isinstance(a["permanent"], list) else [a["permanent"]]),
                 *(a["deployments"] if isinstance(a["deployments"], list) else [a["deployments"]])]
    hosts = hosts if isinstance(hosts, list) else [hosts]
    return a["scheme"].lower(), list(dict.fromkeys(h.lower().strip("[]") for h in hosts))


def address_taken(url, declared, loopback_http=False, command=None):
    """Whether `url` is an address the product declares: a URL with no credential, query, fragment
    or space, with a port that is a number when there is one, whose scheme and host are the
    declared ones (`declared`: deploy.address; declared apart, the hosts of `command`'s address,
    or any declared host when it is None). With no declaration (a product sealed before rc.24):
    https, any host, as rc.23 read it; with `loopback_http` (`launch.py remote`) also http on
    127.0.0.1 or localhost. A declaration without its form takes nothing."""
    if not isinstance(url, str) or not url or any(c.isspace() for c in url):
        return False
    try:
        u = urllib.parse.urlsplit(url)
        u.port  # a port that is no number, or out of range, raises here
    except ValueError:
        return False
    if u.username or u.password or u.query or u.fragment or not u.hostname:
        return False
    scheme, host = u.scheme, u.hostname  # both lower-cased by urlsplit; an IPv6 host without brackets
    if declared is None:
        return scheme == "https" or (loopback_http and scheme == "http" and host in LOOPBACK)
    if address_problem(declared):
        return False
    want_scheme, want_hosts = _declared(declared, command)
    if scheme != want_scheme:
        return False
    return any(host.endswith(w) and len(host) > len(w) if w.startswith(".") else host == w for w in want_hosts)


def address_form(declared, loopback_http=False, command=None):
    """What an address (of `command`, when the hosts are declared apart) must look like, for a
    failing line."""
    if declared is None:
        return ("app.yaml declares no `deploy.address`, so an address is https://<any host>"
                + (", or http on 127.0.0.1 or localhost" if loopback_http else "")
                + ", with no credential, query or fragment")
    if address_problem(declared):
        return f"`deploy.address` without its form; {ADDRESS_FORM}"
    scheme, hosts = _declared(declared, command)
    shown = " or ".join(f"{scheme}://" + (f"*{h}" if h.startswith(".") else f"[{h}]" if ":" in h else h) for h in hosts)
    which = f" (deploy.{command}'s: `{APART[command]}`)" if command in APART and "host" not in declared else ""
    return f"`deploy.address`{which}: {shown}, no credential, query or fragment"


def problems_v2(doc, root=".", complete=False, foundation=False):
    """Every problem of an app.yaml version 2 document, as lines. `foundation` (launch.py form
    --kind foundation, a foundation written now): a deploy block also declares `address`. The
    launch check's `complete` does not ask it, so a product sealed before rc.24 still starts."""
    out = []
    extra = set(doc) - {"version", "app", "deploy", "reference"}
    if extra:
        out.append(f"unknown top-level keys: {', '.join(sorted(extra))} (version 2 holds app, deploy, reference)")
    app = doc.get("app")
    if not isinstance(app, dict):
        return out + ["no `app`: how the gates build, start and stop the work being built"]
    extra = set(app) - APP_KEYS
    if extra:
        out.append(f"app has unknown keys: {', '.join(sorted(extra))}")
    cwd = app.get("cwd", ".")
    why = path_problem(cwd, root, "app.cwd") if cwd != "." else None
    if not isinstance(cwd, str):
        why = "app.cwd must be a path"
    if why:
        out.append(why)
        cwd = "."
    services = app.get("services")
    docker = services is not None
    if docker:
        if not isinstance(services, list) or not services or not all(isinstance(s, str) and _SERVICE.match(s) for s in services):
            out.append("app.services must be a list of Compose service names (lower case, digits, . _ -)")
            services = []
        elif len(set(services)) != len(services):
            out.append("app.services names a service twice")
    else:
        services = []
    for key in COMMANDS:
        if key not in app:
            continue
        cmd = app[key]
        if not isinstance(cmd, list):
            out.append(f"app.{key} must be a list of words (version 2), e.g. [bash, ops/{key}.sh]")
            continue
        try:
            argvs = run.as_argvs(cmd)
        except run.Refused as e:
            out.append(f"app.{key} is not a command the runner reads: {e}")
            continue
        if docker and any("@@PORT@@" in a for a in argvs[0]):
            out.append(f"app.{key} uses $PORT: with services, Docker chooses the port and the gates read it back")
        script = _script(argvs[0])
        if script is not None:
            why = path_problem(script, root, f"app.{key}'s script", base=cwd)
            if why:
                out.append(why)
        elif complete and docker:
            out.append(f"app.{key} must run a script in the repository ([bash, ops/{key}.sh]), "
                       "so it is frozen with the architecture")
    for key in ("start", "stop"):
        if key not in app:
            out.append(f"app.{key} is required (the stop is the only teardown)" if key == "stop"
                       else "app.start is required")
    have = [k for k in ("reset", "dirty", "fingerprint") if k in app]
    if any(k in have for k in ("dirty", "fingerprint")) and len(have) != 3:
        out.append("app.dirty and app.fingerprint come with app.reset, all three: fingerprint, dirty, "
                   "fingerprint differs, reset, fingerprint as before")
    ready = app.get("ready")
    if not isinstance(ready, dict) or not (isinstance(ready.get("path"), str) and ready["path"].startswith("/")):
        out.append("app.ready must be {path: /<path that answers 2xx once up>, timeout_seconds: <n>}")
    else:
        t = ready.get("timeout_seconds")
        if set(ready) - {"path", "timeout_seconds"}:
            out.append(f"app.ready has unknown keys: {', '.join(sorted(set(ready) - {'path', 'timeout_seconds'}))}")
        if not (isinstance(t, int) and not isinstance(t, bool) and 1 <= t <= 1800):
            out.append("app.ready.timeout_seconds must be seconds, 1 to 1800")
    if "revision" in app and not (isinstance(app["revision"], str) and app["revision"].startswith("/")):
        out.append("app.revision must be a path that answers the commit the app was built from")
    if docker:
        why = path_problem(app.get("compose"), root, "app.compose") if "compose" in app else \
            "app.compose is required with services: the Compose file, from the repository root"
        if why:
            out.append(why)
        web = app.get("web")
        if not isinstance(web, dict) or set(web) - {"service", "container_port"}:
            out.append("app.web must be {service: <one of services>, container_port: <port inside the container>}")
        else:
            if web.get("service") not in services:
                out.append(f"app.web.service ({web.get('service')}) must be one of app.services")
            cp = web.get("container_port")
            if not (isinstance(cp, int) and not isinstance(cp, bool) and 1 <= cp <= 65535):
                out.append("app.web.container_port must be a port number")
        compose = app.get("compose")
        if isinstance(compose, str) and not path_problem(compose, root, "") and os.path.isfile(os.path.join(root, compose)):
            try:
                import yaml
                cdoc = yaml.safe_load(open(os.path.join(root, compose))) or {}
                declared = set((cdoc.get("services") or {}).keys()) if isinstance(cdoc, dict) else set()
                for s in services:
                    if s not in declared:
                        out.append(f"app.services names {s}, which {compose} does not declare")
            except Exception as e:  # a broken Compose file: said once, the launch check says more
                out.append(f"app.compose ({compose}) is not readable YAML: {e}")
    elif "compose" in app or "web" in app:
        out.append("app.compose and app.web come with app.services")
    probes = app.get("probes", [])
    if not isinstance(probes, list):
        out.append("app.probes must be a list of {path, status, contains, needs}")
        probes = []
    for i, p in enumerate(probes):
        _probe(p, i, "app", services, out, needs_ok=True)
    helpers = app.get("helpers", [])
    if not isinstance(helpers, list):
        out.append("app.helpers must be a list of files the lifecycle commands use")
    else:
        for h in helpers:
            why = path_problem(h, root, "app.helpers entry", base=cwd) if isinstance(h, str) else \
                f"app.helpers entry {h!r} must be a path"
            if why:
                out.append(why)
    _timeouts_problems("app", app, COMMANDS, out)
    if complete:
        need = [k for k in ("services", "compose", "web", "build", "start", "stop", "reset", "dirty",
                            "fingerprint", "ready", "revision") if k not in app]
        if need:
            out.append(f"a foundation's app.yaml gives every part the launch check runs; missing: {', '.join(need)}"
                       + ("; the gates of this release start a foundation only as Docker Compose services (base question "
                          "D1): this is a limit of the pack, not a question for the architect"
                          if {"services", "compose"} & set(need) else ""))
        if not probes:
            out.append("a foundation's app.yaml gives at least one probe (app.probes)")
    if "deploy" in doc:
        deploy_problems(doc["deploy"], out, root, foundation=foundation)
    return out


def deploy_problems(d, out, root=".", foundation=False):
    if not isinstance(d, dict):
        out.append("deploy must be a mapping (or absent: no deploy target)")
        return
    if set(d) & OLD_DEPLOY_KEYS:
        out.append("the deploy block of rc.19 and before is not read any more: the architecture names `provision`, "
                   "`deploy` and, when it has one, `promote` (architecture-format.md, `deploy`)")
        return
    extra = set(d) - DEPLOY_KEYS
    if extra:
        out.append(f"deploy has unknown keys: {', '.join(sorted(extra))} (it holds the commands, `address`, `credentials`, "
                   "`seed`, `files`, `probes` and `timeouts`; where it is deployed and what it needs there are decisions; ids and "
                   "each deployment's address are the scripts' own record)")
    if "address" in d:
        why = address_problem(d["address"])
        if why:
            out.append(why)
        elif "host" not in d["address"] and "promote" not in d:
            out.append("deploy.address names `permanent` and `deployments` apart, but there is no `promote`: without it "
                       "the environment has one address, which `provision` and `deploy` both print; give `host`")
    elif foundation:
        out.append("a foundation's deploy block gives `address`")
    for key in DEPLOY_COMMANDS:
        if key not in DEPLOY_REQUIRED and key not in d:
            continue
        cmd = d.get(key)
        if not isinstance(cmd, list):
            out.append(f"deploy.{key} is required: a list of words running a script in the repository, "
                       f"e.g. [bash, ops/deploy/{key}.sh]" if key in DEPLOY_REQUIRED else
                       f"deploy.{key} must be a list of words running a script in the repository, "
                       f"e.g. [bash, ops/deploy/{key}.sh] (or absent: the environment has one address)")
            continue
        try:
            argvs = run.as_argvs(cmd)
        except run.Refused as e:
            out.append(f"deploy.{key} is not a command the runner reads: {e}")
            continue
        script = _script(argvs[0])
        if script is None:
            out.append(f"deploy.{key} must run a script in the repository ([bash, ops/deploy/{key}.sh]), so it is "
                       "frozen and sealed with the architecture")
            continue
        why = path_problem(script, root, f"deploy.{key}'s script")
        if why:
            out.append(why)
    names = d.get("credentials", [])
    if not isinstance(names, list) or not all(isinstance(n, str) and _SECRET_NAME.match(n) for n in names):
        out.append("deploy.credentials must be a list of variable names (UPPER_CASE): names only, never values")
    else:
        if len(set(names)) != len(names):
            out.append("deploy.credentials names a variable twice")
        for n in names:
            if n.startswith("BDD_") or n in run.BASE_NAMES or n in run.DOCKER_NAMES or n in RUNNER_NAMES:
                out.append(f"deploy.credentials names {n}, which the pack sets itself")
    if "seed" in d:
        s = d["seed"]
        if not isinstance(s, dict) or set(s) != {"endpoint"} or not (isinstance(s.get("endpoint"), str) and s["endpoint"].startswith("/")):
            out.append("deploy.seed must be {endpoint: /<path the deployment loads its test content at>}")
    files = d.get("files")
    if not isinstance(files, list):
        out.append("deploy.files must be a list of the files the deployment needs beyond the app (it may be empty)")
    else:
        for f in files:
            why = path_problem(f, root, "deploy.files entry") if isinstance(f, str) else f"deploy.files entry {f!r} must be a path"
            if why:
                out.append(why)
            elif isinstance(f, str) and (os.path.normpath(f).replace(os.sep, "/").split("/")[0].lower() in ("docs", ".git", ".archon", "tests")
                                         or f.endswith("/") or os.path.normpath(f) in (".alint.yml", ".", "")):
                out.append(f"deploy.files entry {f} must be a file of the product, not under docs/, tests/, .git/ or .archon/")
        if len({os.path.normpath(f) for f in files if isinstance(f, str)}) != len(files):
            out.append("deploy.files names a file twice")
    probes = d.get("probes")
    if not isinstance(probes, list) or not probes:
        out.append("deploy.probes must list at least one {path, status, contains} the deployment answers")
    else:
        for i, p in enumerate(probes):
            _probe(p, i, "deploy", [], out, needs_ok=False)
    _timeouts_problems("deploy", d, tuple(k for k in DEPLOY_COMMANDS if k in DEPLOY_REQUIRED or k in d), out)


def _script(argv):
    """The file a command runs, or None (a program found on PATH)."""
    if os.path.basename(argv[0]) in ("bash", "sh"):
        i = run._script_index(argv)
        return argv[i] if i is not None else None
    return argv[0] if "/" in argv[0] else None


def deploy_files(doc):
    """The files app.yaml's deploy section names (repository-relative, normalised); [] without one."""
    d = doc.get("deploy") if isinstance(doc, dict) else None
    files = d.get("files") if isinstance(d, dict) else None
    if not isinstance(files, list):
        return []
    return list(dict.fromkeys(os.path.normpath(f).replace(os.sep, "/") for f in files if isinstance(f, str) and f.strip()))


def deploy_target(doc):
    """Whether app.yaml declares a deployment: version 2 with a `deploy` block (its `files` may be empty)."""
    return version(doc) == 2 and isinstance(doc.get("deploy"), dict)


def deploy_scripts(doc):
    """{command: the script it runs} of the deploy block's commands (repository-relative)."""
    d = doc.get("deploy") if isinstance(doc, dict) else None
    out = {}
    if not isinstance(d, dict):
        return out
    for key in DEPLOY_COMMANDS:
        cmd = d.get(key)
        if isinstance(cmd, list) and cmd and all(isinstance(a, str) and a for a in cmd):
            s = _script(cmd)
            if s and "$" not in s:
                out[key] = os.path.normpath(s).replace(os.sep, "/")
    return out


def paths_v2(doc):
    """The files (repository-relative) an app.yaml version 2 names: the Compose file, the script of
    each command, the helpers, the script of each deploy command. Only those it names; whether
    they are there is the caller's."""
    app = doc.get("app") if isinstance(doc, dict) else None
    if not isinstance(app, dict):
        return []
    cwd = app.get("cwd", ".") if isinstance(app.get("cwd", "."), str) else "."
    out = []
    if isinstance(app.get("compose"), str):
        out.append(app["compose"])
    for key in COMMANDS:
        cmd = app.get(key)
        if isinstance(cmd, list) and cmd and all(isinstance(a, str) and a for a in cmd):
            s = _script(cmd)
            if s and "$" not in s:
                out.append(os.path.join(cwd, s))
    for h in app.get("helpers") or []:
        if isinstance(h, str):
            out.append(os.path.join(cwd, h))
    out += list(deploy_scripts(doc).values())
    seen, clean = set(), []
    for p in out:
        n = os.path.normpath(p).replace(os.sep, "/")
        if n not in seen:
            seen.add(n)
            clean.append(n)
    return clean
