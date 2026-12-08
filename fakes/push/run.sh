# Every commit of a sprint is pushed right after it, by a direct command (publish.py), never a
# hook: the owner's rule. Runs inside fakes/run's wall, with a bare repository as GitHub.
G="$PACK/.shared/gates"
P="$G/publish.py"
fails=0
pass() { echo "ok   $*"; }
fail() { echo "FAIL $*"; fails=$((fails + 1)); }
gitc() { git -c user.email=f@f -c user.name=f "$@"; }

W="$FAKE_ROOT/push"; mkdir -p "$W"
git init -q --bare "$W/remote.git"
gitc clone -q "$W/remote.git" "$W/co" 2>/dev/null
cd "$W/co"
gitc commit -q --allow-empty -m base && git push -q origin HEAD:refs/heads/main
git switch -q -c sprint
git config user.email f@f; git config user.name f
there() { git ls-remote origin refs/heads/sprint | cut -f1; }

# 1. commit -- <paths>: committed and on the remote at once.
mkdir -p docs; echo a > docs/a.txt
out="$(python3 "$P" commit -m "requirements: x" -- docs/a.txt 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(there)" = "$(git rev-parse HEAD)" ] && pass "a commit is on the remote at once ($out)" || fail "commit: exit $rc: $out"

# 2. A commit a stopped run made and did not push: the next call pushes it first, commits nothing twice.
echo b > docs/b.txt; git add docs/b.txt; gitc commit -q -m "made, never pushed"
before="$(git rev-list --count HEAD)"
out="$(python3 "$P" commit --staged -m "again" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(there)" = "$(git rev-parse HEAD)" ] && [ "$(git rev-list --count HEAD)" = "$before" ] \
  && pass "a resumed commit node pushes what was left and commits nothing twice" || fail "resume: exit $rc: $out"

# 3. Hooks never run: they would run outside the sandbox with the account's rights.
mkdir -p .git/hooks
for h in pre-commit post-commit pre-push; do printf '#!/bin/sh\ntouch "%s/hook-%s-ran"\n' "$W" "$h" > ".git/hooks/$h"; chmod +x ".git/hooks/$h"; done
echo c > docs/c.txt
out="$(python3 "$P" commit -m "with hooks planted" -- docs/c.txt 2>&1)" && rc=0 || rc=$?
ran="$(ls "$W" | grep '^hook-' || true)"
[ "$rc" = 0 ] && [ -z "$ran" ] && pass "planted git hooks did not run (pre-commit, post-commit, pre-push)" || fail "hooks: exit $rc, ran: $ran"
rm -f .git/hooks/pre-commit .git/hooks/post-commit .git/hooks/pre-push

# 4. A pushed commit rewritten (an amend): refused, nothing forced.
gitc commit -q --amend -m "rewritten"
held="$(there)"
out="$(python3 "$P" push 2>&1)" && rc=0 || rc=$?
[ "$rc" != 0 ] && [ "$(there)" = "$held" ] && echo "$out" | grep -q "does not descend" \
  && pass "a rewritten history is refused, the remote unchanged" || fail "rewrite: exit $rc: $out"
git reset -q --hard "$held"

# 5. verify: says how many commits the remote lacks.
echo d > docs/d.txt; git add docs/d.txt; gitc commit -q -m "local"
out="$(python3 "$P" verify 2>&1)" && rc=0 || rc=$?
[ "$rc" = 1 ] && echo "$out" | grep -q "lacks 1 commit" && pass "verify finds a commit the remote lacks (exit 1)" || fail "verify: exit $rc: $out"
python3 "$P" push >/dev/null

# 6. Several remotes: the one whose URL names the repository (--repo), not a name.
git init -q --bare "$W/fork.git"
git remote add fork "$W/fork.git"
echo f > docs/f.txt
out="$(python3 "$P" --repo "file:$W/remote.git" commit -m "to the sprint's repository" -- docs/f.txt 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(there)" = "$(git rev-parse HEAD)" ] && [ -z "$(git ls-remote "$W/fork.git" refs/heads/sprint)" ] \
  && pass "--repo pushes to the named repository only (the other remote untouched)" || fail "--repo: exit $rc: $out"
out="$(python3 "$P" --repo github.com/acme/shop verify 2>&1)" && rc=0 || rc=$?
[ "$rc" = 2 ] && echo "$out" | grep -q 'no remote of this checkout names github.com/acme/shop' \
  && pass "a repository no remote names is refused (exit 2)" || fail "unknown --repo: exit $rc: $out"
git config remote.origin.pushurl "$W/fork.git"
out="$(python3 "$P" --repo "file:$W/remote.git" push 2>&1)" && rc=0 || rc=$?
[ "$rc" = 2 ] && echo "$out" | grep -q 'pushes to another repository' && pass "a push URL naming another repository is refused" || fail "pushurl: exit $rc: $out"
git config --unset remote.origin.pushurl
git remote remove fork

