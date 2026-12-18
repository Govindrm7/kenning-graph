# Eval report

Run `grafana-fresh-v1`, model `claude-sonnet-5-5`, target commit `7b66d77d`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `44c698638431`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 ownership | arm1 | 12 | 10 | 0 | 2 | 0.83 | 43,664 | 0.067 | 2.2 | 13.1 |  | 0 |
| 5 ownership | arm3 | 12 | 9 | 0 | 3 | 0.75 | 40,371 | 0.055 | 2.1 | 11.3 |  | 0 |
| 6 change-localization | arm1 | 6 | 5 | 1 | 0 | 0.92 | 79,292 | 0.094 | 7.5 | 18.3 | 0.97 | 0 |
| 6 change-localization | arm3 | 6 | 6 | 0 | 0 | 1.00 | 94,086 | 0.102 | 7.5 | 22.0 | 1.00 | 0 |
| 7 stale-index | arm1 | 12 | 12 | 0 | 0 | 1.00 | 93,671 | 0.097 | 7.3 | 19.2 |  | 0 |
| 7 stale-index | arm3 | 12 | 11 | 1 | 0 | 0.96 | 95,583 | 0.098 | 7.2 | 21.8 |  | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T5-04: arm3 scored 0.00 vs arm1 0.33
- T7-03: arm3 scored 0.83 vs arm1 1.00
