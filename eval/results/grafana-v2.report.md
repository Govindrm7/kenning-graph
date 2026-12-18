# Eval report

Run `grafana-v2`, model `claude-sonnet-5-5`, target commit `7b66d77d`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `44c698638431`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 lookup | arm1 | 9 | 9 | 0 | 0 | 1.00 | 53,809 | 0.075 | 4.6 | 14.8 |  | 0 |
| 1 lookup | arm2 | 9 | 9 | 0 | 0 | 1.00 | 63,400 | 0.077 | 4.9 | 22.2 |  | 0 |
| 2 semantic | arm1 | 12 | 12 | 0 | 0 | 1.00 | 53,898 | 0.092 | 4.1 | 14.9 |  | 0 |
| 2 semantic | arm2 | 12 | 10 | 1 | 1 | 0.88 | 82,765 | 0.101 | 5.3 | 25.9 |  | 0 |
| 3 multi-hop | arm1 | 12 | 12 | 0 | 0 | 1.00 | 69,691 | 0.089 | 5.4 | 17.2 |  | 0 |
| 3 multi-hop | arm2 | 12 | 12 | 0 | 0 | 1.00 | 95,225 | 0.102 | 6.3 | 28.6 |  | 0 |
| 4 cross-service | arm1 | 18 | 11 | 7 | 0 | 0.81 | 104,439 | 0.118 | 9.8 | 24.1 |  | 0 |
| 4 cross-service | arm2 | 18 | 14 | 4 | 0 | 0.89 | 139,620 | 0.135 | 9.2 | 40.0 |  | 0 |
| 5 ownership | arm1 | 15 | 12 | 3 | 0 | 0.90 | 84,851 | 0.094 | 6.1 | 21.4 |  | 0 |
| 5 ownership | arm2 | 15 | 7 | 3 | 5 | 0.57 | 93,176 | 0.097 | 5.7 | 24.4 |  | 0 |
| 6 change-localization | arm1 | 15 | 13 | 2 | 0 | 0.93 | 56,412 | 0.076 | 4.1 | 18.0 | 0.92 | 0 |
| 6 change-localization | arm2 | 15 | 15 | 0 | 0 | 1.00 | 50,104 | 0.076 | 3.0 | 17.1 | 0.95 | 0 |
| 7 stale-index | arm1 | 12 | 6 | 3 | 3 | 0.62 | 57,131 | 0.074 | 4.2 | 13.4 |  | 0 |
| 7 stale-index | arm2 | 12 | 7 | 2 | 3 | 0.67 | 81,900 | 0.085 | 4.4 | 25.0 |  | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T2-02: arm2 scored 0.83 vs arm1 1.00
- T2-04: arm2 scored 0.67 vs arm1 1.00
- T5-02: arm2 scored 0.33 vs arm1 0.83
- T5-03: arm2 scored 0.50 vs arm1 0.67
- T5-04: arm2 scored 0.00 vs arm1 1.00
