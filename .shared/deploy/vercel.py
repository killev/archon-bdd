#!/usr/bin/env python3
"""The pack's provider operations on Vercel: the only code that holds the deploy token.

Product code never sees the token: the build runs on Vercel, the seed runs inside the deployment,
and this file starts no program with it. It is read as data from ~/.bdd-pack/deploy.env
(`VERCEL_TOKEN=`, `VERCEL_TEAM=`, default team `kavoon`); it is a file, never an environment
value. It is sent only in the Authorization header of a call to Vercel's REST
API (urllib, no redirect followed: a redirect would carry the header elsewhere), never put in an
environment, an argument list, a file or any output. Everything printed passes through a
redaction of every secret value this file read (the token, the seed key) and of every URL
credential. There is no delete operation: nothing here removes a project, a deployment, a
resource or a variable.

Operations (from the product's checkout; one JSON document on stdout; exit 0 when `ok`, 1 when
not, 2 when refused before anything was done). Each is bound to the product (the checkout's
repository, `--repo host/owner/name`), its team and project as recorded by provision, and a
phase: provision only in `provision`, alias only in `snapshot`, the others in `rehearsal` or
`snapshot`.

  vercel.py provision --repo R --phase provision
      Look up the project by its recorded id, else by the wished name (app.yaml `deploy.project`):
      create it only when missing, never adopt a name the pack did not create (a taken name gets
      a suffix of the product's own), with no Git repository linked (no Git auto-deploy). Then
      each resource of `deploy.resources` (an integration store, found by recorded id or name,
      created and connected when missing), each name of `deploy.secret_names` the project lacks
      after that (a random value, kept only by Vercel), and the seed key (`BDD_SEED_KEY`, also
      kept in this machine's product folder). Writes the ids and the permanent address to
      docs/pack/deploy.json (no secret) and to the ledger; lists what it created. A create is preceded
      by an intent in the ledger, so a crash after it is found again, not created twice.
  vercel.py deploy <sha> --repo R --phase P --key <attempt key>
      Upload the files of commit <sha> (`git archive`: tracked files only; a link is refused) and
      create a production deployment of them that takes no domain (`autoAssignCustomDomains:
      false`), with BDD_REVISION=<sha> for its build. One deployment per key: run again (a crash,
      a resume), it finds the one it made (by the ledger, else by its `bddKey` meta) and waits for
      it. Prints its id, URL and state; a build error, or a build not finished in time, is
      `build` (repairable, with the end of the build log); a deployment canceled, or one the
      provider never started building in time, is `provider`.
  vercel.py revision <url> --sha <sha> --repo R --phase P
      The deployment at <url> (one this product's ledger records, or its permanent address)
      answers app.yaml's `revision` with exactly <sha>; else `revision` (repairable).
  vercel.py seed <url> --sha <sha> --repo R --phase P
      Only after the revision check: POST app.yaml's `deploy.seed.endpoint` with the seed key; the
      answer must be JSON with `loaded` > 0, else `seed` (repairable).
  vercel.py alias <url> --repo R --phase snapshot
      Point the permanent address at the deployment <url> names, then read it back: the address
      answers that deployment's commit. A failure is `alias` (stops the run).
  vercel.py status --repo R
      The project, the permanent address and the deployment it serves.

Failure classes: `build`, `revision`, `seed`, `probe`, `script` (a request the provider calls
invalid, 400 or 422; a tree too large or holding a link): what a change of the product's files
can mend, repairable; `auth` (401, 403), `quota` (402, 429), `provider` (an outage, a 5xx, no
answer, a deployment canceled or never started), `token` (no or a refused credential file),
`alias`, `config` (any other 4xx, such as 404 or 409; the product not provisioned): no change of
code mends them; they stop the run, the reason on the issue.

The API is https://api.vercel.com; $BDD_VERCEL_API replaces it only with http://127.0.0.1:<port>
or http://localhost:<port> (a fake on this machine). $BDD_DEPLOY_ENV names another credential file
for the fakes.
"""
import hashlib
import io
import json
import os
import re
import secrets
import stat
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.parse
import urllib.request

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
GATES = os.path.join(os.path.dirname(HERE), "gates")
sys.path.insert(0, HERE)
sys.path.insert(0, GATES)

import yaml  # noqa: E402

import appform  # noqa: E402
import safe  # noqa: E402
import state  # noqa: E402

