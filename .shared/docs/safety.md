# How the pack runs product code

On 7 December 2026 a fake of a deploy step, run on the owner's Mac, ran `rm -rf $TARGET_DIR/*` with
`TARGET_DIR` empty, twice; it erased the owner's home folder. The answer is where the pack runs,
not walls inside it: the pack, its fakes and every product command run only in the bdd Archon
container (the workshop's `docker/archon`, started with `docker compose`). The sandbox, the scan,
the guarded deleter and the token-file checks that came before it are gone (CHANGELOG, rc.11).

## The container

It holds nothing of the host's disk but the workshop and the pack, both read-only; it runs its own
Docker daemon on its own volume; the host's Docker socket is never mounted; credentials enter only
through the logins in its home volume and the deploy secret. It is a wall against accidents, not
against hostile code: it is privileged and its user reaches its Docker daemon. `run.py` and
`fakes/run` stop at once on a system that is not Linux, saying the pack runs in the container; on
bare Linux they run.

## The runner — `.shared/gates/run.py`

The one way the gates start code a product (or an agent) wrote: the app's `start`, `reset` and
`stop` (`docs/architecture/app.yaml`), `tests/run.sh`, `lint.command` and `lint.install`
(`docs/architecture/code.yaml`), the standard checks and a reference script (`look.py run`).

- Argument lists, never a shell string; an old string only when it is a plain command line
  (`architecture-format.md`).
- A bash script runs as `bash -euo pipefail <file>`: an unset variable or a failing command stops it.
- A short environment: `PATH`, `LANG`, the account's `HOME` and `TMPDIR`, the Docker endpoint
  the pack's own Docker calls use (`DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`, when set),
  and exactly the values the caller names (`PORT`, `NAME`, `COMPOSE_PROJECT_NAME`, …), none empty. It is the format's
  contract, and it keeps Archon's own `PORT` and `HOST` out of a product command.
- Each command in a session of its own, with a deadline; its whole process group is stopped.

`fakes/lint-pack.py` keeps two rules that make a failure loud: a bash block starts with
`set -euo pipefail`, and a deterministic node has no `retry:` (cases: `fakes/lint-allow.txt`).

## Temporary folders — `.shared/gates/safe.py`

`make`, `remove`, `discard`, `discard_quietly` and `release`, over `tempfile` and `shutil`.

## Docker projects and the launch check — `.shared/gates/projects.py`, `launch.py`

An app of `app.yaml` version 2 runs its services in Docker. Before anything starts, a project name
no one else uses (`bdd-gate-<hex>`, `bdd-launch-<hex>-a|b`) is allocated and recorded, with the
owning process's number and start time, under `~/.cache/bdd-pack/projects/`. What Docker holds of
it is removed only by the exact label `com.docker.compose.project=<that name>`, each object read
back first; never `prune`, never a pattern, so two gates and a kept copy on one daemon leave each
other alone. The janitor (`launch.py janitor`, and the start of every `launch.py local`)
reconciles only the records whose owner is gone, ending a gone owner's lifecycle command first;
a record is released once nothing of its project is left. The launch check's Tailscale mapping is
a foreground `tailscale serve` session on a free port, gone with its process; never `off` or
`reset`. The gates' Compose override (`$BDD_COMPOSE_OVERRIDE`) adds a label and, in the mutation
step, two bind mounts of the step's own folders; what a container writes there is read back as a
bounded regular file (`run.read_child`).

## The kept copy — `.shared/deploy/live.py`

A product's last snapshotted commit keeps running between sprints, from a tree of its own under
`~/.bdd-pack/live/<owner>__<name>/` (written from `git archive`), as the Docker project
`bdd-live-<product>-<digest>-<sha8>`, recorded in that product's `state.json` only (the janitor
never sees it). A new copy is staged beside the one serving and replaces it only after the
snapshot passed; the previous copy is stopped by its own `stop`, what is left removed by its
project's exact label. One run of a product snapshots at a time (its reservation, held to the
merge; taken over only after `deploy.reservation_hours`).

## The deploy token — `.shared/deploy/vercel.py`

The token is a file, `~/.bdd-pack/deploy.env`, present only in a container started with
`compose.deploy.yaml`; it is never an environment value. Anything running in that container can
read it, as it can read `GH_TOKEN` and the agents' logins. `vercel.py` sends it only in the
Authorization header of a call to Vercel's REST API, follows no redirect, and redacts everything
it prints (the token, the seed key, URL credentials, bearer values), because Archon's logs and the
pack's comments leave the container. The API base can be replaced only by a fake on
`127.0.0.1`. It offers a fixed set of operations, each bound to the product, its ledger and a
phase, and no delete. The agents' prompts still say never to read `~/.bdd-pack`.

## Pushes — `.shared/gates/publish.py`

Every commit of a sprint is pushed right after it by a direct command, never a hook: to the remote
whose URL names the sprint's repository, the commit's own id to the branch's full ref, no force, no
tags or submodules, read back. Git runs there with no hooks and no filesystem monitor.

## Fakes — `fakes/run <scenario>`, `fakes/run --all`

Each scenario runs once in a disposable folder with its own `HOME` and `TMPDIR` and a short
environment, so it sees neither the server's `/.archon` nor another fake's state, and the folder
is removed after. `launch-docker` and `mutate-docker` use the test container's own daemon.

## Known limits (left on purpose)

- **Nothing in the pack protects the container's own data.** A product command that deletes
  `/.archon` or the home takes the run record with it; commits, pull requests and reports are on
  GitHub at once; a copy of a server's data volume belongs outside the pack.
- **The test environment is public.** The pack turns Vercel Authentication off on the factory's
  own test project (plan question 4.12); it must hold no personal data or secret.
- **The Vercel API is a fake here.** The shapes `vercel.py` uses follow the documented REST API;
  they are proved against the real API only in plan step 9.
- **A kept copy's Tailscale session ends with the machine**; the next snapshot (or
  `live.py serving`) reads the port again and maps it.
- **The provider ledger proves ownership by its own records** (B3): a third party that creates the
  intended name in the team inside the lost-answer window would be adopted.
- **Crash windows the snapshot does not reconcile itself** (B5, B6, B9): a crash inside the
  repair's commit leaves the checkout dirty; a seed whose answer was lost is sent again; a crash
  between starting the kept copy's Tailscale session and recording it leaves that session running.
- **The reservation fences runs, not every step** (B9).
- **The repair's approval is bound to its paths, not its bytes** (B7).
- **The frozen record of a coding sprint is still the working tree's** (B8).
- **`git archive` honours the product's export attributes** (I2).
- **The launch check trusts the Docker daemon's labels**: a lifecycle command given `$NAME` can
  label an object of its own with it; the removal stays bounded to that one name.
- **A killed check leaves its product command running until the next janitor run**, and a killed
  foundation check leaves its base worktree (removed by hand).
- **Agent nodes retry at least once** (Archon 0.17.1 allows no fewer), so no agent node performs a
  side effect.
- **Inline Python in workflow nodes imports the checkout first**; about a dozen inline blocks are
  still to be moved into pack scripts.
- **The history reads today's named files.**
- **The graph fakes run without agents** (`fakes/lib/no-agents.py`).
