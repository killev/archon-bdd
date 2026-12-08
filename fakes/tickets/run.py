"""The paths a ticket names are checked before anything is written (.bdd/tickets.ts)."""
import os
import subprocess
import sys

FAKES = os.environ["FAKES"]
checkout = os.path.join(os.environ["FAKE_ROOT"], "checkout")
os.makedirs(checkout, exist_ok=True)
bun = os.environ.get("BDD_BUN") or "bun"
sys.exit(subprocess.run([bun, "--preload", os.path.join(FAKES, "lib", "archon-stub.ts"),
                         os.path.join(FAKES, "tickets", "check.ts")], cwd=checkout).returncode)
