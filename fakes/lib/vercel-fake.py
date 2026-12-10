#!/usr/bin/env python3
"""A stand-in for Vercel's REST API and its deployments, for the fakes only: one HTTP server on
127.0.0.1 (inside fakes/run's wall), its whole world one JSON state file. The pack's provider
operations reach it through $BDD_VERCEL_API=http://127.0.0.1:<port>.

    vercel-fake.py --state <file> --port-file <file>      serve until killed

The state file (written by the scenario first, then by the server; read it back to judge):
  "token_sha256": the sha256 of the one token accepted (the token itself is never stored)
  "integrations": [{"id", "slug"}]          installed integration configurations
  "projects": {id: {...}}, "envs": {project id: {key: {value, type, target}}}, "stores": {...},
  "files": {sha1: base64}, "deployments": {id: {...}}, "aliases": {alias: deployment id}
  "failures": [{"method", "path", "status", "times", "after": bool}]   injected answers: the
      first matching (method, path prefix) answers `status` instead (`after`: the request is
      applied first, then the answer is an error: a lost response)
  "build_delay": seconds a deployment stays BUILDING (read at each look: lowering it ends a wait)
  "calls": [[method, path, status]]           every API call, in order
  "auth": [{"path", "ok"}]                     whether each call's token was the accepted one

A deployment's behaviour comes from its own files, as a real build would: `vercel.json` with
{"fake": {"build": "error"}} fails its build (ERROR, errorCode BUILD_FAILED, the log names it;
"log_lines": n adds n numbered lines before the error), {"fake": {"build": "canceled"}} ends it
CANCELED (with either, "once": true: only the first deployment so built fails, the next ones
are READY: a failure that does not repeat), {"fake": {"state": "QUEUED"}} (or any other state) keeps it in that state for ever,
{"fake": {"revision": "wrong"}} makes it answer another commit; the events endpoint answers the
log's last `limit` lines; `content/seed.json` holds {"items": [...]}: the seed endpoint
answers {"loaded": <how many>} (0 for none) when called with `Authorization: Bearer <the
project's BDD_SEED_KEY>`; GET <deployment>/<path> answers `public/<path>` (`/` is
`public/index.html`). Deployments are served at http://127.0.0.1:<port>/d/<id>, the permanent
address at /a/<alias>. Any DELETE answers 405 and is recorded (`deletes`).
"""
import base64
import fcntl
import hashlib
import http.server
import json
import os
import re
import sys
import time
import urllib.parse

STATE = None
PORT = None


def load():
    with open(STATE) as f:
        return json.load(f)


def save(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1, sort_keys=True)
    os.replace(tmp, STATE)


class Locked:
    def __enter__(self):
        self.f = open(STATE + ".lock", "a")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        self.st = load()
        for k in ("projects", "envs", "stores", "files", "deployments", "aliases"):
            self.st.setdefault(k, {})
        for k in ("failures", "calls", "auth", "deletes", "integrations"):
            self.st.setdefault(k, [])
        self.st.setdefault("seq", 0)
        return self.st

    def __exit__(self, *a):
        save(self.st)
        self.f.close()


def nid(st, prefix):
    st["seq"] += 1
    return f"{prefix}_{st['seq']:04d}"


def files_of(st, dep):
    out = {}
    for f in dep["files"]:
        data = st["files"].get(f["sha"])
        if data is not None:
            out[f["file"]] = base64.b64decode(data)
    return out


