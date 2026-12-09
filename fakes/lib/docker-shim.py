#!/usr/bin/env python3
"""A stand-in for the Docker CLI (and its Compose plugin) for the fakes, inside fakes/run's wall:
no daemon, no socket; its whole world is one JSON state file. It knows what the launch check and
a fixture's ops/ scripts ask of Docker:

  docker context inspect --format ...          a fake endpoint
  docker compose [-p P] [-f F] build|up -d|down [-v]|stop|ps|exec -T <svc> <fingerprint|dirty|reset>
  docker ps -aq --filter label=K=V
  docker container|network|volume|image inspect <ids...>
  docker network|volume|image ls -q --filter label=K=V
  docker stop|start <id>; docker rm -f [-v] <id>; docker network|volume|image rm <id>

The Compose file is JSON (a YAML document too); several `-f` are merged in order, as Compose does
(a service's mappings key by key, its lists added to), and a container's config_files label lists
them all; a service's `labels` go on its containers. A service with both `image` and `build` is
built under that image name; one with `image` alone runs whatever image of that name the state
holds (an image left from another run keeps its revision). A service's `x-fake` says what it is:
role web (a real HTTP server on 127.0.0.1 at the published port, started as its own process)
or db (data in its volume, read and changed by `exec`), and how it misbehaves: `bogus` (every
page answers 200 without its marker), `ignore_db` (ready even when the db is down),
`wrong_revision`, `health: unhealthy`. A GET of /__fake/break makes the web container's
`ready` answer 503 from then on (a dependency that broke while the tests ran); `greeting`
(x-fake) is the text its / page holds besides the marker. Every call is logged in the state
(`calls`).

Usage: docker-shim.py --state <file> <docker arguments...>
       docker-shim.py --serve-web <state> <container id>   (the web container's process)
"""
import fcntl
import hashlib
import http.server
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time

LABEL = "com.docker.compose.project"
SVC = "com.docker.compose.service"


class Err(Exception):
    pass


def load(state):
    try:
        return json.load(open(state))
    except (OSError, ValueError):
        return {"containers": {}, "networks": {}, "volumes": {}, "images": {}, "calls": []}


def save(state, st):
    tmp = state + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, state)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def labels_match(labels, flt):
    k, _, v = flt.partition("=")
    return labels.get(k) == v


def parse_port(spec):
    """'IP:HOST:CONT', 'IP::CONT', 'HOST:CONT' or 'CONT' → (host ip, host port or '', container port)."""
    parts = str(spec).split(":")
    if len(parts) == 3:
        return parts[0] or "0.0.0.0", parts[1], parts[2]
    if len(parts) == 2:
        return "0.0.0.0", parts[0], parts[1]
    return "0.0.0.0", "", parts[0]


def kill(pid):
    if not pid:
        return
    try:
        os.killpg(pid, signal.SIGTERM)
    except (ProcessLookupError, PermissionError):
        return
    for _ in range(50):
        try:
            os.killpg(pid, 0)
        except (ProcessLookupError, PermissionError):
            return
        time.sleep(0.1)
    try:
        os.killpg(pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


# ------------------------------------------------------------------- containers

def c_inspect(c, st=None):
    running = c["state"] == "running"
    image = next((k for k, i in ((st or {}).get("images") or {}).items() if c.get("image") in i.get("RepoTags", [])),
                 c.get("image"))
    out = {"Id": c["Id"], "Name": "/" + c["Name"], "Config": {"Labels": c["labels"]}, "Image": image,
           "State": {"Status": c["state"], "Running": running, "StartedAt": c.get("started", "")},
           "NetworkSettings": {"Ports": c["ports"] if running else {}},
           "HostConfig": {"PortBindings": c["bindings"], "RestartPolicy": {"Name": c.get("restart", "no")}},
           "Mounts": [{"Type": "volume", "Name": c["volume"]}] if c.get("volume") else []}
    if c.get("health"):
        out["State"]["Health"] = {"Status": c["health"] if running else "unhealthy"}
    return out


def start_container(state, st, c):
    for cp, binds in c["bindings"].items():
        ports = []
        for b in binds:
            hp = b["HostPort"]
            if hp:
                for o in st["containers"].values():
                    if o["Id"] != c["Id"] and o["state"] == "running" and any(
                            x["HostPort"] == hp for bs in o["ports"].values() for x in bs):
                        raise Err(f"Bind for {b['HostIp']}:{hp} failed: port is already allocated")
            ports.append({"HostIp": b["HostIp"], "HostPort": hp or str(free_port())})
        c["ports"][cp] = ports
    c["state"] = "running"
    c["started"] = "%.6f" % time.time()
    if c["role"] == "web":
        p = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--serve-web", state, c["Id"]],
                             start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL, env=dict(os.environ))
        c["pid"] = p.pid