APP_YAML = "docs/architecture/app.yaml"
PACK = "docs/pack"  # the pack's own records, written only by its scripts
DEPLOY_JSON = f"{PACK}/deploy.json"
SETTINGS = (yaml.safe_load(open(os.path.join(GATES, "settings.yaml"))) or {}).get("deploy") or {}
SHA = re.compile(r"^[0-9a-f]{40}$")
SEED_ENV = "BDD_SEED_KEY"
PHASES = {"provision": {"provision"}, "deploy": {"rehearsal", "snapshot"}, "revision": {"rehearsal", "snapshot"},
          "seed": {"rehearsal", "snapshot"}, "alias": {"snapshot"}, "status": None}
REPAIRABLE = {"build", "revision", "seed", "probe", "script"}
MAX_UPLOAD = 512 * 1024 * 1024


class Failed(Exception):
    """An operation failed: `cls` is its class, the message why (redacted before it is shown)."""

    def __init__(self, cls, message, **extra):
        super().__init__(message)
        self.cls = cls
        self.extra = extra


class Refused(Exception):
    """Refused before anything was done."""


# ------------------------------------------------------------------- the credential, as data

def _credential_path():
    p = os.environ.get("BDD_DEPLOY_ENV")
    return os.path.abspath(p) if p else os.path.join(safe.real_home(), ".bdd-pack", "deploy.env")


def billing_plan(api, integration, wished):
    """The provider's id of the plan an architecture names, by id or by name (`free` is Neon's
    `free_v3`): read from the integration's product, never guessed. None of them: a config stop
    naming the plans there are."""
    _, got = api.call("GET", f"/v1/integrations/integration/{integration}/products/{integration}/plans")
    plans = (got or {}).get("plans") if isinstance(got, dict) else got
    plans = plans or []
    w = str(wished).strip().lower()
    for p in plans:
        if str(p.get("id", "")).lower() == w or str(p.get("name", "")).lower() == w:
            return p["id"]
    raise Failed("config", f"the {integration} plan {wished!r} is none of its plans: "
                           + ", ".join(f"{p.get('id')} ({p.get('name')})" for p in plans))


def credentials():
    """{"token", "team"} from the credential file (a file, never an environment value)."""
    api_base()  # a fake's transport is refused before any credential is read for it
    path = _credential_path()
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read(64 * 1024)
    except FileNotFoundError:
        raise Failed("token", f"no credential file at {path} (bin/deploy-token writes it)")
    except OSError as e:
        raise Failed("token", f"the credential file cannot be read: {e.strerror}")
    values = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export "):].strip()
        k, eq, v = line.partition("=")
        if eq and re.match(r"^[A-Z_][A-Z0-9_]*$", k.strip()):
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in "'\"":
                v = v[1:-1]
            values[k.strip()] = v
    token = values.get("VERCEL_TOKEN", "")
    if not token:
        raise Failed("token", "the credential file holds no VERCEL_TOKEN")
    team = values.get("VERCEL_TEAM") or "kavoon"
    if not re.match(r"^[A-Za-z0-9_-]{1,100}$", team):
        raise Failed("config", "VERCEL_TEAM in the credential file is not a team slug")
    return {"token": token, "team": team}


# ------------------------------------------------------------------- HTTP, no redirect

class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # a redirect is an answer, never followed: it would carry the header elsewhere


# No proxy either: the header goes to the API's own host, never through a proxy the environment names.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)


def api_base():
    b = os.environ.get("BDD_VERCEL_API")
    if not b:
        return "https://api.vercel.com", False
    u = urllib.parse.urlsplit(b)
    if u.scheme != "http" or u.hostname not in ("127.0.0.1", "localhost") or not u.port or u.path not in ("", "/") \
            or u.username or u.password or u.query:
        raise Refused("$BDD_VERCEL_API may name only http://127.0.0.1:<port> (a fake on this machine)")
    if not os.environ.get("BDD_DEPLOY_ENV"):
        # The real credential never goes over plain HTTP: the fake's transport takes the fake's file.
        raise Refused("$BDD_VERCEL_API (a fake) is used only with $BDD_DEPLOY_ENV (the fake's credential), never the real one")
    return f"http://{u.hostname}:{u.port}", True


def http(method, url, body=None, headers=None, timeout=None):
    """(status, bytes) of one call; (None, why) when there was no answer."""
    data = body if isinstance(body, (bytes, type(None))) else json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    if isinstance(body, (dict, list)):
        req.add_header("Content-Type", "application/json")
    try:
        with _OPENER.open(req, timeout=timeout or int(SETTINGS.get("http_seconds", 60))) as r:
            return r.status, r.read(16 * 1024 * 1024)
    except urllib.error.HTTPError as e:
        return e.code, e.read(1024 * 1024)
    except (urllib.error.URLError, OSError, ValueError) as e:
        return None, str(getattr(e, "reason", e)).encode()


