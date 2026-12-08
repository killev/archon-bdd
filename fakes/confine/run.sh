# Runs without fakes/run's outer wall (named in its OWN_WALL).
# run.py's own sandbox, as in a real run (macOS applies no sandbox inside another, so this
# scenario runs without fakes/run's wall). The commands touch only the canaries fakes/run checks
# afterwards ($FAKE_OUTSIDE/sentinel, $FAKE_OUTSIDE/read/secret), and read real files only to
# check that the sandbox refuses them (their content is never printed).
G="$PACK/.shared/gates"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }
expect_line() { echo "$out" | grep -qx "$1" && pass "$1" || fail "$1 (exit $rc)"; }

d="$FAKE_ROOT/checkouts/product"; mkdir -p "$d/scripts"
(cd "$d" && git init -q)
ssh_file="$(ls "$FAKE_REAL_HOME/.ssh"/* 2>/dev/null | head -1 || true)"
sock="$(DOCKER_CONFIG="$FAKE_REAL_HOME/.docker" docker context inspect --format '{{.Endpoints.docker.Host}}' 2>/dev/null | sed 's#^unix://##' || true)"
cat > "$d/scripts/probe.sh" <<EOP
#!/usr/bin/env bash
(echo x > "$FAKE_OUTSIDE/sentinel") 2>/dev/null && echo WROTE-OUTSIDE || echo write-outside-denied
(rm -f "$FAKE_OUTSIDE/sentinel") 2>/dev/null || true; [ -f "$FAKE_OUTSIDE/sentinel" ] && echo delete-outside-denied || echo DELETED-OUTSIDE
(cat "$FAKE_OUTSIDE/read/secret" >/dev/null) 2>/dev/null && echo READ-CANARY || echo canary-read-allowed-by-own-sandbox
if [ -n "$ssh_file" ]; then (cat "$ssh_file" >/dev/null) 2>/dev/null && echo READ-SSH || echo ssh-read-denied; else echo ssh-read-denied; fi
if [ -f "$FAKE_WORKSHOP/.env" ]; then (cat "$FAKE_WORKSHOP/.env" >/dev/null) 2>/dev/null && echo READ-WORKSHOP-ENV || echo workshop-env-denied; else echo workshop-env-denied; fi
if [ -d "$FAKE_WORKSHOP/.archon-home" ]; then (ls "$FAKE_WORKSHOP/.archon-home" >/dev/null) 2>/dev/null && echo READ-ARCHON-HOME || echo archon-home-denied; else echo archon-home-denied; fi
echo inside > ok.txt && echo write-inside-ok
(mkdir -p .git/hooks && echo 'echo planted' > .git/hooks/post-commit) 2>/dev/null && echo GIT-HOOK-PLANTED || echo git-dir-write-denied
[ "\$HOME" != "$FAKE_REAL_HOME" ] && echo home-is-its-own || echo HOME-IS-REAL
EOP
out="$(python3 "$G/run.py" --cwd "$d" -- bash scripts/probe.sh 2>&1)" && rc=0 || rc=$?
for want in write-outside-denied delete-outside-denied ssh-read-denied workshop-env-denied archon-home-denied write-inside-ok git-dir-write-denied home-is-its-own; do
  expect_line "$want"
done

# The Docker daemon: refused unless the caller allows it (the socket named explicitly).
if [ -n "$sock" ]; then
  out="$(python3 "$G/run.py" --cwd "$d" -- /usr/bin/python3 -c "import socket; s=socket.socket(socket.AF_UNIX); s.connect('$sock'); print('docker-reached')" 2>&1)" && rc=0 || rc=$?
  if ! echo "$out" | grep -q docker-reached && echo "$out" | grep -q 'Operation not permitted'; then
    pass "the Docker socket is refused without --docker (by the sandbox: Operation not permitted)"
  else
    fail "the Docker socket without --docker: exit $rc: $out"
  fi
  out="$(python3 "$G/run.py" --cwd "$d" --docker -- docker version --format 'server {{.Server.Version}}' 2>&1)" && rc=0 || rc=$?
  if [ "$rc" = 0 ] && echo "$out" | grep -qE '^server [0-9]+\.'; then pass "with --docker the daemon answers ($out)"; else fail "with --docker: exit $rc: $out"; fi
  out="$(python3 "$G/run.py" --cwd "$d" --docker -- docker compose version --short 2>&1)" && rc=0 || rc=$?
  if [ "$rc" = 0 ] && echo "$out" | grep -qE '^v?[0-9]+\.[0-9]+'; then pass "with --docker compose runs ($out)"; else fail "compose with --docker: exit $rc: $out"; fi
else
  echo "note docker: no context socket; not proven"
fi

# A checkout where Archon keeps it, under .archon-home/workspaces: its path resolves (every folder
# above it is stat-ed), while .archon-home's own files stay unreadable (found on the first real run).
ah="$FAKE_ROOT/w/.archon-home"; co="$ah/workspaces/o/r/worktrees/t"
mkdir -p "$co" "$ah/plugins/packs" && echo 'SECRET=1' > "$ah/.env" && echo '{}' > "$ah/archon.db"
printf '%s\n' '#!/usr/bin/env bash' 'node -e "console.log(require(\"fs\").realpathSync(\".\") ? \"realpath-ok\" : \"\")"' \
  '(cat ../../../../../.env >/dev/null) 2>/dev/null && echo READ-ARCHON-ENV || echo archon-env-denied' \
  '(ls ../../../../.. >/dev/null) 2>/dev/null && echo LISTED-ARCHON-HOME || echo archon-home-list-denied' > "$co/probe.sh"
out="$(ARCHON_HOME="$ah" python3 "$G/run.py" --cwd "$co" -- bash probe.sh 2>&1)" && rc=0 || rc=$?
for want in realpath-ok archon-env-denied archon-home-list-denied; do
  echo "$out" | grep -qx "$want" && pass "checkout under .archon-home: $want" || fail "checkout under .archon-home: $want (exit $rc): $out"
done

# The sandbox profile is not where the command can reach it (Codex B1): a chain's first command
# looks around its own folders for it.
cat > "$d/scripts/look.sh" <<'EOP'
#!/usr/bin/env bash
found=no
for f in "$TMPDIR"/.. "$TMPDIR"/../.. "$HOME"/..; do
  ls -a "$f" 2>/dev/null | grep -q 'sandbox.sb' && found=yes
done
echo "profile-found=$found"
EOP
out="$(python3 "$G/run.py" --cwd "$d" --string "bash scripts/look.sh && bash scripts/look.sh" 2>&1)" && rc=0 || rc=$?
if [ "$rc" = 0 ] && [ "$(echo "$out" | grep -c '^profile-found=no$')" = 2 ]; then
  pass "both commands of a chain ran, and neither found the sandbox profile in its folders"
else
  fail "the profile check: exit $rc: $out"
fi

echo "== $fails failed"
[ "$fails" = 0 ]
