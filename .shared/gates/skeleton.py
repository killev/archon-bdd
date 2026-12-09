#!/usr/bin/env python3
"""The reviewer's way to run the skeleton: two copies of the app at the reviewed head, under
project names the pack allocates, removed by their label afterwards (plan R8).

The workflow opens a session before the review and closes it after, whatever happened to the
review; between the two the agent runs its copies directly, as often and as side by side as it
needs (one command holding a lock while another runs is how some failures show):

  skeleton.py open --session <dir> --revision <sha> --owner <pid>
      Allocate and record two projects (projects.py: `bdd-launch-<hex>-a`, `-b`), owned by the
      process <pid> (the engine process running the workflow: `$PPID` of a bash step), so that no
      janitor removes them while the run lives; check the head out apart from the review's
      checkout (a reviewer leaves its own unchanged); write both to <dir>/session.json. Nothing
      keeps running. <dir> is a folder under $ARTIFACTS_DIR.
  skeleton.py --session <dir> <a|b> <command>
      build | start | stop | reset | dirty | fingerprint   the app's own command, for that copy,
                                                           through run.py, in the apart checkout
      url                                                  the copy's web address
      http <METHOD> <path> [--header <Name: value>]... [--data <text>]
                                                           one request to the copy's web service
      compose <ps|logs|stop|start|restart|kill|pause|unpause|exec|port|top|images> [args...]
                                                           docker compose for that copy's project
      Prints the command's output; exits with its status.
  skeleton.py close --session <dir>
      Each copy's own `stop` when it has containers, then whatever still carries its label;
      the records and the apart checkout released. Prints what is left ("nothing left") and exits 1
      when anything is.
"""
import json
import os
import sys

sys.dont_write_bytecode = True  # the pack is one frozen copy every run shares: nothing is written beside it
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

COPIES = ("a", "b")
LIFECYCLE = ("build", "start", "stop", "reset", "dirty", "fingerprint")
COMPOSE = ("ps", "logs", "stop", "start", "restart", "kill", "pause", "unpause", "exec", "port", "top", "images")
OUT_MAX = 64 * 1024


def fail(msg, code=2):
    print(f"skeleton: {msg}", file=sys.stderr)
    sys.exit(code)


def session_dir(path):
    """The session folder, which must lie in this run's artifacts (or, in the fakes, their root)."""
    if not path:
        fail("--session <dir> is required")
    real = os.path.realpath(path)
    roots = [os.environ.get("ARTIFACTS_DIR"), os.environ.get("BDD_ADOPT_ROOT")]
    if any(r and real.startswith(os.path.realpath(r) + os.sep) for r in roots):
        return real
    # The reviewer's own commands may run in a shell without $ARTIFACTS_DIR (stage 3a, run
    # 3ac46c91). A session the pack's open step made, in a run's artifacts folder, is enough.
    parts = real.split(os.sep)
    in_run = any(parts[i:i + 2] == ["artifacts", "runs"] and i + 2 < len(parts) for i in range(len(parts)))
    if in_run and os.path.isfile(os.path.join(real, "session.json")):
        return real
    fail(f"{real} is not under this run's artifacts ($ARTIFACTS_DIR)")


def setting(key, default):
    try:
        import yaml
        doc = yaml.safe_load(open(os.path.join(HERE, "settings.yaml"))) or {}
        return int((doc.get("launch") or {}).get(key, default))
    except Exception:
        return default


def read_session(sess):
    try:
        with open(os.path.join(sess, "session.json")) as f:
            state = json.load(f)
    except (OSError, ValueError):
        fail(f"no open session in {sess}: the workflow opens it before the review", 3)
    if not isinstance(state, dict) or not state.get("projects") or not state.get("tree"):
        fail(f"{sess}/session.json is not a session", 3)
    return state


def entry_of(tree):
    import yaml
    doc = yaml.safe_load(open(os.path.join(tree, "docs", "architecture", "app.yaml"))) or {}
    entry = doc.get("app") or {}
    if not entry.get("services"):
        fail("docs/architecture/app.yaml names no `services`: there is no skeleton to run", 1)
    return entry


def open_session(sess, revision, owner):
    import projects
    import tests as T  # the gates' own checkout of a commit apart (a worktree in a safe.py root)
    if not revision or len(revision) < 7:
        fail("--revision <sha> is required")
    try:
        owner = int(owner)
    except (TypeError, ValueError):
        fail("--owner <pid> is required: the process that runs the workflow")
    if not projects.process_start(owner):
        fail(f"--owner {owner} is no running process")
    # A later round opens again where the last one closed (stage 3a, run 3ac46c91: round 2 found
    # round 1's closed session.json and refused). Only a session still open is refused.
    if os.path.isfile(os.path.join(sess, "session.json")):
        try:
            with open(os.path.join(sess, "session.json")) as f:
                closed = bool(json.load(f).get("closed"))
        except (OSError, ValueError, AttributeError):
            closed = False
        if not closed:
            fail(f"a session is already open in {sess}; close it first", 1)
        os.remove(os.path.join(sess, "session.json"))
    os.makedirs(sess, exist_ok=True)
    trees = []
    docker = projects.Docker()
    made = []
    try:
        tree = T.checkout(revision, trees, link_modules=False)
        entry_of(tree)
        daemon = docker.daemon()
        for c in COPIES:
            made.append(projects.allocate("launch", suffix=f"-{c}", daemon=daemon, owner=owner))
    except (projects.StackError, OSError, Exception) as e:  # noqa: BLE001 - undone, then reported
        for project in made:
            projects.release(project)
        T.drop(trees)
        docker.close()
        fail(f"the skeleton could not be prepared: {e}", 1)
    docker.close()
    state = {"revision": revision, "tree": tree, "owner": owner, "projects": dict(zip(COPIES, made))}
    with open(os.path.join(sess, "session.json"), "w") as f:
        json.dump(state, f)
    print(f"skeleton: copies a and b of {revision[:12]} are ready to run ({made[0]}, {made[1]})")
    return 0


