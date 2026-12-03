# Changelog

## Unreleased

- First version as an installable pack: the workflows, the gates (`.shared/gates/`), the
  formats and engineering rules (`.shared/docs/`) and the review policies in one pack; a
  project holds only its product. `bdd-validate` runs the gates on a project by hand.
- The chain's bindings in the pack's manifest: label → bdd-requirements → bdd-split →
  bdd-ship → bdd-split.
- A run never names the pack by a path of that run in `docs/` (requirements.py refuses it).
- Model references are portable: every bdd alias is named in a list ending in a tier
  (`['@bdd-writer', large]`, `['@bdd-checker', medium]`, …), so `archon validate workflows`
  accepts the installed pack. On a server that defines the aliases nothing changes.
- The code is checked by another provider too: the README's alias block pins the delivery's
  writer (`@implementer`, Claude) and puts every node that judges it on Codex at the effort the
  review rates it (code and ux lenses and the verifiers high; scope, synthesis, other lenses,
  `settle-threads`, `ci` medium; the lens router low). The verifiers name their own alias first,
  `['@review-verify', '@reviewer', large]`. Without these server aliases the delivery falls back
  to the tiers, Claude on a Claude server.
- requirements.py counts a question as asked in an owner's log only where a line opens with a bold
  label made only of its id(s) (`**Q9** …`, `- **X7** …`, `1. **Q4, Q5** …`); an id cited in a
  question's text, a bold lead or a wrapped line ("the architect's Q22") no longer makes the gate
  call a question dropped (found by the real chain on bdd-t20).
