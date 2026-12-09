"""The two reviewers' scripts (pin, collect, settle, publish) run through Bun with the script API,
on a scratch repository. The scenario is check.py."""
import os
import subprocess
import sys

FAKES = os.environ["FAKES"]

sys.exit(subprocess.run(["python3", os.path.join(FAKES, "review", "check.py")]).returncode)