def http_class(status):
    if status is None:
        return "provider"
    if status in (401, 403):
        return "auth"
    if status in (402, 429):
        return "quota"
    if status >= 500:
        return "provider"
    # Only a request the provider calls invalid is the product's to mend (C15: 400). Any other
    # answer (404: the project gone or not ours; 409: the project being transferred) is no code's.
    if status in (400, 422):
        return "script"
    return "config"


class Api:
    """Vercel's REST API for one team, the token in the Authorization header only."""

    def __init__(self, cred):
        self._token = cred["token"]
        self.team = cred["team"]
        self.base, self.local = api_base()

    def call(self, method, path, body=None, query=None, raw=None, headers=None, ok=(200, 201)):
        if method not in ("GET", "POST", "PATCH"):
            raise Refused(f"{method}: the provider operations never delete or replace")
        q = dict(query or {})
        q["slug"] = self.team
        url = f"{self.base}{path}?{urllib.parse.urlencode(q)}"
        h = {"Authorization": f"Bearer {self._token}", **(headers or {})}
        status, data = http(method, url, raw if raw is not None else body, h)
        try:
            doc = json.loads(data or b"null")
        except ValueError:
            doc = None
        if status in ok:
            return status, doc
        if status == 404 and 404 in ok:
            return status, doc
        msg = ""
        if isinstance(doc, dict):
            err = doc.get("error")
            msg = err.get("message", "") if isinstance(err, dict) else str(err or "")
        raise Failed(http_class(status), f"{method} {path}: {status or 'no answer'} {msg or (data or b'')[:300].decode('utf-8', 'replace')}",
                     status=status)


# ------------------------------------------------------------------- the product

def app_doc(root="."):
    p = os.path.join(root, APP_YAML)
    if os.path.islink(p) or not os.path.isfile(p):
        raise Failed("config", f"{APP_YAML} is missing or a link")
    doc = yaml.safe_load(open(p))
    if not isinstance(doc, dict) or appform.version(doc) != 2:
        raise Failed("config", f"{APP_YAML} is not version 2")
    deploy = doc.get("deploy")
    if not isinstance(deploy, dict):
        raise Failed("config", f"{APP_YAML} names no deploy target")
    problems = []
    appform.deploy_problems(deploy, problems, root)
    if problems:
        raise Failed("config", "; ".join(problems))
    return doc


def ledger(d):
    return state.read_json(d, "provider.json", {})


def save_ledger(d, led):
    state.write_json(d, "provider.json", led)


def seed_key(d, create=False):
    p = os.path.join(d, "seed.key")
    try:
        fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)
        with os.fdopen(fd) as f:
            st = os.fstat(f.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_mode & 0o077:
                raise Failed("config", "the seed key file must be a regular file, mode 600")
            return f.read().strip()
    except FileNotFoundError:
        if not create:
            return None
    key = secrets.token_hex(32)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(key + "\n")
    return key


def write_deploy_json(record):
    """docs/pack/deploy.json, replaced whole through a docs/ and a docs/pack/ that are no links (each
    made when it is missing; a link is never followed)."""
    for folder in ("docs", PACK):
        if not os.path.lexists(folder):
            os.mkdir(folder)
        if os.path.islink(folder) or not os.path.isdir(folder):
            raise Failed("config", f"{folder}/ is a link or not a folder")
    if os.path.lexists(DEPLOY_JSON) and (os.path.islink(DEPLOY_JSON) or not os.path.isfile(DEPLOY_JSON)):
        raise Failed("config", f"{DEPLOY_JSON} is a link or not a regular file")
    top = os.open("docs", os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        dfd = os.open(os.path.basename(PACK), os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=top)
    finally:
        os.close(top)
    try:
        tmp = f".deploy.json.{os.getpid()}.tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | os.O_NOFOLLOW, 0o644, dir_fd=dfd)
        with os.fdopen(fd, "w") as f:
            json.dump(record, f, indent=2, sort_keys=True)
            f.write("\n")
        os.replace(tmp, os.path.basename(DEPLOY_JSON), src_dir_fd=dfd, dst_dir_fd=dfd)
    finally:
        os.close(dfd)


def _git_env():
    return {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "HOME": os.environ.get("TMPDIR") or "/tmp",
            "LANG": "C", "GIT_CONFIG_NOSYSTEM": "1"}


def committed_deploy_json():
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "show", f"HEAD:{DEPLOY_JSON}"],
                       capture_output=True, text=True, timeout=60, env=_git_env())
    if p.returncode:
        return None
    try:
        return json.loads(p.stdout)
    except ValueError:
        return None


