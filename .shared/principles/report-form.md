## What you return

Your reply is one JSON object, in the shape your answer format gives. Its parts:

- `findings`: each failure you showed. `id` (F1, F2, …; a finding still open from your last
  report keeps its id), `where` (path:line, or the command), `shows` (the command or input, and
  what happened), `expected` (the words of the task, a decision or a rule), `for` (`writer`, or
  `person` for a contradiction), `ids` (the ids of the decisions or rules it quotes; empty when it
  quotes only the task text), `smaller` (the smaller fix, when the fix needs new machinery; else
  empty).
- `answers`: one line for each finding your last report left open that the writer answered:
  `finding` (its id), `writer` (the writer's answer, quoted), `state` (`closed` when the answer or
  the code settles it, `stands` when it does not; a finding that stands is also in `findings`,
  with the same id), `why`.
- `review_ids`: one line for every id in the order's `review` list: `id`, `state` (`met`,
  `not met` or `not due`), `saw` (what you observed), `finding` (the id of the finding that shows
  a `not met`, or several ids separated by commas; else empty).
- `elsewhere`: each check you could not run here: `check`, `who` (who can make it), `when`.
- `notes`: what you saw that blocks nothing.
- `stopped`: empty, unless the machine itself is broken (a tool the review needs will not start);
  then what failed, and nothing else matters.

You do not write a verdict. A script computes it from `findings` alone.
