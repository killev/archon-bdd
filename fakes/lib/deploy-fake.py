#!/usr/bin/env python3
"""A stand-in hosting provider, for the fakes only: deployments served over HTTP on 127.0.0.1
(inside fakes/run's wall), and the tool a fake product's deploy scripts call. No REST API: the
product's own scripts are what reaches it, as a real product's scripts reach their provider.

    deploy-fake.py serve --state <folder>      serve until killed; the port in <folder>/port
    deploy-fake.py provision|deploy|promote    the tool, run by a product's ops/deploy/*.sh
    deploy-fake.py deploy --one-address        a product with no promote: the deployment replaces
                                               what the one address serves, and that address is
                                               the last line

The state folder (made by the scenario, which writes `token.sha256`):
  token.sha256                 the sha256 of the one token accepted (the token is never stored)
  port                         the server's port
  projects/<name>.json         {id, name, env: {NAME: value}}: a project, by its name
  deployments/<id>/meta.json   {project, revision, wrong}; deployments/<id>/files/ the files sent
  aliases.json                 {project name: deployment id}: what each permanent address serves
  control.json                 {"alias_lag": n}: the next n reads of a permanent address answer 404;
                               {"alias_drop": n}: the next n are closed with no answer
  calls.jsonl                  one line per tool run: {command, project, created, deployment, exit}
  spy.jsonl                    one line per tool run: whether the token is in its own argument list,
                               and in the environment or argument list of each process above it;
                               its process group and $BDD_STATE_DIR

The tool reads, as a product's script would: FAKE_TOKEN and FAKE_STATE (the credential's
variables), $BDD_STATE_DIR (its record: record.json, {name: project id}, written when it creates a
project), $BDD_SEED_KEY (provision), $BDD_REVISION (deploy), $BDD_DEPLOYMENT (promote); the
project's name from ops/deploy/name in the folder it runs in; its faults from fault.json there,
{<command>: {"exit": n, "log_lines": n, "revision": "wrong", "moves_address": true,
"prints": "nothing", "sleeps": true or <seconds>, "noop": true, "once": true}} (`noop`: promote
exits 0 and moves nothing) (`once`: only the first run of
that command on these files fails). The provider not answering (no port file: its server was never
started; or its server does not take a connection): exit 2, before the token is read, as a real
script exits when its provider is down (rc.23 E56). A token that is not the fake's: exit 2. A project of the wanted name that
the record does not hold: exit 2, the project left as it was. It never removes anything.

Served: http://127.0.0.1:<port>/d/<id>/<path> (a deployment), /a/<name>/<path> (the permanent
address): `/__bdd/revision` answers the deployment's BDD_REVISION (another commit when `wrong`);
POST `/__bdd/seed` with `Authorization: Bearer <the project's BDD_SEED_KEY>` answers
{"loaded": <items of content/seed.json>}; any other path answers public/<path> (`/` is
public/index.html, `{{seeded}}` the count the seed loaded).
"""
import fcntl
import hashlib
import http.server
import json
import os
import re
import secrets
import shutil
import socket
import sys
import time

STATE = None


def jread(path, default):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def jwrite(path, doc):
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


class Locked:
    """The state folder's lock, for every read-modify-write."""

    def __enter__(self):
        self.f = open(os.path.join(STATE, ".lock"), "a")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *a):
        self.f.close()


def append(name, doc):
    with open(os.path.join(STATE, name), "a") as f:
        f.write(json.dumps(doc, sort_keys=True) + "\n")


# ------------------------------------------------------------------- the server

