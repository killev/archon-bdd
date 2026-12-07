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
