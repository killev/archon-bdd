#!/usr/bin/env python3
"""The reviewer's only way to run the skeleton: two copies of the app at the reviewed head, under
project names the pack allocates, removed by their label afterwards (plan R8).

A review agent runs inside its provider's sandbox, where the gates' own sandbox (run.py) cannot be
added and the Docker daemon may not be reached. So the copies are owned by a holder: a process the
workflow starts before the review (`open`), outside the agent's sandbox. The agent's commands are
requests the holder carries out, exchanged as files in the session folder; the agent never calls
Docker itself and never names a project. The holder:
- allocates and records two projects (projects.py: `bdd-launch-<hex>-a`, `-b`), owned by itself;
- checks the reviewed commit out apart from the review's checkout (the review reads that one and
  must leave it unchanged), and runs the app's own lifecycle commands there, through run.py;
- answers `close`, its deadline, or SIGTERM by stopping both copies with their own `stop`, then
  removing whatever still carries either project's label, releasing the records and the checkout.
A holder that dies leaves its records to the janitor (projects.py), like any gate's.

  skeleton.py open --session <dir> --revision <sha> [--seconds <n>]
      Start the holder for this checkout (the current folder) and wait until its copies are
      allocated. <dir> is a folder under $ARTIFACTS_DIR.
  skeleton.py --session <dir> <a|b> <command>
      build | start | stop | reset | dirty | fingerprint   the app's own command, for that copy
      url                                                  the copy's web address
      http <METHOD> <path> [--header <Name: value>]... [--data <text>]
                                                           one request to the copy's web service
      compose <ps|logs|stop|start|restart|kill|pause|unpause|exec|port|top|images> [args...]
                                                           docker compose for that copy's project
      The command's output, then its exit status as this one's.
  skeleton.py close --session <dir>
      Stop and remove both copies; prints what is left ("nothing left") and exits 1 when anything is.
"""
import json
import os
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True  # the pack is one frozen copy every run shares: nothing is written beside it
HERE = os.path.dirname(os.path.abspath(__file__))

COPIES = ("a", "b")
LIFECYCLE = ("build", "start", "stop", "reset", "dirty", "fingerprint")
COMPOSE = ("ps", "logs", "stop", "start", "restart", "kill", "pause", "unpause", "exec", "port", "top", "images")
BEAT_S = 2
STALE_S = 60
DEFAULT_SECONDS = 7200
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
    if not any(r and real.startswith(os.path.realpath(r) + os.sep) for r in roots):
        fail(f"{real} is not under this run's artifacts ($ARTIFACTS_DIR)")
    return real


def write_json(path, value):
    tmp = f"{path}.tmp-{os.getpid()}"
    with open(tmp, "w") as f:
        json.dump(value, f)
    os.replace(tmp, path)


def read_json(path):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def setting(key, default):
    try:
        import yaml
        doc = yaml.safe_load(open(os.path.join(HERE, "settings.yaml"))) or {}
        return int((doc.get("launch") or {}).get(key, default))
    except Exception:
        return default


# ------------------------------------------------------------------- the client (inside the agent's sandbox)

def holder_alive(sess):
    beat = read_json(os.path.join(sess, "heartbeat"))
    return isinstance(beat, dict) and time.time() - float(beat.get("at", 0)) < STALE_S and not beat.get("ended")


def request(sess, payload, wait_s):
    if not holder_alive(sess):
        fail("the skeleton's holder is not running (the machine, not the product): say so and stop", 3)
    rid = f"{time.time_ns()}-{os.getpid()}"
    req_dir, resp_dir = os.path.join(sess, "req"), os.path.join(sess, "resp")
    write_json(os.path.join(req_dir, f"{rid}.json"), payload)
    resp = os.path.join(resp_dir, f"{rid}.json")
    end = time.monotonic() + wait_s
    while time.monotonic() < end:
        answer = read_json(resp)
        if answer is not None:
            return answer
        if not holder_alive(sess):
            fail("the skeleton's holder stopped while carrying out the request (the machine, not the product)", 3)
        time.sleep(0.3)
    fail(f"no answer from the skeleton's holder within {wait_s} s", 3)


