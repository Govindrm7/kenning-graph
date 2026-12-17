# Eval report

Run `phase0`, model `claude-sonnet-5-5`, target commit `bf5eb823`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `c190f276a495`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 lookup | arm1 | 15 | 15 | 0 | 0 | 1.00 | 24,200 | 0.033 | 2.2 | 7.9 |  | 0 |
| 1 lookup | arm2 | 15 | 15 | 0 | 0 | 1.00 | 28,308 | 0.037 | 1.9 | 7.8 |  | 0 |
| 2 semantic | arm1 | 15 | 12 | 2 | 1 | 0.87 | 31,824 | 0.044 | 3.5 | 12.2 |  | 0 |
| 2 semantic | arm2 | 15 | 13 | 2 | 0 | 0.93 | 41,617 | 0.053 | 3.3 | 13.2 |  | 0 |
| 3 multi-hop | arm1 | 15 | 15 | 0 | 0 | 1.00 | 31,667 | 0.044 | 3.7 | 10.8 |  | 0 |
| 3 multi-hop | arm2 | 15 | 15 | 0 | 0 | 1.00 | 40,744 | 0.056 | 3.0 | 11.6 |  | 0 |
| 4 cross-service | arm1 | 15 | 13 | 1 | 1 | 0.90 | 36,777 | 0.055 | 4.0 | 14.0 |  | 0 |
| 4 cross-service | arm2 | 15 | 14 | 0 | 1 | 0.93 | 53,602 | 0.065 | 4.3 | 15.0 |  | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T4-01: arm2 scored 0.67 vs arm1 1.00