def stop_container(c):
    kill(c.get("pid"))
    c["pid"] = None
    c["state"] = "exited"


# ------------------------------------------------------------------- compose

def merged(a, b):
    """Compose's merge of two service definitions: mappings key by key, lists added to."""
    out = dict(a)
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = merged(out[k], v)
        elif isinstance(v, list) and isinstance(out.get(k), list):
            out[k] = out[k] + v
        else:
            out[k] = v
    return out


def compose(state, st, args):
    project = os.environ.get("COMPOSE_PROJECT_NAME")
    files = []
    while args and args[0].startswith("-"):
        a = args.pop(0)
        if a == "-p":
            project = args.pop(0)
        elif a == "-f":
            files.append(args.pop(0))
        elif a == "--project-directory":
            args.pop(0)
    files = files or [os.environ.get("COMPOSE_FILE") or "compose.yaml"]
    file = files[0]
    if not args:
        raise Err("compose: no command")
    if args[0] == "version":
        print("Docker Compose version v0.0.0-fake")
        return
    if not project:
        raise Err("compose: no project name")
    spec = json.load(open(file))
    for extra in files[1:]:
        more = json.load(open(extra))
        for name, svc in (more.get("services") or {}).items():
            if name not in (spec.get("services") or {}):
                raise Err(f"service {name!r} has neither an image nor a build context specified")
            spec["services"][name] = merged(spec["services"][name], svc)
    services = spec.get("services") or {}
    cmd, rest = args[0], args[1:]
    mine = {k: c for k, c in st["containers"].items() if c["labels"].get(LABEL) == project}

    def image_of(name, svc):
        if "build" in svc:
            return svc.get("image") or f"{project}-{name}"
        return svc.get("image", "fake/none")

    def build(name, svc):
        tag = image_of(name, svc)
        for i in st["images"].values():
            if tag in i["RepoTags"]:
                return
        iid = "sha256:" + secrets.token_hex(32)
        st["images"][iid] = {"Id": iid, "RepoTags": [tag], "Labels": {LABEL: project, SVC: name},
                             "revision": os.environ.get("BDD_REVISION", "")}  # built in, as a build arg

    if cmd == "build":
        for name, svc in services.items():
            if "build" in svc:
                build(name, svc)
        return
    if cmd == "up":
        net = f"{project}_default"
        if not any(n["Name"] == net for n in st["networks"].values()):
            nid = secrets.token_hex(32)
            st["networks"][nid] = {"Id": nid, "Name": net, "Labels": {LABEL: project}}
        for vname in (spec.get("volumes") or {}):
            full = f"{project}_{vname}"
            if full not in st["volumes"]:
                st["volumes"][full] = {"Name": full, "Labels": {LABEL: project}, "data": "seed"}
        for name, svc in services.items():
            if "build" in svc:
                build(name, svc)
            fake = svc.get("x-fake") or {}
            existing = [c for c in mine.values() if c["labels"].get(SVC) == name]
            if existing:
                c = existing[0]
                if c["state"] != "running":
                    start_container(state, st, c)
                continue
            cid = secrets.token_hex(32)
            bindings = {}
            for p in svc.get("ports") or []:
                ip, hp, cp = parse_port(p)
                bindings.setdefault(f"{cp}/tcp", []).append({"HostIp": ip, "HostPort": hp})
            vol = None
            for v in svc.get("volumes") or []:
                vol = f"{project}_{str(v).split(':')[0]}"
            c = {"Id": cid, "Name": f"{project}-{name}-1",
                 "labels": {**(svc.get("labels") or {}), LABEL: project, SVC: name,
                            "com.docker.compose.project.config_files": ",".join(os.path.realpath(f) for f in files)},
                 "restart": svc.get("restart", "no"),
                 "state": "created", "ports": {}, "bindings": bindings, "pid": None,
                 "role": fake.get("role", "other"), "fake": fake, "volume": vol, "image": image_of(name, svc),
                 "health": (fake.get("health") or "healthy") if "healthcheck" in svc else None,
                 "revision": next((i.get("revision", "") for i in st["images"].values()
                                   if image_of(name, svc) in i["RepoTags"]), "")}
            st["containers"][cid] = c
            mine[cid] = c
            save(state, st)  # the container exists before it starts (a cancel may come now)
            start_container(state, st, c)
        return
    if cmd in ("down", "stop"):
        for c in list(mine.values()):
            stop_container(c)
            if cmd == "down":
                del st["containers"][c["Id"]]
        if cmd == "down":
            for nid in [k for k, n in st["networks"].items() if n["Labels"].get(LABEL) == project]:
                del st["networks"][nid]
            if "-v" in rest or "--volumes" in rest:
                for vn in [k for k, v in st["volumes"].items() if v["Labels"].get(LABEL) == project]:
                    del st["volumes"][vn]
        return
    if cmd == "ps":
        for c in mine.values():
            print(c["Name"], c["state"])
        return
    if cmd == "exec":
        rest = [a for a in rest if a != "-T"]
        name, what = rest[0], rest[1:]
        c = next((c for c in mine.values() if c["labels"].get(SVC) == name), None)
        if c is None or c["state"] != "running":
            raise Err(f"service {name} is not running")
        v = st["volumes"].get(c["volume"]) if c["volume"] else None
        if v is None:
            raise Err(f"service {name} has no volume")
        if what == ["fingerprint"]:
            print(hashlib.sha256(v["data"].encode()).hexdigest())
        elif what == ["dirty"]:
            v["data"] += "+dirty"
        elif what == ["reset"]:
            v["data"] = "seed"
        else:
            raise Err(f"exec: {what} is not a command of the fake")
        return
    raise Err(f"compose {cmd}: not known to the fake")


