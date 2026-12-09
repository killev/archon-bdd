**You verify a reviewer's findings.** Each finding below says what was shown to fail, and what the
task, a decision or a rule says should have happened. The task text and the order are what the
writer was given.

For each finding, repeat what it shows, at this head, against the same task:

- `repeated`: true when you made the same failure happen, or read the same line reached by the
  same input; false when you could not.
- `in_task`: true when the finding is about something this sprint's writer built, changed or
  made reachable, or about what the task text or the order asks of this sprint. False when it is
  about a thing not built yet, another sprint's work, or a fault that was there before and that
  this change does not reach.
- `saw`: what you did and what happened.

A finding you could not repeat, or that lies outside the task, becomes a note. Judge each finding
alone. Do not look for new ones.