def http(s, method, path, headers, data):
    import http.client
    s.web_port()
    conn = http.client.HTTPConnection("127.0.0.1", s.port, timeout=30)
    try:
        conn.request(method, path, body=None if data is None else data.encode(), headers=headers)
        r = conn.getresponse()
        body = r.read(OUT_MAX).decode("utf-8", "replace")
        head = "\n".join(f"{k}: {v}" for k, v in r.getheaders())
        print(f"HTTP {r.status} {r.reason}\n{head}\n\n{body}")
        return 0
    except OSError as e:
        print(f"no answer: {e}")
        return 1
    finally:
        conn.close()


def command(sess, argv):
    import projects
    if len(argv) < 2 or argv[0] not in COPIES:
        fail("usage: skeleton.py --session <dir> <a|b> <command> ...")
    copy, cmd, rest = argv[0], argv[1], argv[2:]
    state = read_session(sess)
    project = state["projects"][copy]
    if projects.read(project) is None:
        fail(f"copy {copy} ({project}) is closed", 3)
    docker = projects.Docker()
    s = projects.Stack(entry_of(state["tree"]), state["tree"], project, docker, state["revision"])
    try:
        if cmd in LIFECYCLE:
            if rest:
                fail(f"{cmd} takes no arguments")
            t = setting("build_seconds", 1800) if cmd == "build" else setting("command_seconds", 600)
            code, _, out = s.run(cmd, t)
            sys.stdout.write(out[-OUT_MAX:])
            return code
        if cmd == "url":
            s.web_port()
            print(s.url)
            return 0
        if cmd == "http":
            if len(rest) < 2 or not rest[1].startswith("/"):
                fail("http <METHOD> </path> [--header <Name: value>]... [--data <text>]")
            headers, data, it = {}, None, iter(rest[2:])
            for a in it:
                if a == "--header":
                    name, _, value = next(it, "").partition(":")
                    if name.strip():
                        headers[name.strip()] = value.strip()
                elif a == "--data":
                    data = next(it, "")
                else:
                    fail(f"http: unknown argument {a!r}")
            return http(s, rest[0].upper(), rest[1], headers, data)
        if cmd == "compose":
            if not rest or rest[0] not in COMPOSE:
                fail(f"compose takes one of: {', '.join(COMPOSE)}")
            p = docker("compose", "-p", project, "-f", s.compose_file, "-f", s.override, *rest,
                       timeout=setting("command_seconds", 600), check=False)
            sys.stdout.write((p.stdout + p.stderr)[-OUT_MAX:])
            return p.returncode
        fail(f"no command {cmd!r}")
    except projects.StackError as e:
        print(f"skeleton: {e}", file=sys.stderr)
        return 1
    finally:
        s.close()
        docker.close()


def close_session(sess):
    import projects
    import tests as T
    path = os.path.join(sess, "session.json")
    if not os.path.isfile(path):
        print("nothing left (no session was opened)")
        return 0
    state = read_session(sess)
    if state.get("closed"):
        left = state.get("left") or []
        print("nothing left" if not left else "\n".join(left))
        return 0 if not left else 1
    docker = projects.Docker()
    left = []
    try:
        entry = entry_of(state["tree"]) if os.path.isdir(state["tree"]) else None
        for c, project in state["projects"].items():
            if projects.read(project) is None:
                continue
            if entry is not None and docker.containers(project):
                s = projects.Stack(entry, state["tree"], project, docker, state["revision"])
                try:
                    code, _ = s.stop(setting("command_seconds", 600))
                    if code:
                        print(f"skeleton: copy {c}: its stop failed (exit {code}); removing by label", file=sys.stderr)
                except projects.StackError as e:
                    print(f"skeleton: copy {c}: {e}; removing by label", file=sys.stderr)
                finally:
                    s.close()
            problems = docker.purge(project)
            try:
                rest = docker.leftovers(project)
            except projects.StackError as e:
                rest = {"?": str(e)}
            if problems or rest:
                left += [f"copy {c}: {x}" for x in problems] + ([f"copy {c}: still there: {rest}"] if rest else [])
            else:
                projects.release(project)
    finally:
        docker.close()
    T.drop([state["tree"]])
    state.update({"closed": True, "left": left})
    with open(path, "w") as f:
        json.dump(state, f)
    print("nothing left" if not left else "\n".join(left))
    return 0 if not left else 1


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    # --session, and for open --revision and --owner, are read up to the copy's command; what
    # follows it belongs to the command (an http header, a compose argument).
    opts, args, it = {}, [], iter(argv)
    for a in it:
        command_started = bool(args) and args[0] in COPIES and len(args) >= 2
        if a in ("--session", "--revision", "--owner") and not command_started:
            opts[a] = next(it, "")
        else:
            args.append(a)
    sess = session_dir(opts.get("--session", ""))
    if args == ["open"]:
        return open_session(sess, opts.get("--revision", ""), opts.get("--owner"))
    if args == ["close"]:
        return close_session(sess)
    return command(sess, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
