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
back first; never `prune`, never a pattern, so two gates on one daemon leave each other alone.
The janitor (`launch.py janitor`, and the start of every `launch.py local`) reconciles only the
records whose owner is gone, ending a gone owner's lifecycle command first;
a record is released once nothing of its project is left. The gates' Compose override
(`$BDD_COMPOSE_OVERRIDE`) adds a label and, in the mutation step, two bind mounts of the step's
own folders; what a container writes there is read back as a bounded regular file
(`run.read_child`).

## The deploy credential — `.shared/deploy/product.py`

The credential is a file, `~/.bdd-pack/deploy.env` (lines `NAME=value`, written by the workshop's
`bin/deploy-token`), copied into the home by a container started with `compose.deploy.yaml`; the
home is a volume, so the file stays there for later containers on it until it is taken out. It is
never an environment value of the pack or of Archon. Anything running in a container on that home
can read it, as it can read `GH_TOKEN` and the agents' logins. How to deploy is the product's: its deploy scripts
(`deploy.provision`, `deploy` and, when it has one, `promote` of `docs/architecture/app.yaml`),
written by the foundation's writer and sealed. `product.py` reads the file as data and sets only
the variables `deploy.credentials` names, in the environment of that one script's process
(`run.py`'s short environment): never in the pack's own environment, an argument list or a file.
The scripts run in a copy of the commit that is thrown away, never from the checkout; they are run
by a pack step, never by an agent node. Everything they print is redacted (every value of the
credential file, the seed key, URL credentials, bearer values) before it is recorded, given to a
writer or posted, because Archon's logs and the pack's comments leave the container. The scripts'
record of what they created lives in `$BDD_STATE_DIR` (`~/.bdd-pack/live/<owner>__<name>/deploy`),
outside the repository. The agents' prompts still say never to read `~/.bdd-pack`. One run of a
product snapshots at a time (its reservation, held to the merge; taken over only after
`deploy.reservation_hours`).

What changes against rc.19: the code handed the credential is the product's scripts,
written by a model, and it first runs in round 1's rehearsal, before any review. What keeps it
safe enough: the container is the wall; the copy is thrown away; the output is redacted; the
scripts are few, reviewed in the foundation, then sealed (a later change needs an `unseal` with a
decision); the format gives the rules (only the named variables, never printed or stored) and the
reviewer judges the scripts against them and against the product's own decisions. The pack holds
no rule on what a deploy script may create, replace or remove. An account that holds other
people's things is protected by the one who runs the pack, outside it. A script given a
credential that builds on this machine runs the product's code with it; the reviewer reads the
build's place against the script.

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
- **The pack's checks send no credential.** What they ask (the revision, the probes, the seed
  with its key) answers without one; who else may reach the test environment is the product's
  decision.
- **With one address (no `promote`) the test environment serves each round's files**, merged or
  not, until the next deploy; after a failed snapshot the report names the last passed one.
- **The provider is a fake here.** The fakes' stand-in serves deployments and is reached only
  through a fake product's own scripts; a real product's scripts are proved only in a real pass.
- **Left to review alone** (rc.20): what a deploy script does to the place it deploys to. The
  pack does not list the provider's account before and after a run: that is the provider's API,
  which the pack does not call.
- **Crash windows the snapshot does not reconcile itself** (B5, B6, B9): a seed whose answer was
  lost is sent again.
- **The reservation fences runs, not every step** (B9).
- **The frozen record of a coding sprint is still the working tree's** (B8).
- **`git archive` honours the product's export attributes** (I2).
- **The tests' copy is built in the checkout, ignored files included**; the launch check builds
  without them, from the files a commit would hold.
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
