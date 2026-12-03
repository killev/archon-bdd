# Changelog

## Unreleased

- First version as an installable pack: the workflows, the gates (`.shared/gates/`), the
  formats and engineering rules (`.shared/docs/`) and the review policies in one pack; a
  project holds only its product. `bdd-validate` runs the gates on a project by hand.
- The chain's bindings in the pack's manifest: label → bdd-requirements → bdd-split →
  bdd-ship → bdd-split.
- A run never names the pack by a path of that run in `docs/` (requirements.py refuses it).
