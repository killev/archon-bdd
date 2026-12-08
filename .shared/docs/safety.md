# Safety: how the pack runs product code and deletes files

On 7 December 2026 a fake of a deploy step ran `rm -rf $TARGET_DIR/*` through a step that passed
child commands only a short list of environment variables; `TARGET_DIR` was not on it, became
empty, and the command ran twice (the step retried). It erased the owner's home folder. What the
pack does since:

## The runner — `.shared/gates/run.py`

The only way the gates start code a product (or an agent) wrote: the app's `start`, `reset` and
`stop` (`docs/architecture/app.yaml`), `tests/run.sh`, `lint.command` and `lint.install`
(`docs/architecture/code.yaml`), the standard checks (`standard.mjs`, which loads the product's
Playwright) and a reference script (`look.py run`).

- Argument lists, never a shell string; an old string only when it is a plain command line.
- No other shell, no `env`, no `-c`; a bash script must lie in the checkout and runs as
  `bash -euo pipefail` after a scan for variables it is not given (or gives an empty default).
- An environment built from nothing; a `HOME` and `TMPDIR` of its own; no value with a
  credential's name.
- macOS `sandbox-exec`, with the profile kept outside every writable folder: writes only in the
  checkout, its own folders and the product's caches (never in the checkout's `.git`, where the
  gates commit outside the sandbox); no reads of credentials, Archon's home (but checkouts and
  packs), or any `.env` outside the checkout; Docker only for the app's lifecycle commands,
  through a private config. Without `sandbox-exec` (Linux) a product command is refused.

## The deleter — `.shared/gates/safe.py` (`.shared/safe.ts` for scripts)

A tree is deleted only below a root it allocated (`make`) or adopted (`adopt`, only this run's
`$ARTIFACTS_DIR`), checked against its record at the moment of deletion through directory
descriptors without following links; a whole root only when it was allocated, after a rename
into quarantine. `fakes/lint-pack.py` fails on any other recursive delete, `git clean`, `prune`,
a retry on a deterministic node, or a bash block whose first line is not `set -euo pipefail`
(existing cases: `fakes/lint-allow.txt`, which only shrinks).

## Docker projects and the launch check — `.shared/gates/projects.py`, `launch.py`

An app of `app.yaml` version 2 runs its services in Docker. The gates never find what is theirs
by a name pattern: before anything starts, a project name no one else uses (`bdd-gate-<hex>`,
`bdd-launch-<hex>-a|b`) is allocated and recorded (with the owning process's number and start
time, from the kernel) under `~/.cache/bdd-pack/projects/`. What Docker holds of it is removed
only by the exact label `com.docker.compose.project=<that name>`, each object read back before
its removal; never `prune`, never a pattern. The janitor (`launch.py janitor`, and the start of
every `launch.py local`) reconciles only those records whose owner is gone (no such process, or
a reused number); a live owner's project and a kept copy (`bdd-live-*`, never recorded there) are
left alone. A record also names the Docker daemon it was made on (the janitor leaves a record
of another daemon alone) and the lifecycle command running for it (a gone owner's command is
ended, by its recorded process identity, before anything is removed); it is released only once
nothing of its project is left. A container is removed without `-v`; an anonymous volume it used
is removed only when no container uses it and no other project's label is on it; an image with
`--no-prune`. The Tailscale mapping of the launch check is a foreground `tailscale serve`
session on a port no mapping uses: it lives as long as that process (Tailscale drops it however
the process ends); no `off`, never `tailscale serve reset`. The app's commands still run only
through `run.py`, with Docker allowed because they are its lifecycle (a version 2 app without
services gets none); the pack's own Docker and Tailscale calls are fixed argument lists. The gates' Compose override
(`$BDD_COMPOSE_OVERRIDE`, a file of theirs outside every writable folder) adds only a label, and
in the mutation step two bind mounts of the step's own folders (a safe.make root): the control
folder read-only, the out folder writable; what a container writes there is read back without
following links (`run.read_child`) and removed with the root. The foundation check of a coding
sprint (`launch.py base`) runs the launch check in a temporary worktree of the pinned base, in a
safe.make root, removed as the history gate removes its own (`git worktree remove` of the tree it
added, then `safe.py`).

## Fakes — `fakes/run <scenario>`