def bound(d, team=None):
    """The ledger, checked against docs/pack/deploy.json in the checkout (the record provision wrote) and
    against the credential's team."""
    led = ledger(d)
    rec = led.get("record")
    if not rec or not (led.get("project") or {}).get("id"):
        raise Failed("config", "this product has no provisioned project on this machine: provision first")
    try:
        here = json.load(open(DEPLOY_JSON)) if not os.path.islink(DEPLOY_JSON) else None
    except (OSError, ValueError):
        here = None
    if here != rec:
        raise Failed("config", f"{DEPLOY_JSON} is not what provision recorded (it is written by provision only)")
    if team is not None and led.get("team") != team:
        raise Failed("config", f"the product was provisioned in team {led.get('team')}, the credential names {team}")
    return led


def url_of(local, host_or_url):
    v = str(host_or_url or "")
    if "://" in v:
        return v.rstrip("/")
    return f"{'http' if local else 'https'}://{v}".rstrip("/")


def known_url(local, led, url):
    """The url, when it is the permanent address or a deployment the ledger records; else refused."""
    u = urllib.parse.urlsplit(url)
    if u.username or u.password or u.query or u.fragment:
        raise Refused(f"{url!r} carries credentials, a query or a fragment")
    if u.scheme != "https" and not (local and u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost")):
        raise Refused(f"{url!r} is not an https address")
    url = url.rstrip("/")
    if url == led.get("url"):
        return url, None
    for key, dep in (led.get("deployments") or {}).items():
        if dep.get("url") == url:
            return url, dep
    raise Refused(f"{url} is neither this product's permanent address nor a deployment it made")


# ------------------------------------------------------------------- provision

def find_project(api, ref):
    st, doc = api.call("GET", f"/v9/projects/{urllib.parse.quote(ref, safe='')}", ok=(200, 404))
    return doc if st == 200 else None


def provision(d, repo):
    doc = app_doc()
    deploy = doc["deploy"]
    cred = credentials()
    api = Api(cred)
    led = ledger(d)
    if led.get("team") and led["team"] != api.team:
        raise Failed("config", f"the product was provisioned in team {led['team']}, not {api.team}")
    led["team"] = api.team
    created, generated = [], []
    committed = committed_deploy_json() or {}
    known_id = (led.get("project") or {}).get("id") or ((committed.get("project") or {}).get("id")
                                                         if committed.get("team") == api.team else None)
    project = find_project(api, known_id) if known_id else None
    claimed = (led.get("project") or committed.get("project") or {}).get("name")
    if project is not None and claimed and project.get("name") != claimed:
        raise Failed("config", f"the recorded project {known_id} is named {project.get('name')}, not {claimed}: not adopted")
    if known_id and project is None:
        led.pop("project", None)  # recorded, and gone: created again below
    if project is None:
        wished = deploy["project"]
        suffix = hashlib.sha256(repo.encode()).hexdigest()[:4]
        for name in (wished, f"{wished}-bdd-{suffix}"):
            intent = (led.get("intent") or {}).get(name)
            found = find_project(api, name)
            if found is not None:
                ours = intent is not None and found.get("createdAt", 0) >= intent["at"] * 1000 - 5000
                if ours:
                    project = found
                    break
                continue  # a project of that name the pack did not make: never adopted
            led.setdefault("intent", {})[name] = {"at": state.now()}
            save_ledger(d, led)
            _, project = api.call("POST", "/v11/projects", body={"name": name})
            created.append(f"project {name} ({project.get('id')})")
            break
        if project is None:
            raise Failed("config", f"the project names {wished} and {wished}-bdd-{suffix} are taken by projects "
                                   "the pack did not create: choose another deploy.project")
    if project.get("link"):
        raise Failed("config", f"the project {project.get('name')} is linked to a Git repository: the test "
                               "environment deploys only what the pack sends (no Git auto-deploy)")
    pid = project["id"]
    led["project"] = {"id": pid, "name": project["name"]}
    # The test environment is public (the architecture's answer; deployment protection with an
    # automation bypass is not supported yet, plan question 4.12): a team that protects new
    # projects with Vercel Authentication answers every deployment of it with 302, so the
    # factory's own test project has that protection turned off.
    _, full = api.call("GET", f"/v9/projects/{pid}")
    if (full or {}).get("ssoProtection") or (full or {}).get("passwordProtection"):
        api.call("PATCH", f"/v9/projects/{pid}", body={"ssoProtection": None, "passwordProtection": None})
    for k in [k for k in (led.get("intent") or {}) if not k.startswith("store:")]:
        led["intent"].pop(k)  # recorded: an intent never adopts anything again
    save_ledger(d, led)

    # resources: integration stores, found by recorded id or name, connected to the project
    res_records = []
    if deploy.get("resources"):
        _, confs = api.call("GET", "/v1/integrations/configurations", query={"view": "account"})
        confs = confs if isinstance(confs, list) else (confs or {}).get("configurations") or []
        _, stores = api.call("GET", "/v1/storage/stores")
        stores = (stores or {}).get("stores") or []
        for r in deploy["resources"]:
            name = f"{project['name']}-{r['id']}"
            rec = (led.get("resources") or {}).get(r["id"]) or {}
            store = next((s for s in stores if s.get("id") == rec.get("store_id")), None) if rec.get("store_id") else None
            if store is None:
                store = next((s for s in stores if s.get("name") == name and (led.get("intent") or {}).get(f"store:{name}")), None)
            if store is None:
                if any(s.get("name") == name for s in stores):
                    raise Failed("config", f"a store named {name} exists and the pack did not create it: never adopted")
                conf = next((c for c in confs if c.get("slug") == r["integration"]), None)
                if conf is None:
                    raise Failed("config", f"the {r['integration']} integration is not installed in team {api.team}: "
                                           "install it once (an owner's step), then run again")
                plan = billing_plan(api, r["integration"], r["plan"])
                # Where the store lives: the resource's own region, else the project's functions'
                # (a database beside the code that calls it), else Vercel's default.
                region = r.get("region") or project.get("serverlessFunctionRegion") or "iad1"
                led.setdefault("intent", {})[f"store:{name}"] = {"at": state.now()}
                save_ledger(d, led)
                _, store = api.call("POST", "/v1/storage/stores/integration/direct", body={
                    "name": name, "integrationConfigurationId": conf["id"],
                    "integrationProductIdOrSlug": r["integration"], "billingPlanId": plan,
                    "metadata": {"region": region, "auth": False}})
                store = (store or {}).get("store") or store
                created.append(f"{r['integration']} store {name} ({store.get('id')}, plan {r['plan']})")
            # Vercel lists a store's projects in projectsMetadata[].projectId (seen 8 Dec 2026).
            if pid not in {m.get("projectId") for m in (store.get("projectsMetadata") or [])}:
                api.call("POST", f"/v1/storage/stores/{store['id']}/connections",
                         body={"projectId": pid, "envVarEnvironments": ["production", "preview"]})
            led.setdefault("resources", {})[r["id"]] = {"store_id": store["id"], "name": name}
            (led.get("intent") or {}).pop(f"store:{name}", None)
            save_ledger(d, led)
            res_records.append({"id": r["id"], "integration": r["integration"], "store": store["id"]})

    # secret names the project still lacks: a random value, kept only by the provider
    _, envs = api.call("GET", f"/v10/projects/{pid}/env")
    have = {e.get("key") for e in ((envs or {}).get("envs") or [])}
    for n in deploy.get("secret_names") or []:
        if n not in have:
            api.call("POST", f"/v10/projects/{pid}/env", query={"upsert": "true"}, body={
                "key": n, "value": secrets.token_urlsafe(32), "type": "encrypted", "target": ["production", "preview"]})
            generated.append(n)
            led.setdefault("generated", [])
            if n not in led["generated"]:
                led["generated"].append(n)
    if deploy.get("seed"):
        key = seed_key(d)
        if key is None or SEED_ENV not in have:
            if key is None:
                key = seed_key(d, create=True)
            api.call("POST", f"/v10/projects/{pid}/env", query={"upsert": "true"}, body={
                "key": SEED_ENV, "value": key, "type": "encrypted", "target": ["production", "preview"]})
            generated.append(SEED_ENV)

    # the permanent address: the project's own vercel.app domain
    if not led.get("alias"):
        _, doms = api.call("GET", f"/v9/projects/{pid}/domains")
        names = [x.get("name") for x in ((doms or {}).get("domains") or []) if str(x.get("name", "")).endswith(".vercel.app")]
        led["alias"] = names[0] if names else f"{project['name']}.vercel.app"
    if api.local:
        led["url"] = f"{api.base}/a/{led['alias']}"
    else:
        led["url"] = f"https://{led['alias']}"
    record = {"provider": "vercel", "team": api.team, "project": {"id": pid, "name": project["name"]},
              "url": led["url"], "resources": res_records, "secret_names": list(deploy.get("secret_names") or []),
              "git_auto_deploy": False}
    led["record"] = record
    save_ledger(d, led)
    write_deploy_json(record)
    return {"ok": True, "project": record["project"], "url": record["url"], "created": created,
            "generated": generated, "resources": res_records}


# ------------------------------------------------------------------- deploy

def archive(sha):
    """[(path, bytes, sha1)] of the commit's tracked files, by git archive; a link is refused."""
    if not SHA.match(sha or ""):
        raise Refused(f"{sha!r} is not a 40-character commit")
    p = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.fsmonitor=false", "archive",
                        "--format=tar", sha], capture_output=True, timeout=600, env=_git_env())
    if p.returncode:
        raise Failed("config", f"git archive {sha[:12]}: {p.stderr.decode('utf-8', 'replace').strip()[-300:]}")
    if len(p.stdout) > MAX_UPLOAD:
        raise Failed("script", f"the tree at {sha[:12]} is larger than {MAX_UPLOAD >> 20} MB")
    out = []
    with tarfile.open(fileobj=io.BytesIO(p.stdout), mode="r:") as t:
        for m in t.getmembers():
            name = m.name
            if name.startswith("/") or ".." in name.split("/"):
                raise Failed("script", f"the tree names {name!r}")
            if m.isdir() or name == "pax_global_header":
                continue
            if m.issym() or m.islnk():
                raise Failed("script", f"the tree holds a link at {name}: the deployment is sent as files")
            if not m.isfile():
                continue
            data = t.extractfile(m).read()
            out.append((name, data, hashlib.sha1(data).hexdigest()))
    return out