def client(sess, argv):
    if len(argv) < 2 or argv[0] not in COPIES:
        fail("usage: skeleton.py --session <dir> <a|b> <command> ...")
    copy, cmd, rest = argv[0], argv[1], argv[2:]
    if cmd in LIFECYCLE:
        if rest:
            fail(f"{cmd} takes no arguments")
        payload = {"copy": copy, "op": "lifecycle", "key": cmd}
    elif cmd == "url":
        payload = {"copy": copy, "op": "url"}
    elif cmd == "http":
        if len(rest) < 2:
            fail("http <METHOD> <path> [--header <Name: value>]... [--data <text>]")
        method, path, headers, data, it = rest[0].upper(), rest[1], [], None, iter(rest[2:])
        for a in it:
            if a == "--header":
                headers.append(next(it, ""))
            elif a == "--data":
                data = next(it, "")
            else:
                fail(f"http: unknown argument {a!r}")
        if not path.startswith("/"):
            fail("http: the path starts with /")
        payload = {"copy": copy, "op": "http", "method": method, "path": path, "headers": headers, "data": data}
    elif cmd == "compose":
        if not rest or rest[0] not in COMPOSE:
            fail(f"compose takes one of: {', '.join(COMPOSE)}")
        payload = {"copy": copy, "op": "compose", "args": rest}
    else:
        fail(f"no command {cmd!r}")
    wait = setting("build_seconds", 1800) if cmd == "build" else setting("command_seconds", 600)
    answer = request(sess, payload, wait + 120)
    sys.stdout.write(answer.get("output", ""))
    if answer.get("output") and not answer["output"].endswith("\n"):
        sys.stdout.write("\n")
    sys.exit(int(answer.get("code", 1)))


# ------------------------------------------------------------------- the holder (outside it)