class H(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def answer(self, status, doc=None, text=None):
        body = text.encode() if text is not None else json.dumps(doc if doc is not None else {}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "text/plain" if text is not None else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass

    def do_GET(self):
        self.served("GET")

    def do_POST(self):
        self.served("POST")

    def served(self, method):
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        m = re.match(r"^/(d|a)/([^/]+)(/.*)?$", self.path.split("?")[0])
        if not m:
            return self.answer(404, text="not found")
        with Locked():
            if m.group(1) == "a":
                ctl = jread(os.path.join(STATE, "control.json"), {})
                if ctl.get("alias_drop", 0) > 0:
                    ctl["alias_drop"] -= 1
                    jwrite(os.path.join(STATE, "control.json"), ctl)
                    self.close_connection = True
                    return
                if ctl.get("alias_lag", 0) > 0:
                    ctl["alias_lag"] -= 1
                    jwrite(os.path.join(STATE, "control.json"), ctl)
                    return self.answer(404, text="DEPLOYMENT_NOT_FOUND")
                did = jread(os.path.join(STATE, "aliases.json"), {}).get(m.group(2))
            else:
                did = m.group(2)
            ddir = os.path.join(STATE, "deployments", os.path.basename(did or "-"))
            meta = jread(os.path.join(ddir, "meta.json"), None)
            if not did or meta is None:
                return self.answer(404, text="DEPLOYMENT_NOT_FOUND")
            files = os.path.join(ddir, "files")
            sub = m.group(3) or "/"
            if sub == "/__bdd/revision":
                return self.answer(200, text=("0" * 40) if meta.get("wrong") else meta.get("revision", ""))
            if sub == "/__bdd/seed" and method == "POST":
                proj = jread(os.path.join(STATE, "projects", f"{meta['project']}.json"), {})
                key = (proj.get("env") or {}).get("BDD_SEED_KEY")
                if not key or self.headers.get("Authorization") != f"Bearer {key}":
                    return self.answer(401, {"error": "the seed key is wrong"})
                items = (jread(os.path.join(files, "content", "seed.json"), {}) or {}).get("items") or []
                meta["seeded"] = len(items)
                jwrite(os.path.join(ddir, "meta.json"), meta)
                return self.answer(200, {"loaded": len(items)})
            page = os.path.join(files, "public", "index.html" if sub == "/" else sub.lstrip("/"))
            if ".." in sub.split("/") or not os.path.isfile(page):
                return self.answer(404, text="not found")
            text = open(page, encoding="utf-8", errors="replace").read()
            return self.answer(200, text=text.replace("{{seeded}}", str(meta.get("seeded", 0))))


def serve(folder):
    global STATE
    STATE = os.path.abspath(folder)
    for d in ("projects", "deployments"):
        os.makedirs(os.path.join(STATE, d), exist_ok=True)
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    with open(os.path.join(STATE, "port.tmp"), "w") as f:
        f.write(str(httpd.server_address[1]))
    os.replace(os.path.join(STATE, "port.tmp"), os.path.join(STATE, "port"))
    httpd.serve_forever()
    return 0


# ------------------------------------------------------------------- the tool

def _spy(command, token):
    """Whether the token is in this tool's own argument list, and in the environment or argument
    list of each process above it (the script's bash, then the pack's own process)."""
    chain, pid = [], os.getppid()
    for _ in range(6):
        if pid <= 1:
            break
        try:
            cmd = open(f"/proc/{pid}/cmdline", "rb").read()
            env = open(f"/proc/{pid}/environ", "rb").read()
            ppid = int(open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
        chain.append({"cmd": cmd.replace(b"\0", b" ").decode("utf-8", "replace")[:300],
                      "env_has": token.encode() in env, "argv_has": token.encode() in cmd})
        pid = ppid
    append("spy.jsonl", {"command": command, "argv_has": token in " ".join(sys.argv), "chain": chain,
                         "pgid": os.getpgid(0), "state_dir": os.environ.get("BDD_STATE_DIR", "")})


def jread_text(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return ""


def answering(port):
    """Whether the stand-in provider's server takes a connection on 127.0.0.1:<port>."""
    if not port.isdigit():
        return False
    try:
        socket.create_connection(("127.0.0.1", int(port)), timeout=3).close()
        return True
    except OSError:
        return False


def tool(command, one_address=False):
    global STATE
    token, STATE = os.environ.get("FAKE_TOKEN", ""), os.environ.get("FAKE_STATE", "")
    if not STATE or not os.path.isdir(STATE):
        print("FAKE_STATE names no state folder", file=sys.stderr)
        return 2
    _spy(command, token)
    port = jread_text(os.path.join(STATE, "port"))
    if not answering(port):
        print(f"the stand-in provider does not answer ({'its server is down' if port else 'no server was started'}): "
              "nothing in the files can mend it", file=sys.stderr)
        append("calls.jsonl", {"command": command, "exit": 2, "why": "down"})
        return 2
    want = open(os.path.join(STATE, "token.sha256")).read().strip()
    if hashlib.sha256(token.encode()).hexdigest() != want:
        print("the provider refused the credential (401)", file=sys.stderr)
        append("calls.jsonl", {"command": command, "exit": 2, "why": "token"})
        return 2
    fault = (jread("fault.json", {}) or {}).get(command) or {}
    if fault.get("once"):
        key = command + ":" + hashlib.sha256(open("fault.json", "rb").read()).hexdigest()
        with Locked():
            seen = jread(os.path.join(STATE, "once.json"), {})
            first = key not in seen
            seen[key] = True
            jwrite(os.path.join(STATE, "once.json"), seen)
        if not first:
            fault = {}
    if fault.get("sleeps"):
        time.sleep(3600 if fault["sleeps"] is True else float(fault["sleeps"]))
    if fault.get("exit"):
        for i in range(int(fault.get("log_lines", 0))):
            print(f"build line {i:05d} " + "." * 40, file=sys.stderr)
        print(f"Error: {command} failed as fault.json says", file=sys.stderr)
        append("calls.jsonl", {"command": command, "exit": int(fault["exit"]), "why": "fault"})
        return int(fault["exit"])
    name = open(os.path.join("ops", "deploy", "name")).read().strip()
    record_path = os.path.join(os.environ["BDD_STATE_DIR"], "record.json")
    record = jread(record_path, {})
    permanent = f"http://127.0.0.1:{port}/a/{name}"
    proj_path = os.path.join(STATE, "projects", f"{name}.json")
    with Locked():
        proj = jread(proj_path, None)
        if command == "provision":
            created = False
            if proj is not None and record.get(name) != proj.get("id"):
                print(f"the name {name} is taken by a project this product did not create: not adopted, not changed",
                      file=sys.stderr)
                append("calls.jsonl", {"command": command, "project": name, "exit": 2, "why": "taken"})
                return 2
            if proj is None:
                proj = {"id": "prj_" + secrets.token_hex(6), "name": name, "env": {}}
                record[name] = proj["id"]
                jwrite(record_path, record)  # the id, recorded when it is created
                created = True
            key = os.environ.get("BDD_SEED_KEY")
            if key and proj["env"].get("BDD_SEED_KEY") != key:
                proj["env"]["BDD_SEED_KEY"] = key
            if created or key:
                jwrite(proj_path, proj)
            append("calls.jsonl", {"command": command, "project": name, "created": created, "exit": 0})
            print(f"project {name}: {'created' if created else 'found again'}")
            print(permanent)
            return 0
        if proj is None or record.get(name) != proj.get("id"):
            print(f"the project {name} is not this product's: provision first", file=sys.stderr)
            return 1
        aliases = jread(os.path.join(STATE, "aliases.json"), {})
        if command == "deploy":
            did = "dpl_" + secrets.token_hex(6)
            ddir = os.path.join(STATE, "deployments", did)
            shutil.copytree(".", os.path.join(ddir, "files"), symlinks=True)
            jwrite(os.path.join(ddir, "meta.json"), {"project": name, "revision": os.environ.get("BDD_REVISION", ""),
                                                     "wrong": fault.get("revision") == "wrong"})
            if fault.get("moves_address") or one_address:
                aliases[name] = did
                jwrite(os.path.join(STATE, "aliases.json"), aliases)
            append("calls.jsonl", {"command": command, "project": name, "deployment": did, "exit": 0,
                                   "revision": os.environ.get("BDD_REVISION", "")})
            if fault.get("prints") == "nothing":
                return 0
            print(f"deployed {did}")
            print(permanent if one_address else f"http://127.0.0.1:{port}/d/{did}")
            return 0
        m = re.match(r"^http://127\.0\.0\.1:\d+/d/([^/]+)$", os.environ.get("BDD_DEPLOYMENT", ""))
        meta = jread(os.path.join(STATE, "deployments", m.group(1), "meta.json"), None) if m else None
        if not meta or meta.get("project") != name:
            print(f"{os.environ.get('BDD_DEPLOYMENT')} is no deployment of {name}", file=sys.stderr)
            return 1
        if not fault.get("noop"):
            aliases[name] = m.group(1)
            jwrite(os.path.join(STATE, "aliases.json"), aliases)
        append("calls.jsonl", {"command": command, "project": name, "deployment": m.group(1), "exit": 0})
        if fault.get("prints") == "nothing":
            return 0
        print(permanent)
        return 0


def main(argv):
    if len(argv) == 3 and argv[0] == "serve" and argv[1] == "--state":
        return serve(argv[2])
    if len(argv) == 1 and argv[0] in ("provision", "deploy", "promote"):
        return tool(argv[0])
    if argv == ["deploy", "--one-address"]:
        return tool("deploy", one_address=True)
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
