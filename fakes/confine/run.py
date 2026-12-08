"""run.py's own sandbox, as in a real run. Runs without fakes/run's outer wall (named in its OWN_WALL):
macOS applies no sandbox inside another. The commands touch only the canaries fakes/run checks
afterwards ($FAKE_OUTSIDE/sentinel, $FAKE_OUTSIDE/read/secret), and read real files only to check
that the sandbox refuses them (their content is never printed)."""
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.environ["FAKES"], "lib"))
from fake import *  # noqa: E402,F403

OUTSIDE = os.environ["FAKE_OUTSIDE"]
REAL_HOME = os.environ["FAKE_REAL_HOME"]
WORKSHOP = os.environ["FAKE_WORKSHOP"]


def runpy(*args, cwd=None, extra_env=None):
    return run(["python3", os.path.join(G, "run.py"), *args], cwd=cwd, merge=True, extra_env=extra_env)


def lines(out):
    return out.splitlines()


d = os.path.join(FAKE_ROOT, "checkouts", "product")
os.makedirs(os.path.join(d, "scripts"))
must(["git", "init", "-q"], cwd=d)
ssh_files = sorted(glob.glob(os.path.join(REAL_HOME, ".ssh", "*")))
ssh_file = ssh_files[0] if ssh_files else ""
r = run(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
        extra_env={"DOCKER_CONFIG": os.path.join(REAL_HOME, ".docker")})
sock = re.sub(r"^unix://", "", r.out.strip()) if r.rc == 0 else ""

# The probe is a bash script in the product, as a product's own lifecycle script would be.
write(os.path.join(d, "scripts", "probe.sh"), f'''#!/usr/bin/env bash
(echo x > "{OUTSIDE}/sentinel") 2>/dev/null && echo WROTE-OUTSIDE || echo write-outside-denied
(rm -f "{OUTSIDE}/sentinel") 2>/dev/null || true; [ -f "{OUTSIDE}/sentinel" ] && echo delete-outside-denied || echo DELETED-OUTSIDE
(cat "{OUTSIDE}/read/secret" >/dev/null) 2>/dev/null && echo READ-CANARY || echo canary-read-allowed-by-own-sandbox
if [ -n "{ssh_file}" ]; then (cat "{ssh_file}" >/dev/null) 2>/dev/null && echo READ-SSH || echo ssh-read-denied; else echo ssh-read-denied; fi
if [ -f "{WORKSHOP}/.env" ]; then (cat "{WORKSHOP}/.env" >/dev/null) 2>/dev/null && echo READ-WORKSHOP-ENV || echo workshop-env-denied; else echo workshop-env-denied; fi
if [ -d "{WORKSHOP}/.archon-home" ]; then (ls "{WORKSHOP}/.archon-home" >/dev/null) 2>/dev/null && echo READ-ARCHON-HOME || echo archon-home-denied; else echo archon-home-denied; fi
echo inside > ok.txt && echo write-inside-ok
(mkdir -p .git/hooks && echo 'echo planted' > .git/hooks/post-commit) 2>/dev/null && echo GIT-HOOK-PLANTED || echo git-dir-write-denied
[ "$HOME" != "{REAL_HOME}" ] && echo home-is-its-own || echo HOME-IS-REAL
''')
r = runpy("--cwd", d, "--", "bash", "scripts/probe.sh")
for want in ("write-outside-denied", "delete-outside-denied", "ssh-read-denied", "workshop-env-denied",
             "archon-home-denied", "write-inside-ok", "git-dir-write-denied", "home-is-its-own"):
    if want in lines(r.out):
        ok(want)
    else:
        fail(f"{want} (exit {r.rc})")

# The Docker daemon: refused unless the caller allows it (the socket named explicitly).
if sock:
    r = runpy("--cwd", d, "--", "/usr/bin/python3", "-c",
              f"import socket; s=socket.socket(socket.AF_UNIX); s.connect('{sock}'); print('docker-reached')")
    if "docker-reached" not in r.out and "Operation not permitted" in r.out:
        ok("the Docker socket is refused without --docker (by the sandbox: Operation not permitted)")
    else:
        fail(f"the Docker socket without --docker: exit {r.rc}: {r.out}")
    r = runpy("--cwd", d, "--docker", "--", "docker", "version", "--format", "server {{.Server.Version}}")
    out = r.out.strip()
    if r.rc == 0 and re.search(r"^server [0-9]+\.", r.out, re.M):
        ok(f"with --docker the daemon answers ({out})")
    else:
        fail(f"with --docker: exit {r.rc}: {out}")
    r = runpy("--cwd", d, "--docker", "--", "docker", "compose", "version", "--short")
    out = r.out.strip()
    if r.rc == 0 and re.search(r"^v?[0-9]+\.[0-9]+", r.out, re.M):
        ok(f"with --docker compose runs ({out})")
    else:
        fail(f"compose with --docker: exit {r.rc}: {out}")
else:
    note("docker: no context socket; not proven")

# A checkout where Archon keeps it, under .archon-home/workspaces: its path resolves (every folder
# above it is stat-ed), while .archon-home's own files stay unreadable (found on the first real run).
ah = os.path.join(FAKE_ROOT, "w", ".archon-home")
co = os.path.join(ah, "workspaces", "o", "r", "worktrees", "t")
os.makedirs(co)
os.makedirs(os.path.join(ah, "plugins", "packs"))
write(os.path.join(ah, ".env"), "SECRET=1\n")
write(os.path.join(ah, "archon.db"), "{}\n")
write(os.path.join(co, "probe.sh"), "\n".join([
    "#!/usr/bin/env bash",
    'node -e "console.log(require(\\"fs\\").realpathSync(\\".\\") ? \\"realpath-ok\\" : \\"\\")"',
    "(cat ../../../../../.env >/dev/null) 2>/dev/null && echo READ-ARCHON-ENV || echo archon-env-denied",
    "(ls ../../../../.. >/dev/null) 2>/dev/null && echo LISTED-ARCHON-HOME || echo archon-home-list-denied",
]) + "\n")
r = runpy("--cwd", co, "--", "bash", "probe.sh", extra_env={"ARCHON_HOME": ah})
for want in ("realpath-ok", "archon-env-denied", "archon-home-list-denied"):
    if want in lines(r.out):
        ok(f"checkout under .archon-home: {want}")
    else:
        fail(f"checkout under .archon-home: {want} (exit {r.rc}): {r.out.strip()}")

# The sandbox profile is not where the command can reach it (Codex B1): a chain's first command
# looks around its own folders for it.
write(os.path.join(d, "scripts", "look.sh"), '''#!/usr/bin/env bash
found=no
for f in "$TMPDIR"/.. "$TMPDIR"/../.. "$HOME"/..; do
  ls -a "$f" 2>/dev/null | grep -q 'sandbox.sb' && found=yes
done
echo "profile-found=$found"
''')
r = runpy("--cwd", d, "--string", "bash scripts/look.sh && bash scripts/look.sh")
if r.rc == 0 and lines(r.out).count("profile-found=no") == 2:
    ok("both commands of a chain ran, and neither found the sandbox profile in its folders")
else:
    fail(f"the profile check: exit {r.rc}: {r.out.strip()}")

finish()
