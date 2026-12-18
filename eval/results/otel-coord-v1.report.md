# Eval report

Run `otel-coord-v1`, model `claude-sonnet-5-5`, target commit `0c682831`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `44c698638431`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 change-localization | arm1 | 12 | 10 | 2 | 0 | 0.92 | 87,499 | 0.096 | 10.2 | 26.4 | 0.97 | 0 |
| 6 change-localization | arm2 | 12 | 10 | 2 | 0 | 0.92 | 116,566 | 0.111 | 7.7 | 28.5 | 0.94 | 0 |
| 6 change-localization | arm3 | 12 | 10 | 2 | 0 | 0.92 | 94,269 | 0.095 | 8.8 | 25.6 | 0.96 | 0 |
| 7 stale-index | arm1 | 12 | 11 | 1 | 0 | 0.96 | 51,882 | 0.062 | 5.4 | 15.9 |  | 0 |
| 7 stale-index | arm2 | 12 | 12 | 0 | 0 | 1.00 | 66,855 | 0.074 | 5.1 | 18.0 |  | 0 |
| 7 stale-index | arm3 | 12 | 12 | 0 | 0 | 1.00 | 65,930 | 0.075 | 7.2 | 17.8 |  | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T6-01: arm3 scored 0.83 vs arm2 1.00