def wait_ready(api, dep_id):
    end = time.monotonic() + int(SETTINGS.get("build_seconds", 1500))
    poll = float(os.environ.get("BDD_DEPLOY_POLL_SECONDS") or SETTINGS.get("poll_seconds", 3))
    while True:
        _, doc = api.call("GET", f"/v13/deployments/{dep_id}")
        rs = (doc or {}).get("readyState") or (doc or {}).get("status")
        if rs in ("READY", "ERROR", "CANCELED"):
            return doc
        if time.monotonic() > end:
            limit = SETTINGS.get("build_seconds", 1500)
            if rs == "BUILDING":
                raise Failed("build", f"the deployment {dep_id} did not finish building within {limit} s")
            # Still QUEUED, BLOCKED or INITIALIZING (C16): the provider never built it.
            raise Failed("provider", f"the deployment {dep_id} was still {rs or 'not started'} after {limit} s: "
                                     "the provider did not start its build")
        time.sleep(poll)


def build_log(api, dep_id):
    try:
        _, ev = api.call("GET", f"/v3/deployments/{dep_id}/events", query={"limit": "400", "direction": "backward"})
    except Failed:
        return ""
    lines = [str((e.get("payload") or {}).get("text") or e.get("text") or "") for e in (ev or []) if isinstance(e, dict)]
    return "\n".join(x for x in lines if x)[-10000:]