The only way to run a fake: a disposable folder and home, an environment from nothing, an outer
sandbox (writes only inside, no credential reads, no Docker socket, no network but this
machine's), proved before the run with positive controls outside it, canaries checked after,
run once.

## Pushes — `.shared/gates/publish.py`

Every commit of a sprint is pushed right after it by a direct command, never a hook: to the remote
whose URL names the sprint's repository (a push URL naming another is refused), the commit's own id
to the branch's full ref, no force, no tags or submodules, read back. A commit node run again pushes
what a stopped run left and commits nothing twice. The implementer commits through it (a merge is
started with `--no-commit --no-ff` and finished through it); the `published` node after it finds
and pushes what it left. Git runs there with no hooks and no filesystem monitor.

## Known limits (left on purpose, with the reason)

- **Some host-side git commands still run with the checkout's configuration** (`git add` in the
  commit nodes, `git worktree add` in the history gate). The checkout's `.git` is never writable to
  product commands, so its hooks and config cannot be planted from inside the sandbox; a hook or
  filter configured by the operator still runs.
- **The fake host (`fakes/lib/fake-host.py`) is not yet faithful on comment upserts, PR creation
  and merges** (it accepts what GitHub's adapter refuses, and does not record the landed merge as
  Archon does). To be made so before the snapshot and merge fakes rely on it.

- **The scan is a fence, not a wall.** It reads bash text with regular expressions: it pools
  assignments across branches and sourced files, takes a non-empty-looking default as non-empty,
  does not see bare arithmetic names, resolves `source` from the starting folder and PATH, and
  bash re-reads the files after the scan. A real shell parser with definite-assignment analysis
  would close these; until then `-u` stops an unset variable at run time, and the sandbox bounds
  what a wrong one can reach.
- **The sandbox's read policy starts from "allow".** It denies named credential places, not
  everything else; a credential kept somewhere unnamed is readable. Its Docker denial matches the
  Unix socket's path, not a TCP endpoint.
- **The Docker daemon acts outside the sandbox.** An app command allowed to use Docker can ask
  the daemon to mount or change anything the daemon can reach. A disposable daemon or a broker is
  plan question 4.10.
- **The outer wall of the fakes is proved by a probe**, not by reading its profile; `confine` runs
  outside it to test the runner's own sandbox.
- **Agent nodes retry at least once** on a transient error (Archon 0.17.1 allows no fewer); so no
  agent node performs a side effect: deterministic nodes deploy, seed, stop and delete.
- **Linux has no sandbox here**: the runner refuses product code there.
- **A lifecycle command reaches the whole Docker daemon** (Codex step 3-4 review, blocking 1):
  `docker` from an app's `stop` or `dirty` can act on any project of Docker Desktop's daemon,
  a kept copy's included, and bind-mount host folders. A per-run daemon, or a broker that allows
  only the recorded project, the declared Compose file and in-tree mounts, is plan question
  4.10; until then the sandbox bounds the command's own files only.
- **Inline Python in workflow nodes imports the checkout first.** A `python3 -c` or `python3 -`
  started in a checkout puts that checkout at the head of `sys.path`, so a planted `yaml.py`
  would run on the host. `validate.sh` and `bdd-ship`'s quality-files check now read code.yaml
  through the pack's own script (`frozen.py lint-value`); the other inline blocks of the
  workflows (about a dozen: `bdd-architecture`, `bdd-requirements`, `bdd-sprint-requirements`,
  `bdd-ship`) are still to be moved into pack scripts.
- **The history reads today's named files.** `tests.py history` and the clarification's commit
  classify a path as frozen by the files app.yaml names now, not at each commit.
- **The launch check trusts the Docker daemon's labels.** A product's own Compose file decides
  the labels its objects carry; a lifecycle command could label an object of its own with the
  gates' project name only by knowing it (it is given `$NAME`, so it can). The removal is still
  bounded to that one name; the daemon itself remains outside the sandbox (above).
- **A killed check leaves its product command running until the next janitor run.** Each runs
  in a session of its own (step 1), so a SIGKILL of the node does not reach it; the janitor ends
  it (it is recorded with its start time) before removing the project.
- **A killed foundation check leaves its base checkout.** `launch.py base` removes its temporary
  worktree on any end it sees (a failure, a cancel); a SIGKILL leaves the folder (a safe.py root,
  recorded) and git's registration of it. Its Docker projects are recorded and the janitor
  removes them; the worktree is not recorded for a janitor (no `git worktree prune`, by the
  lint's rule): it is removed by hand, through `safe.py discard`.
- **The real-Docker fakes (`launch-docker`, `mutate-docker`) use Docker Desktop's daemon** (no disposable daemon
  yet, plan question 4.10): it runs outside the wall (`OWN_WALL`), creates only its own
  projects and a canary volume of a literal name (`mutate-docker`: an image of its own name
  and label, and it may pull `node:22-alpine`), and checks that every object that was there
  before is still there; with Tailscale running, it uses the real `tailscale serve` and checks
  the whole serve configuration is as it was.