class Holder:
    def __init__(self, sess, revision, seconds):
        sys.path.insert(0, HERE)
        import projects
        import tests as T  # the gates' own checkout of a commit apart (a worktree in a safe.py root)
        import yaml
        self.P, self.T = projects, T
        self.sess, self.revision = sess, revision
        self.deadline = time.time() + seconds
        self.docker = projects.Docker()
        self.trees, self.stacks, self.ended = [], {}, False
        doc = yaml.safe_load(open(os.path.join("docs", "architecture", "app.yaml")))
        self.entry = (doc or {}).get("app") or {}
        if not self.entry.get("services"):
            raise projects.StackError("docs/architecture/app.yaml names no `services`: there is no skeleton to run")
        tree = T.checkout(revision, self.trees, link_modules=False)
        daemon = self.docker.daemon()
        for c in COPIES:
            project = projects.allocate("launch", suffix=f"-{c}", daemon=daemon)
            self.stacks[c] = projects.Stack(self.entry, tree, project, self.docker, revision,
                                            log=os.path.join(sess, "holder.log"))
        self.tree = tree

    def carry(self, req):
        s = self.stacks.get(req.get("copy"))
        if s is None:
            return {"code": 2, "output": "no such copy"}
        op = req.get("op")
        try:
            if op == "lifecycle":
                key = req["key"]
                if key == "start":
                    s.started = True
                t = setting("build_seconds", 1800) if key == "build" else setting("command_seconds", 600)
                code, _, out = s.run(key, t)
                return {"code": code, "output": out[-OUT_MAX:]}
            if op == "url":
                s.web_port()
                return {"code": 0, "output": s.url}
            if op == "http":
                return self.http(s, req)
            if op == "compose":
                args = req.get("args") or []
                if not args or args[0] not in COMPOSE:
                    return {"code": 2, "output": "not an allowed compose command"}
                p = self.docker("compose", "-p", s.project, "-f", s.compose_file, "-f", s.override, *args,
                                timeout=setting("command_seconds", 600), check=False)
                return {"code": p.returncode, "output": (p.stdout + p.stderr)[-OUT_MAX:]}
        except self.P.StackError as e:
            return {"code": 1, "output": str(e)}
        return {"code": 2, "output": f"no operation {op!r}"}

    def http(self, s, req):
        import http.client
        s.web_port()
        conn = http.client.HTTPConnection("127.0.0.1", s.port, timeout=30)
        headers = {}
        for h in req.get("headers") or []:
            name, _, value = h.partition(":")
            if name.strip():
                headers[name.strip()] = value.strip()
        try:
            conn.request(req.get("method", "GET"), req["path"],
                         body=None if req.get("data") is None else req["data"].encode(), headers=headers)
            r = conn.getresponse()
            body = r.read(OUT_MAX).decode("utf-8", "replace")
            head = "\n".join(f"{k}: {v}" for k, v in r.getheaders())
            return {"code": 0, "output": f"HTTP {r.status} {r.reason}\n{head}\n\n{body}"}
        except OSError as e:
            return {"code": 1, "output": f"no answer: {e}"}
        finally:
            conn.close()

    def cleanup(self):
        """Each copy's own stop, then removal of whatever carries its label; a record is released
        only when nothing of its project is left. Returns what is left."""
        left = []
        for c, s in self.stacks.items():
            if self.P.read(s.project) is None:
                continue
            try:
                if s.started or self.docker.containers(s.project):
                    code, out = s.stop(setting("command_seconds", 600))
                    if code:
                        print(f"skeleton: copy {c}: its stop failed (exit {code}); removing by label", file=sys.stderr)
            except self.P.StackError as e:
                print(f"skeleton: copy {c}: {e}; removing by label", file=sys.stderr)
            problems = self.docker.purge(s.project)
            try:
                rest = self.docker.leftovers(s.project)
            except self.P.StackError as e:
                rest = {"?": str(e)}
            if problems or rest:
                left += [f"copy {c}: {x}" for x in problems] + ([f"copy {c}: still there: {rest}"] if rest else [])
            else:
                self.P.release(s.project)
            s.close()
        self.T.drop(self.trees)
        self.trees = []
        self.docker.close()
        return left

    def serve(self):
        req_dir, resp_dir = os.path.join(self.sess, "req"), os.path.join(self.sess, "resp")
        last_beat = 0
        while True:
            now = time.time()
            if now - last_beat >= BEAT_S:
                write_json(os.path.join(self.sess, "heartbeat"), {"at": now, "pid": os.getpid()})
                last_beat = now
            if now > self.deadline:
                self.finish(None, "the session's deadline passed")
                return
            for name in sorted(os.listdir(req_dir)):
                if not name.endswith(".json"):
                    continue
                path = os.path.join(req_dir, name)
                req = read_json(path)
                os.unlink(path)
                if req is None:
                    continue
                if req.get("op") == "close":
                    self.finish(os.path.join(resp_dir, name), "closed")
                    return
                write_json(os.path.join(resp_dir, name), self.carry(req))
                write_json(os.path.join(self.sess, "heartbeat"), {"at": time.time(), "pid": os.getpid()})
            time.sleep(0.2)

    def finish(self, resp, why):
        left = self.cleanup()
        out = "nothing left" if not left else "\n".join(left)
        if resp:
            write_json(resp, {"code": 0 if not left else 1, "output": out})
        state = read_json(os.path.join(self.sess, "session.json")) or {}
        state.update({"ended": why, "left": left})
        write_json(os.path.join(self.sess, "session.json"), state)
        write_json(os.path.join(self.sess, "heartbeat"), {"at": time.time(), "pid": os.getpid(), "ended": why})


