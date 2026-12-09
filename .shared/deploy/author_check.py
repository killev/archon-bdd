#!/usr/bin/env python3
"""bdd-foundation-ship's author check: what the author wrote this round, judged by scripts.

  author_check.py --repo R --pr N --base B [--out <file>]

1. The local acceptance: `validate.sh foundation --base B` (the architecture, the lint, the
   foundation's history, the launch check, and the frozen set as recorded but for the files the
   foundation writes before its seal).
2. Only when it passes, and when the architecture names a deploy target: the rehearsal on the test
   environment through the pack's provider operations (snapshot.py rehearse): the working tree as
   a candidate commit, deployed, its revision, its seed, its content. The author never calls the
   provider itself.

Prints one JSON document {verdict: pass|repair|stop, stage, class, reason, gates} (also written to
--out): `repair` when the author can fix it next round (a gate, a build, a revision, a seed, a
probe), `stop` when no author can (an outage, a refused credential, a quota, a configuration the
architecture must change), and then exits 1. The reason is redacted and cut to its end.
"""
import json
import os
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
GATES = os.path.join(os.path.dirname(HERE), "gates")


def main(argv):
    opts, i = {}, 0
    while i < len(argv):
        if argv[i] in ("--repo", "--pr", "--base", "--out") and i + 1 < len(argv):
            opts[argv[i][2:]] = argv[i + 1]
            i += 2
        else:
            print(__doc__)
            return 2
    if not all(opts.get(k) for k in ("repo", "pr", "base")):
        print(__doc__)
        return 2
    gates = subprocess.run(["bash", os.path.join(GATES, "validate.sh"), "foundation", "--base", opts["base"]],
                           capture_output=True, text=True)
    # The gates' own lines first and whole, the tools' noise (npm's warnings) after and cut: the
    # reviewer reads this as what the gates proved (stage 3b, run 49d81de5: a 1.5 kB tail held only
    # npm warnings and no gate's line).
    text = gates.stdout[-12000:] + (f"\n--- stderr, last lines ---\n{gates.stderr[-2000:]}" if gates.stderr.strip() else "")
    if gates.returncode:
        res = {"verdict": "repair", "stage": "gates", "class": "gates", "reason": "the local acceptance fails", "gates": text}
    else:
        r = subprocess.run([sys.executable, os.path.join(HERE, "snapshot.py"), "rehearse", "--repo", opts["repo"],
                            "--pr", opts["pr"]], capture_output=True, text=True)
        try:
            doc = json.loads(r.stdout.strip() or "{}")
        except ValueError:
            doc = {"verdict": "stop", "class": "provider", "reason": (r.stdout + r.stderr)[-1500:]}
        verdict = doc.get("verdict") or ("pass" if r.returncode == 0 else "stop")
        res = {"verdict": verdict, "stage": "rehearsal", "class": doc.get("class", ""),
               "reason": doc.get("reason", ""), "gates": text,
               "candidate": doc.get("candidate", ""), "url": doc.get("url", "")}
    out = json.dumps(res, sort_keys=True)
    if opts.get("out"):
        with open(opts["out"], "w") as f:
            f.write(out + "\n")
    print(out)
    return 1 if res["verdict"] == "stop" else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
