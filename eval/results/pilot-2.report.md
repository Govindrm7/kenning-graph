# Eval report

Run `pilot-2`, model `claude-sonnet-5-5`, target commit `bf5eb823`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `c190f276a495`.

**4 of 4 grades are provisional** (automatic suggestions). Finish the review sheet before drawing conclusions.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 lookup | arm1 | 1 | 1 | 0 | 0 | 1.00 | 24,781 | 0.031 | 2.0 | 11.4 | 0 |
| 1 lookup | arm2 | 1 | 1 | 0 | 0 | 1.00 | 17,599 | 0.029 | 1.0 | 9.4 | 0 |
| 4 cross-service | arm1 | 1 | 0 | 1 | 0 | 0.50 | 33,576 | 0.054 | 3.0 | 13.9 | 0 |
| 4 cross-service | arm2 | 1 | 0 | 1 | 0 | 0.50 | 46,373 | 0.060 | 3.0 | 14.6 | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

None found.