def deploy(d, sha, key):
    if not re.match(r"^[A-Za-z0-9:._-]{1,200}$", key or ""):
        raise Refused("--key names the attempt: letters, digits, : . _ -")
    cred = credentials()
    api = Api(cred)
    led = bound(d, api.team)
    pid, pname = led["project"]["id"], led["project"]["name"]
    deps = led.setdefault("deployments", {})
    rec = deps.get(key)
    if rec and rec.get("sha") != sha:
        raise Refused(f"attempt {key} deployed {rec.get('sha')}, not {sha}")
    dep = None
    if rec and rec.get("id"):
        _, dep = api.call("GET", f"/v13/deployments/{rec['id']}")
    elif rec and rec.get("intent_at"):
        # A create whose answer was not recorded (a crash): found again by its meta, not made twice.
        _, listed = api.call("GET", "/v6/deployments", query={"projectId": pid, "since": str(int(rec["intent_at"] * 1000) - 5000)})
        for x in (listed or {}).get("deployments") or []:
            if (x.get("state") or x.get("readyState")) == "CANCELED":
                continue
            if (x.get("meta") or {}).get("bddKey") == key and (x.get("meta") or {}).get("bddSha") == sha:
                dep = x
                break
    if dep is not None and (dep.get("readyState") or dep.get("state") or dep.get("status")) == "CANCELED":
        # One deployment per key, except one that was canceled: the provider or a person ended it,
        # so a run again on the same files deploys anew instead of stopping on it for ever.
        dep = None
    if dep is None:
        files = archive(sha)
        for path, data, digest in files:
            api.call("POST", "/v2/files", raw=data, headers={"Content-Type": "application/octet-stream",
                                                             "x-vercel-digest": digest, "Content-Length": str(len(data))})
        deps[key] = {"sha": sha, "intent_at": state.now(), "id": None, "url": None}
        save_ledger(d, led)
        _, dep = api.call("POST", "/v13/deployments", query={"skipAutoDetectionConfirmation": "1"}, body={
            "name": pname, "project": pid, "target": "production", "autoAssignCustomDomains": False,
            "files": [{"file": p, "sha": h, "size": len(b)} for p, b, h in files],
            "meta": {"bddSha": sha, "bddKey": key}, "build": {"env": {"BDD_REVISION": sha}}, "env": {"BDD_REVISION": sha}})
    url = url_of(api.local, dep.get("url"))
    deps[key] = {"sha": sha, "intent_at": (deps.get(key) or {}).get("intent_at") or state.now(), "id": dep["id"], "url": url}
    save_ledger(d, led)
    dep = wait_ready(api, dep["id"])
    rs = dep.get("readyState") or dep.get("status")
    if rs == "CANCELED":
        # Nobody's code cancels a deployment: the provider or a person did.
        raise Failed("provider", f"the deployment {dep['id']} was canceled on the provider", deployment=dep["id"], url=url)
    if rs != "READY":
        log = build_log(api, dep["id"])
        code = f" ({dep['errorCode']})" if dep.get("errorCode") else ""
        raise Failed("build", f"the deployment {dep['id']} ended {rs}: {dep.get('errorMessage') or ''}{code}\n{log}",
                     deployment=dep["id"], url=url)
    return {"ok": True, "deployment": dep["id"], "url": url, "sha": sha}


