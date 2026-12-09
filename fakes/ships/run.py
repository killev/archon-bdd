"""The two ships' own scripts (taking the order, provision, bdd-tests' round and amendment) and
Archon's dry run of both graphs. The scenario is check.py."""
import os
import subprocess
import sys

FAKES = os.environ["FAKES"]

sys.exit(subprocess.run(["python3", os.path.join(FAKES, "ships", "check.py")]).returncode)