def hold(sess, revision, seconds):
    try:
        h = Holder(sess, revision, seconds)
    except Exception as e:  # noqa: BLE001 - reported to `open`, which waits for it
        write_json(os.path.join(sess, "session.json"), {"error": str(e)})
        return 1

    def term(*_):
        h.finish(None, "terminated")
        sys.exit(143)
    signal.signal(signal.SIGTERM, term)
    write_json(os.path.join(sess, "session.json"), {
        "ready": True, "pid": os.getpid(), "revision": revision, "deadline": h.deadline,
        "projects": {c: s.project for c, s in h.stacks.items()}})
    try:
        h.serve()
    except BaseException as e:  # noqa: BLE001 - the copies go whatever went wrong
        h.finish(None, f"failed: {e}")
        raise
    return 0


def open_session(sess, revision, seconds):
    if not revision or len(revision) < 7:
        fail("--revision <sha> is required")
    os.makedirs(os.path.join(sess, "req"), exist_ok=True)
    os.makedirs(os.path.join(sess, "resp"), exist_ok=True)
    if read_json(os.path.join(sess, "session.json")) and holder_alive(sess):
        print(f"skeleton: a session is already open in {sess}")
        return 0
    for name in ("session.json", "heartbeat"):
        p = os.path.join(sess, name)
        if os.path.isfile(p):
            os.unlink(p)
    log = open(os.path.join(sess, "holder.log"), "a")
    subprocess.Popen([sys.executable, os.path.abspath(__file__), "hold", "--session", sess, "--revision", revision,
                      "--seconds", str(seconds)], cwd=os.getcwd(), stdin=subprocess.DEVNULL, stdout=log,
                     stderr=log, start_new_session=True)
    end = time.monotonic() + 300
    while time.monotonic() < end:
        state = read_json(os.path.join(sess, "session.json"))
        if state and state.get("error"):
            fail(f"the skeleton could not be prepared: {state['error']}", 1)
        if state and state.get("ready"):
            print(f"skeleton: copies a and b of {revision[:12]} are ready to run "
                  f"({state['projects']['a']}, {state['projects']['b']})")
            return 0
        time.sleep(0.3)
    fail("the holder did not come up within 300 s", 1)


def close_session(sess):
    state = read_json(os.path.join(sess, "session.json")) or {}
    if state.get("ended"):
        left = state.get("left") or []
        print("nothing left" if not left else "\n".join(left))
        return 0 if not left else 1
    if holder_alive(sess):
        answer = request(sess, {"op": "close"}, 2 * setting("command_seconds", 600) + 300)
        print(answer.get("output", ""))
        return int(answer.get("code", 1))
    # The holder is gone: remove what its records name, as the janitor would.
    sys.path.insert(0, HERE)
    import projects
    docker, left = projects.Docker(), []
    try:
        for c, project in (state.get("projects") or {}).items():
            if projects.read(project) is None:
                continue
            problems = docker.purge(project)
            rest = docker.leftovers(project)
            if problems or rest:
                left += [f"copy {c}: {x}" for x in problems] + ([f"copy {c}: still there: {rest}"] if rest else [])
            else:
                projects.release(project)
    finally:
        docker.close()
    print("nothing left (the holder had ended)" if not left else "\n".join(left))
    return 0 if not left else 1


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0 if argv else 2
    # --session (and, for open and hold, --revision and --seconds) are read up to the copy's
    # command; what follows it belongs to the command (an http header, a compose argument).
    opts, args, it = {}, [], iter(argv)
    for a in it:
        command_started = bool(args) and args[0] in COPIES and len(args) >= 2
        if a in ("--session", "--revision", "--seconds") and not command_started:
            opts[a] = next(it, "")
        else:
            args.append(a)
    sess = session_dir(opts.get("--session", ""))
    seconds = int(opts.get("--seconds") or DEFAULT_SECONDS)
    if args == ["open"]:
        return open_session(sess, opts.get("--revision", ""), seconds)
    if args == ["close"]:
        return close_session(sess)
    if args == ["hold"]:
        return hold(sess, opts.get("--revision", ""), seconds)
    client(sess, args)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
