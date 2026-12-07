# The paths a ticket names are checked before anything is written (.bdd/tickets.ts).
BUN="${BDD_BUN:-bun}"
mkdir -p "$FAKE_ROOT/checkout" && cd "$FAKE_ROOT/checkout"
"$BUN" --preload "$FAKES/lib/archon-stub.ts" "$FAKES/tickets/check.ts"