# ------------------------------------------------------------------- docker

KINDS = {"container": "containers", "network": "networks", "volume": "volumes", "image": "images"}


def find(st, kind, ref):
    objs = st[KINDS[kind]]
    if ref in objs:
        return ref
    for k, o in objs.items():
        if o.get("Name") == ref or o.get("Name") == "/" + ref or k.startswith(ref) or ref in o.get("RepoTags", []):
            return k
    return None


def inspect_of(kind, o, st=None):
    if kind == "container":
        return c_inspect(o, st)
    return {k: v for k, v in o.items() if k != "data"}


def labels_of(kind, o):
    return o["labels"] if kind == "container" else o.get("Labels") or {}


def main_docker(state, args):
    st = load(state)
    st["calls"].append(args)
    try:
        if args[:2] == ["context", "inspect"]:
            print("unix:///fake/docker.sock")
        elif args[:1] == ["info"]:
            print("fake-daemon-id")
        elif args[:1] == ["version"]:
            print("server 0.0.0-fake")
        elif args[:1] == ["compose"]:
            compose(state, st, args[1:])
        elif args[:1] == ["ps"]:
            flt = args[args.index("--filter") + 1] if "--filter" in args else None
            for k, c in st["containers"].items():
                if flt is None or (flt.startswith("label=") and labels_match(c["labels"], flt[6:])) \
                        or (flt.startswith("volume=") and c.get("volume") == flt[7:]):
                    print(k[:12])
        elif len(args) >= 2 and args[0] in KINDS and args[1] in ("ls", "inspect", "rm"):
            kind, verb, rest = args[0], args[1], args[2:]
            if verb == "ls":
                flt = rest[rest.index("--filter") + 1].split("=", 1)[1] if "--filter" in rest else None
                for k, o in st[KINDS[kind]].items():
                    if flt is None or labels_match(labels_of(kind, o), flt):
                        print(k[:12] if kind != "volume" else k)
            elif verb == "inspect":
                out, missing = [], []
                for r in rest:
                    k = find(st, kind, r)
                    (out.append(inspect_of(kind, st[KINDS[kind]][k], st)) if k else missing.append(r))
                print(json.dumps(out))
                if missing:
                    print(f"Error: No such {kind}: {missing[0]}", file=sys.stderr)
                    save(state, st)
                    return 1
            else:
                for r in [x for x in rest if not x.startswith("-")]:
                    k = find(st, kind, r)
                    if k is None:
                        raise Err(f"No such {kind}: {r}")
                    if kind == "image" and any(c["image"] in st["images"][k]["RepoTags"] for c in st["containers"].values()):
                        raise Err(f"image {r} is used by a container")
                    if kind == "container":
                        stop_container(st["containers"][k])
                    del st[KINDS[kind]][k]
        elif args[:1] == ["rm"]:
            for r in [x for x in args[1:] if not x.startswith("-")]:
                k = find(st, "container", r)
                if k is None:
                    raise Err(f"No such container: {r}")
                stop_container(st["containers"][k])
                del st["containers"][k]
        elif args[:1] in (["stop"], ["start"]):
            for r in args[1:]:
                k = find(st, "container", r)
                if k is None:
                    raise Err(f"No such container: {r}")
                c = st["containers"][k]
                stop_container(c) if args[0] == "stop" else start_container(state, st, c)
                print(r)
        else:
            raise Err(f"the fake knows no `docker {' '.join(args[:2])}`")
    except Err as e:
        save(state, st)
        print(f"Error: {e}", file=sys.stderr)
        return 1
    save(state, st)
    return 0