# ------------------------------------------------------------------- revision, seed, alias

def get_text(url, timeout=30):
    status, data = http("GET", url, timeout=timeout)
    return status, (data or b"").decode("utf-8", "replace")


def revision(d, url, sha):
    """No credential is needed or read: the deployment answers anyone."""
    led = bound(d)
    url, _ = known_url(api_base()[1], led, url)
    path = app_doc()["app"].get("revision")
    if not path:
        raise Failed("config", "app.revision is not given")
    status, body = get_text(url + path)
    if status != 200 or body.strip() != sha:
        raise Failed("revision", f"{url}{path} answers {status} {body.strip()[:60]!r}, not {sha}")
    return {"ok": True, "url": url, "revision": sha}


def seed(d, url, sha):
    revision(d, url, sha)  # never seed a deployment of another commit
    led = bound(d)
    url, _ = known_url(api_base()[1], led, url)
    sd = app_doc()["deploy"].get("seed")
    if not sd:
        return {"ok": True, "url": url, "seeded": False}
    key = seed_key(d)
    if not key:
        raise Failed("config", "no seed key on this machine: provision first")
    status, data = http("POST", url + sd["endpoint"], body={"revision": sha},
                        headers={"Authorization": f"Bearer {key}"}, timeout=int(SETTINGS.get("http_seconds", 60)) * 5)
    try:
        doc = json.loads(data or b"null")
    except ValueError:
        doc = None
    if status != 200:
        cls = "provider" if status is None else "seed"
        raise Failed(cls, f"the seed at {sd['endpoint']} answered {status}: {(data or b'')[:300].decode('utf-8', 'replace')}")
    loaded = doc.get("loaded") if isinstance(doc, dict) else None
    if not isinstance(loaded, int) or isinstance(loaded, bool) or loaded <= 0:
        raise Failed("seed", f"the seed at {sd['endpoint']} answered 200 but loaded no content ({str(doc)[:200]})")
    return {"ok": True, "url": url, "seeded": True, "loaded": loaded}


