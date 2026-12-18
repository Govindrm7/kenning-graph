# Eval report

Run `grafana-coord-v1`, model `claude-sonnet-5-5`, target commit `7b66d77d`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `44c698638431`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 ownership | arm1 | 15 | 10 | 2 | 3 | 0.73 | 83,828 | 0.099 | 5.3 | 22.2 |  | 0 |
| 5 ownership | arm2 | 15 | 12 | 2 | 1 | 0.87 | 101,902 | 0.110 | 5.6 | 26.2 |  | 0 |
| 5 ownership | arm3 | 15 | 13 | 2 | 0 | 0.93 | 90,127 | 0.090 | 6.5 | 19.3 |  | 0 |
| 6 change-localization | arm1 | 15 | 10 | 5 | 0 | 0.83 | 90,432 | 0.100 | 6.8 | 21.1 | 0.95 | 0 |
| 6 change-localization | arm2 | 15 | 9 | 6 | 0 | 0.80 | 118,856 | 0.115 | 6.4 | 33.3 | 0.94 | 0 |
| 6 change-localization | arm3 | 15 | 9 | 6 | 0 | 0.80 | 110,037 | 0.110 | 8.1 | 22.5 | 0.94 | 0 |
| 7 stale-index | arm1 | 12 | 11 | 1 | 0 | 0.96 | 89,648 | 0.098 | 6.6 | 18.6 |  | 0 |
| 7 stale-index | arm2 | 12 | 12 | 0 | 0 | 1.00 | 103,977 | 0.100 | 6.2 | 32.0 |  | 0 |
| 7 stale-index | arm3 | 12 | 9 | 1 | 2 | 0.79 | 75,697 | 0.079 | 4.7 | 16.8 |  | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T6-02: arm2 scored 0.50 vs arm1 0.67
- T6-04: arm3 scored 0.83 vs arm2 1.00
- T6-05: arm2 scored 0.50 vs arm1 0.67
- T7-03: arm3 scored 0.83 vs arm2 1.00
- T7-04: arm3 scored 0.33 vs arm2 1.00
