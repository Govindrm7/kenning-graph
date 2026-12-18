# Eval report

Run `otel-xsvc-v1`, model `claude-sonnet-5-5`, target commit `0c682831`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `44c698638431`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 4 cross-service | arm1 | 30 | 20 | 10 | 0 | 0.83 | 81,318 | 0.098 | 7.1 | 24.8 |  | 0 |
| 4 cross-service | arm2 | 30 | 21 | 9 | 0 | 0.85 | 84,937 | 0.093 | 5.3 | 26.5 |  | 0 |
| 4 cross-service | arm3 | 30 | 18 | 12 | 0 | 0.80 | 88,582 | 0.093 | 5.9 | 27.0 |  | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T4-01: arm3 scored 0.67 vs arm2 1.00
- T4-05: arm2 scored 0.83 vs arm1 1.00
- T4-08: arm3 scored 0.67 vs arm2 1.00