# ------------------------------------------------------------------- the web container

def serve_web(state, cid):
    def me():
        return load(state)["containers"].get(cid)

    c = me()
    port = int(next(iter(c["ports"].values()))[0]["HostPort"])
    fake = c.get("fake") or {}
    project = c["labels"][LABEL]
    broken = []

    class H(http.server.BaseHTTPRequestHandler):
        def answer(self, code, body):
            b = body.encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            st = load(state)
            db_up = any(o["labels"].get(LABEL) == project and o["labels"].get(SVC) == "db" and o["state"] == "running"
                        for o in st["containers"].values())
            if self.path == "/__fake/break":
                broken.append(True)
                return self.answer(200, "broken")
            if self.path == "/__bdd/ready":
                ok = (db_up or fake.get("ignore_db")) and not broken
                return self.answer(200 if ok else 503, '{"database":"ok"}' if ok else '{"database":"down"}')
            if self.path == "/__bdd/revision":
                return self.answer(200, "0" * 40 if fake.get("wrong_revision") else c.get("revision", ""))
            if self.path == "/":
                return self.answer(200, "<html>nothing to see</html>" if fake.get("bogus")
                                   else f"<html>fake-framework-marker {fake.get('greeting', '')}</html>")
            if self.path == "/admin":
                return self.answer(200, "<html>fake-admin-marker</html>")
            return self.answer(404, "not found")

        def log_message(self, *a):
            pass

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", port), H)
    signal.signal(signal.SIGTERM, lambda *a: sys.exit(0))
    httpd.serve_forever()


def main(argv):
    if argv[:1] == ["--serve-web"]:
        return serve_web(argv[1], argv[2])
    if argv[:1] != ["--state"] or len(argv) < 3:
        print(__doc__, file=sys.stderr)
        return 2
    state = argv[1]
    with open(state + ".lock", "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        return main_docker(state, argv[2:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