def alias(d, url):
    cred = credentials()
    api = Api(cred)
    led = bound(d, api.team)
    url, dep = known_url(api.local, led, url)
    if dep is None:
        raise Refused("alias takes a deployment the pack made, not the permanent address")
    # Where the address points is read first: a cutover run again (a resume after a late address)
    # finds it already moved and makes no second switch (stage 3b, run 221de7a7).
    st, doc = api.call("GET", f"/v4/aliases/{urllib.parse.quote(led['alias'], safe='')}", ok=(200, 404))
    if not (st == 200 and (doc or {}).get("deploymentId") == dep["id"]):
        try:
            api.call("POST", f"/v2/deployments/{dep['id']}/aliases", body={"alias": led["alias"]})
        except Failed as e:
            raise Failed("alias" if e.cls in ("script", "config") else e.cls, f"the permanent address was not moved: {e}")
    # The provider moves the address at once but serves it a little later: read it again for a while
    # (stage 3b, run 221de7a7: 404 DEPLOYMENT_NOT_FOUND right after the switch, the new commit a
    # minute on). Only a commit other than the one switched to, or the window running out, fails.
    path = app_doc()["app"].get("revision")
    deadline = time.monotonic() + int(SETTINGS.get("alias_settle_seconds", 120))
    while True:
        status, body = get_text(led["url"] + path)
        if status == 200 and body.strip() == dep["sha"]:
            return {"ok": True, "url": led["url"], "deployment": dep["id"], "sha": dep["sha"]}
        if time.monotonic() >= deadline:
            raise Failed("alias", f"{led['url']} answers {status} {body.strip()[:60]!r} after the switch, not {dep['sha']}")
        time.sleep(5)


def status(d):
    led = ledger(d)
    if not led.get("project"):
        return {"ok": True, "provisioned": False}
    api = Api(credentials())
    st, doc = api.call("GET", f"/v4/aliases/{urllib.parse.quote(led['alias'], safe='')}", ok=(200, 404))
    serving = (doc or {}).get("deploymentId") if st == 200 else None
    sha = next((x.get("sha") for x in (led.get("deployments") or {}).values() if x.get("id") == serving), None)
    return {"ok": True, "provisioned": True, "project": led["project"], "url": led.get("url"), "deployment": serving,
            "sha": sha}


# ------------------------------------------------------------------- main

def secrets_of(d):
    out = []
    try:
        out.append(credentials()["token"])
    except Failed:
        pass
    try:
        k = seed_key(d)
        if k:
            out.append(k)
    except Failed:
        pass
    return out


def run(op, args):
    """The operation as a function (snapshot.py calls it in process): its result, or Failed."""
    opts = {}
    pos = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("--repo", "--phase", "--sha", "--key") and i + 1 < len(args):
            opts[a[2:]] = args[i + 1]
            i += 2
            continue
        if a.startswith("--"):
            raise Refused(f"unknown option {a}")
        pos.append(a)
        i += 1
    if op not in PHASES:
        raise Refused(f"no operation {op} (and none deletes anything)")
    repo = opts.get("repo")
    if not repo:
        raise Refused("--repo host/owner/name is required")
    allowed = PHASES[op]
    if allowed is not None and opts.get("phase") not in allowed:
        raise Refused(f"{op} runs only in phase {' or '.join(sorted(allowed))}, not {opts.get('phase')!r}")
    d = state.product_dir(repo)
    with state.locked(repo):
        if op == "provision":
            return provision(d, repo)
        if op == "deploy":
            if len(pos) != 1:
                raise Refused("deploy <sha>")
            return deploy(d, pos[0], opts.get("key", ""))
        if op in ("revision", "seed"):
            if len(pos) != 1 or not SHA.match(opts.get("sha", "")):
                raise Refused(f"{op} <url> --sha <commit>")
            return (revision if op == "revision" else seed)(d, pos[0], opts["sha"])
        if op == "alias":
            if len(pos) != 1:
                raise Refused("alias <url>")
            return alias(d, pos[0])
        return status(d)


def outcome(op, args):
    """(exit code, the JSON document, redacted)."""
    repo = None
    if "--repo" in args and args.index("--repo") + 1 < len(args):
        repo = args[args.index("--repo") + 1]
    try:
        res, code = run(op, args), 0
    except Failed as e:
        res = {"ok": False, "class": e.cls, "repairable": e.cls in REPAIRABLE, "reason": str(e), **e.extra}
        code = 1
    except (Refused, state.Refused) as e:
        res, code = {"ok": False, "class": "refused", "repairable": False, "reason": str(e)}, 2
    except Exception as e:  # anything unexpected is an operation failed with its reason, redacted
        res, code = {"ok": False, "class": "provider", "repairable": False, "reason": f"{type(e).__name__}: {e}"}, 1
    secret = []
    try:
        if repo:
            secret = secrets_of(state.product_dir(repo))
        else:
            secret = [credentials()["token"]]
    except (Failed, Refused, state.Refused, OSError):
        pass
    text = state.redact(json.dumps(res, sort_keys=True), secret)
    return code, json.loads(text)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 2
    code, doc = outcome(argv[0], argv[1:])
    print(json.dumps(doc, sort_keys=True))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
