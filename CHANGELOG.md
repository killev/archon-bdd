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
- The code is reviewed by another provider too: the README's alias block pins the delivery's
  writer (`@implementer`, Claude) and puts its review on Codex (`@reviewer` at effort high,
  `@review-seams`, `-errors`, `-docs`, `-simplify` at medium, `@review-route` at low). Without
  these server aliases the delivery's review falls back to the tiers, Claude on a Claude server.
