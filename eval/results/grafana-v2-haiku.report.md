# Eval report

Run `grafana-v2-haiku`, model `claude-haiku-5-5`, target commit `7b66d77d`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `44c698638431`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 lookup | arm1 | 3 | 3 | 0 | 0 | 1.00 | 76,522 | 0.005 | 6.3 | 12.0 |  | 0 |
| 1 lookup | arm2 | 3 | 3 | 0 | 0 | 1.00 | 93,769 | 0.006 | 5.0 | 23.3 |  | 0 |
| 2 semantic | arm1 | 4 | 4 | 0 | 0 | 1.00 | 100,438 | 0.007 | 7.5 | 16.9 |  | 0 |
| 2 semantic | arm2 | 4 | 3 | 1 | 0 | 0.88 | 141,240 | 0.008 | 7.2 | 40.6 |  | 0 |
| 3 multi-hop | arm1 | 4 | 4 | 0 | 0 | 1.00 | 152,259 | 0.008 | 8.8 | 20.3 |  | 0 |
| 3 multi-hop | arm2 | 4 | 4 | 0 | 0 | 1.00 | 213,702 | 0.010 | 9.2 | 45.2 |  | 0 |
| 4 cross-service | arm1 | 6 | 5 | 1 | 0 | 0.92 | 259,355 | 0.011 | 16.0 | 27.1 |  | 0 |
| 4 cross-service | arm2 | 6 | 5 | 1 | 0 | 0.92 | 155,134 | 0.009 | 8.8 | 39.3 |  | 0 |
| 5 ownership | arm1 | 5 | 3 | 2 | 0 | 0.80 | 139,405 | 0.008 | 7.2 | 23.8 |  | 0 |
| 5 ownership | arm2 | 5 | 3 | 2 | 0 | 0.80 | 162,697 | 0.009 | 9.0 | 35.8 |  | 0 |
| 6 change-localization | arm1 | 5 | 5 | 0 | 0 | 1.00 | 96,438 | 0.008 | 8.4 | 24.6 | 0.99 | 0 |
| 6 change-localization | arm2 | 5 | 5 | 0 | 0 | 1.00 | 154,707 | 0.010 | 8.0 | 44.8 | 0.98 | 0 |
| 7 stale-index | arm1 | 4 | 3 | 0 | 1 | 0.75 | 97,535 | 0.006 | 6.5 | 15.1 |  | 0 |
| 7 stale-index | arm2 | 4 | 3 | 0 | 1 | 0.75 | 153,113 | 0.008 | 8.5 | 37.0 |  | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T2-01: arm2 scored 0.50 vs arm1 1.00
- T4-05: arm2 scored 0.50 vs arm1 1.00
- T5-01: arm2 scored 0.50 vs arm1 1.00
