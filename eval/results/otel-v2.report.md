# Eval report

Run `otel-v2`, model `claude-sonnet-5-5`, target commit `0c682831`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `44c698638431`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 lookup | arm1 | 9 | 9 | 0 | 0 | 1.00 | 44,342 | 0.055 | 4.8 | 12.7 |  | 0 |
| 1 lookup | arm2 | 9 | 9 | 0 | 0 | 1.00 | 46,908 | 0.056 | 3.4 | 12.4 |  | 0 |
| 2 semantic | arm1 | 12 | 10 | 2 | 0 | 0.92 | 58,148 | 0.070 | 5.3 | 16.8 |  | 0 |
| 2 semantic | arm2 | 12 | 7 | 4 | 1 | 0.75 | 85,782 | 0.087 | 5.7 | 20.3 |  | 0 |
| 3 multi-hop | arm1 | 12 | 12 | 0 | 0 | 1.00 | 52,597 | 0.077 | 4.2 | 17.7 |  | 0 |
| 3 multi-hop | arm2 | 12 | 12 | 0 | 0 | 1.00 | 49,680 | 0.077 | 3.6 | 17.1 |  | 0 |
| 4 cross-service | arm1 | 24 | 18 | 6 | 0 | 0.88 | 76,093 | 0.088 | 7.4 | 19.0 |  | 0 |
| 4 cross-service | arm2 | 24 | 16 | 8 | 0 | 0.83 | 100,832 | 0.099 | 6.7 | 21.2 |  | 0 |
| 6 change-localization | arm1 | 15 | 15 | 0 | 0 | 1.00 | 29,213 | 0.039 | 2.3 | 11.4 | 1.00 | 0 |
| 6 change-localization | arm2 | 15 | 15 | 0 | 0 | 1.00 | 36,120 | 0.047 | 2.4 | 13.1 | 1.00 | 0 |
| 7 stale-index | arm1 | 9 | 9 | 0 | 0 | 1.00 | 37,546 | 0.054 | 4.2 | 12.5 |  | 0 |
| 7 stale-index | arm2 | 9 | 9 | 0 | 0 | 1.00 | 69,836 | 0.074 | 5.4 | 17.0 |  | 0 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T2-02: arm2 scored 0.50 vs arm1 0.67
- T2-03: arm2 scored 0.67 vs arm1 1.00
- T2-04: arm2 scored 0.83 vs arm1 1.00
- T4-05: arm2 scored 0.67 vs arm1 0.83
- T4-07: arm2 scored 0.67 vs arm1 0.83