# 6b. Named paths: anything else staged is refused, nothing committed.
echo g > docs/g.txt; echo h > docs/h.txt; git add docs/h.txt
before="$(git rev-parse HEAD)"
out="$(python3 "$P" commit -m "only g" -- docs/g.txt 2>&1)" && rc=0 || rc=$?
[ "$rc" = 2 ] && [ "$(git rev-parse HEAD)" = "$before" ] && echo "$out" | grep -q 'docs/h.txt' \
  && pass "a stray staged file refuses a named-path commit" || fail "stray: exit $rc: $out"
git reset -q; git add docs/g.txt docs/h.txt; python3 "$P" commit --staged -m "g and h" >/dev/null

# 6c. verify: 3 for another history.
gitc commit -q --amend -m "rewritten again"
out="$(python3 "$P" verify 2>&1)" && rc=0 || rc=$?
[ "$rc" = 3 ] && pass "verify: another history is exit 3" || fail "verify diverged: exit $rc: $out"
git reset -q --hard "$(there)"

# 6d. A merge is finished through publish.py (started with --no-commit --no-ff).
git switch -q -c side; echo s > docs/s.txt; git add docs/s.txt; gitc commit -q -m side; git switch -q sprint
git merge -q --no-commit --no-ff side >/dev/null 2>&1 || true
out="$(python3 "$P" commit --staged -m "merge side" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(git rev-list --parents -1 HEAD | wc -w | tr -d ' ')" = 3 ] && [ "$(there)" = "$(git rev-parse HEAD)" ] \
  && pass "a merge started with --no-commit is committed and pushed by publish.py" || fail "merge: exit $rc: $out"

# 7. The workflow nodes themselves: their bash, as Archon runs it, with the pack's paths.
node_bash() {  # node_bash <yaml> <node id>: the node's bash, with $PACK_DIR and the claim's title
  python3 - "$1" "$2" "$PACK" "$W/remote.git" <<'PY'
import sys, yaml
doc = yaml.safe_load(open(sys.argv[1]))
def walk(o):
    if isinstance(o, dict):
        if o.get("id") == sys.argv[2] and "bash" in o:
            return o["bash"]
        for v in o.values():
            r = walk(v)
            if r: return r
    elif isinstance(o, list):
        for v in o:
            r = walk(v)
            if r: return r
body = walk(doc)
# Archon single-quotes a small node output it substitutes into bash (variables.md, "Shell quoting").
repo = "'file:" + sys.argv[4] + "'"
print(body.replace("$PACK_DIR", sys.argv[3]).replace("$take.output.title", "'Sprint fake'").replace("$INPUTS.features", "'Sprint fake'")
      .replace("$take.output.repo", repo).replace("$INPUTS.repo", repo))
PY
}
mkdir -p docs/requirements docs/architecture && echo "x: 1" > docs/requirements/f.yaml
node_bash "$PACK/bdd-sprint-ship/bdd-sprint-ship.yaml" freeze > "$W/commit_requirements.sh"
out="$(bash "$W/commit_requirements.sh" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(there)" = "$(git rev-parse HEAD)" ] && git log -1 --format=%s | grep -q '^requirements: Sprint fake' \
  && pass "freeze (the order committed and frozen) commits and pushes" || fail "freeze: exit $rc: $out"
out="$(bash "$W/commit_requirements.sh" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && echo "$out" | grep -q 'nothing to commit' && pass "freeze run again commits nothing" || fail "freeze again: exit $rc: $out"
mkdir -p tests && echo 'test' > tests/a.spec.ts
node_bash "$PACK/bdd-tests/bdd-tests.yaml" commit_tests > "$W/commit_tests.sh"
out="$(bash "$W/commit_tests.sh" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(there)" = "$(git rev-parse HEAD)" ] && git log -1 --format=%s | grep -q '^tests: Sprint fake' \
  && pass "commit_tests commits and pushes" || fail "commit_tests: exit $rc: $out"
echo e > docs/e.txt; git add docs/e.txt; gitc commit -q -m "the implementer forgot to push"
node_bash "$PACK/bdd-deliver/bdd-deliver.yaml" published > "$W/published.sh"
out="$(bash "$W/published.sh" 2>&1)" && rc=0 || rc=$?
[ "$rc" = 0 ] && [ "$(there)" = "$(git rev-parse HEAD)" ] && echo "$out" | grep -q 'left commits unpushed' \
  && pass "published finds the implementer's unpushed commit and pushes it" || fail "published: exit $rc: $out"

echo "== $fails failed"
[ "$fails" = 0 ]