def fake_conf(st, dep):
    try:
        return (json.loads(files_of(st, dep).get("vercel.json", b"{}") or b"{}").get("fake") or {})
    except ValueError:
        return {"build": "error", "why": "vercel.json is not JSON"}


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

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else b""

    def do_DELETE(self):
        with Locked() as st:
            st["deletes"].append(self.path)
        self.answer(405, {"error": {"message": "the fake refuses every delete"}})

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        self.route("POST")

    def do_PATCH(self):
        self.route("PATCH")

    # -------------------------------------------------------------- deployments as served
    def served(self, method, path, raw):
        m = re.match(r"^/(d|a)/([^/]+)(/.*)?$", path)
        with Locked() as st:
            if m.group(1) == "a":
                # A switched address served a little late (stage 3b, run 221de7a7): the next
                # `alias_lag` reads of an address answer 404 DEPLOYMENT_NOT_FOUND.
                if st.get("alias_lag", 0) > 0:
                    st["alias_lag"] -= 1
                    return self.answer(404, text="The deployment could not be found on Vercel.\n\nDEPLOYMENT_NOT_FOUND")
                did = st["aliases"].get(m.group(2))
            else:
                did = m.group(2)
            dep = st["deployments"].get(did or "")
            if not dep or dep["readyState"] != "READY":
                return self.answer(404, text="DEPLOYMENT_NOT_FOUND")
            sub = m.group(3) or "/"
            proj = next((p for p in st["projects"].values() if p["id"] == dep.get("projectId")), None)
            if proj and proj.get("ssoProtection"):
                return self.answer(302, text="Protected by Vercel Authentication\nTo access this deployment")
            conf = fake_conf(st, dep)
            files = files_of(st, dep)
            if sub == "/__bdd/revision":
                return self.answer(200, text=("0" * 40) if conf.get("revision") == "wrong" else dep["env"].get("BDD_REVISION", ""))
            if sub == "/__bdd/seed" and method == "POST":
                key = (st["envs"].get(dep["projectId"]) or {}).get("BDD_SEED_KEY", {}).get("value")
                if not key or self.headers.get("Authorization") != f"Bearer {key}":
                    return self.answer(401, {"error": "the seed key is wrong"})
                try:
                    items = json.loads(files.get("content/seed.json", b"{}") or b"{}").get("items") or []
                except ValueError:
                    return self.answer(500, {"error": "content/seed.json is not JSON"})
                dep["seeded"] = len(items)
                st.setdefault("seeds", []).append({"deployment": dep["id"], "loaded": len(items)})
                return self.answer(200, {"loaded": len(items)})
            page = files.get("public/index.html" if sub == "/" else "public" + sub)
            if page is None:
                return self.answer(404, text="not found")
            text = page.decode("utf-8", "replace")
            if "{{seeded}}" in text:
                text = text.replace("{{seeded}}", str(dep.get("seeded", 0)))
            return self.answer(200, text=text)

    # -------------------------------------------------------------- the API
    def route(self, method):
        u = urllib.parse.urlsplit(self.path)
        path, q = u.path, dict(urllib.parse.parse_qsl(u.query))
        raw = self.body()
        if path.startswith(("/d/", "/a/")):
            return self.served(method, path, raw)
        auth = self.headers.get("Authorization", "")
        with Locked() as st:
            ok = auth.startswith("Bearer ") and hashlib.sha256(auth[7:].encode()).hexdigest() == st.get("token_sha256")
            st["auth"].append({"path": path, "ok": ok})
            if not ok:
                st["calls"].append([method, path, 403])
                return self.answer(403, {"error": {"code": "forbidden", "message": "Not authorized"}})
            fail = None
            for f in st["failures"]:
                if f.get("times", 1) > 0 and f.get("method", method) == method and path.startswith(f["path"]):
                    f["times"] = f.get("times", 1) - 1
                    fail = f
                    break
            if fail and not fail.get("after"):
                st["calls"].append([method, path, fail["status"]])
                return self.answer(fail["status"], {"error": {"message": f"injected {fail['status']}"}})
            status, doc = self.api(st, method, path, q, raw)
            if fail:
                st["calls"].append([method, path, fail["status"]])
                return self.answer(fail["status"], {"error": {"message": "injected after the write"}})
            st["calls"].append([method, path, status])
        return self.answer(status, doc)

    def api(self, st, method, path, q, raw):
        try:
            body = json.loads(raw or b"null")
        except ValueError:
            body = None
        m = re.match(r"^/v9/projects/([^/]+)$", path)
        if m and method == "GET":
            ref = urllib.parse.unquote(m.group(1))
            p = st["projects"].get(ref) or next((x for x in st["projects"].values() if x["name"] == ref), None)
            return (200, p) if p else (404, {"error": {"code": "not_found", "message": "Project not found"}})
        if path == "/v11/projects" and method == "POST":
            if any(x["name"] == body["name"] for x in st["projects"].values()):
                return 409, {"error": {"message": "name taken"}}
            pid = nid(st, "prj")
            # A new project of a team behind Vercel Authentication (seen 8 Dec 2026, team kavoon):
            # every deployment answers 302 until the protection is turned off.
            st["projects"][pid] = {"id": pid, "name": body["name"], "createdAt": int(time.time() * 1000), "link": None,
                                   "ssoProtection": {"deploymentType": "all_except_custom_domains"}}
            return 200, st["projects"][pid]
        m = re.match(r"^/v9/projects/([^/]+)$", path)
        if m and method == "PATCH":
            p = st["projects"].get(m.group(1))
            if not p:
                return 404, {"error": {"message": "project not found"}}
            for k in ("ssoProtection", "passwordProtection"):
                if k in body:
                    p[k] = body[k]
            return 200, p
        m = re.match(r"^/v9/projects/([^/]+)/domains$", path)
        if m:
            p = st["projects"].get(m.group(1))
            return 200, {"domains": [{"name": f"{p['name']}.vercel.app"}] if p else []}
        if path == "/v1/integrations/configurations":
            return 200, st["integrations"]
        if path == "/v1/storage/stores" and method == "GET":
            return 200, {"stores": list(st["stores"].values())}
        m = re.match(r"^/v1/integrations/integration/([^/]+)/products/([^/]+)/plans$", path)
        if m and method == "GET":
            # As Vercel answers for Neon (seen 8 Dec 2026): ids carry a version, names are the words.
            return 200, {"plans": [{"id": "free_v3", "name": "Free", "type": "subscription"},
                                   {"id": "launch_v3", "name": "Launch", "type": "subscription"},
                                   {"id": "scale_v3", "name": "Scale", "type": "subscription"}]}
        if path == "/v1/storage/stores/integration/direct" and method == "POST":
            if not isinstance(body.get("metadata"), dict) or "region" not in body["metadata"]:
                return 400, {"error": {"message": "Failed to validate metadata: metadata should have required property 'region'"}}
            if body.get("billingPlanId") not in ("free_v3", "launch_v3", "scale_v3"):
                return 400, {"error": {"message": f"Billing plan '{body.get('billingPlanId')}' not found for this product"}}
            sid = nid(st, "store")
            st["stores"][sid] = {"id": sid, "name": body["name"], "plan": body.get("billingPlanId"), "projectsMetadata": []}
            return 200, {"store": st["stores"][sid]}
        m = re.match(r"^/v1/storage/stores/([^/]+)/connections$", path)
        if m and method == "POST":
            s = st["stores"][m.group(1)]
            if any(m["projectId"] == body["projectId"] for m in s["projectsMetadata"]):
                # As Vercel answers a second connection (seen 8 Dec 2026).
                return 400, {"error": {"message": "This project is already connected to the target store"}}
            if True:
                s["projectsMetadata"].append({"id": nid(st, "spc"), "projectId": body["projectId"],
                                              "environments": body["envVarEnvironments"]})
                st["envs"].setdefault(body["projectId"], {})["DATABASE_URL"] = {
                    "value": f"postgres://u:secret-{s['id']}@db.fake/x", "type": "encrypted", "target": body["envVarEnvironments"]}
            return 200, {"ok": True}
        m = re.match(r"^/v10/projects/([^/]+)/env$", path)
        if m:
            envs = st["envs"].setdefault(m.group(1), {})
            if method == "GET":
                return 200, {"envs": [{"key": k, "type": v["type"], "target": v["target"]} for k, v in envs.items()]}
            envs[body["key"]] = {"value": body["value"], "type": body["type"], "target": body["target"]}
            return 201, {"created": {"key": body["key"]}}
        if path == "/v2/files" and method == "POST":
            digest = self.headers.get("x-vercel-digest")
            if hashlib.sha1(raw).hexdigest() != digest:
                return 400, {"error": {"message": "digest mismatch"}}
            st["files"][digest] = base64.b64encode(raw).decode()
            return 200, {}
        if path == "/v13/deployments" and method == "POST":
            missing = [f["file"] for f in body["files"] if f["sha"] not in st["files"]]
            if missing:
                return 400, {"error": {"code": "missing_files", "message": f"missing {missing}"}}
            did = nid(st, "dpl")
            dep = {"id": did, "projectId": body["project"], "name": body["name"], "target": body.get("target"),
                   "autoAssignCustomDomains": body.get("autoAssignCustomDomains"), "files": body["files"],
                   "meta": body.get("meta") or {}, "env": (body.get("build") or {}).get("env") or {},
                   "url": f"127.0.0.1:{PORT}/d/{did}", "createdAt": int(time.time() * 1000),
                   "readyState": "BUILDING"}
            st["deployments"][did] = dep
            return 200, self.dep_view(st, dep)
        m = re.match(r"^/v13/deployments/([^/]+)$", path)
        if m and method == "GET":
            dep = st["deployments"].get(m.group(1))
            return (200, self.dep_view(st, dep)) if dep else (404, {"error": {"message": "no deployment"}})
        if path == "/v6/deployments":
            since = int(q.get("since") or 0)
            deps = [self.dep_view(st, d) for d in st["deployments"].values()
                    if d["projectId"] == q.get("projectId") and d["createdAt"] >= since]
            return 200, {"deployments": deps}
        m = re.match(r"^/v3/deployments/([^/]+)/events$", path)
        if m:
            dep = st["deployments"].get(m.group(1)) or {}
            log = dep.get("log", [])
            limit = int(q.get("limit") or -1)
            return 200, [{"type": "stdout", "text": line} for line in (log[-limit:] if limit > 0 else log)]
        m = re.match(r"^/v2/deployments/([^/]+)/aliases$", path)
        if m and method == "POST":
            if m.group(1) not in st["deployments"]:
                return 404, {"error": {"message": "no deployment"}}
            st["aliases"][body["alias"]] = m.group(1)
            return 200, {"alias": body["alias"], "deploymentId": m.group(1)}
        m = re.match(r"^/v4/aliases/([^/]+)$", path)
        if m:
            did = st["aliases"].get(urllib.parse.unquote(m.group(1)))
            return (200, {"alias": m.group(1), "deploymentId": did}) if did else (404, {"error": {"message": "no alias"}})
        return 404, {"error": {"message": f"the fake has no {method} {path}"}}

    @staticmethod
    def dep_view(st, dep):
        conf = fake_conf(st, dep)
        if conf.get("state"):
            dep["readyState"] = conf["state"]
        elif dep["readyState"] == "BUILDING" and time.time() >= dep["createdAt"] / 1000 + float(st.get("build_delay", 0)):
            build = conf.get("build")
            once = f"{build}_once"  # the deployment that took a failure meant to happen once
            failing = build in ("error", "canceled") and not (conf.get("once") and st.get(once) not in (None, dep["id"]))
            if failing and conf.get("once"):
                st[once] = st.get(once) or dep["id"]
            if failing and build == "error":
                dep["readyState"] = "ERROR"
                dep["errorCode"] = "BUILD_FAILED"
                dep["errorMessage"] = "Command \"npm run build\" exited with 1"
                dep["log"] = ["Running build"] + [f"build line {i:05d} " + "." * 40 for i in range(int(conf.get("log_lines", 0)))] \
                    + [f"Error: the deploy configuration is broken ({conf.get('why', 'vercel.json')})"]
            elif failing:
                dep["readyState"] = "CANCELED"
            else:
                dep["readyState"] = "READY"
        return {k: v for k, v in dep.items() if k not in ("files",)}


def main(argv):
    global STATE, PORT
    if len(argv) != 4 or argv[0] != "--state" or argv[2] != "--port-file":
        print(__doc__, file=sys.stderr)
        return 2
    STATE = os.path.abspath(argv[1])
    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    PORT = httpd.server_address[1]
    with open(argv[3] + ".tmp", "w") as f:
        f.write(str(PORT))
    os.replace(argv[3] + ".tmp", argv[3])
    httpd.serve_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
