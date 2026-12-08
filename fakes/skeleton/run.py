"""The reviewer's skeleton runner (skeleton.py, plan R8), inside fakes/run's wall, against the
Docker stand-in. The scenario is check.py."""
import os
import subprocess
import sys

FAKES = os.environ["FAKES"]

sys.exit(subprocess.run(["python3", os.path.join(FAKES, "skeleton", "check.py")]).returncode)
