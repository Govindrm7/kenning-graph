# Eval report

Run `ob-local-qwen3`, model `qwen3:8b`, target commit `bf5eb823`, Graphify `graphify 0.9.130`, Claude Code `2.1.295 (Claude Code)`, prompt `44c698638431`.

| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ | Mean tool calls | Mean seconds | File F1 | Errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 lookup | arm1 | 5 | 0 | 1 | 4 | 0.10 | 20,391 | 0.091 | 2.6 | 370.7 |  | 0 |
| 1 lookup | arm2 | 5 | 1 | 1 | 3 | 0.30 | 26,664 | 0.096 | 2.6 | 468.5 |  | 0 |
| 1 lookup | arm3 | 5 | 0 | 3 | 2 | 0.30 | 22,609 | 0.098 | 2.4 | 438.6 |  | 0 |
| 2 semantic | arm1 | 5 | 2 | 0 | 3 | 0.40 | 12,309 | 0.064 | 2.0 | 318.6 |  | 0 |
| 2 semantic | arm2 | 5 | 0 | 0 | 5 | 0.00 | 17,053 | 0.077 | 1.8 | 384.2 |  | 0 |
| 2 semantic | arm3 | 5 | 2 | 0 | 3 | 0.40 | 16,175 | 0.082 | 2.0 | 396.3 |  | 0 |
| 3 multi-hop | arm1 | 5 | 0 | 0 | 5 | 0.00 | 13,961 | 0.070 | 1.6 | 319.4 |  | 0 |
| 3 multi-hop | arm2 | 5 | 1 | 0 | 4 | 0.20 | 26,196 | 0.120 | 3.0 | 502.9 |  | 0 |
| 3 multi-hop | arm3 | 5 | 3 | 0 | 2 | 0.60 | 19,678 | 0.095 | 2.2 | 394.6 |  | 0 |
| 4 cross-service | arm1 | 5 | 0 | 0 | 5 | 0.00 | 16,458 | 0.078 | 2.2 | 288.1 |  | 0 |
| 4 cross-service | arm2 | 5 | 0 | 0 | 5 | 0.00 | 29,209 | 0.128 | 3.4 | 467.2 |  | 0 |
| 4 cross-service | arm3 | 5 | 0 | 0 | 5 | 0.00 | 15,314 | 0.085 | 3.8 | 518.2 |  | 1 |

## Isolation check

No violations seen in any session's init event.

## Regressions

- T1-01: arm3 scored 0.50 vs arm2 1.00
- T1-04: arm3 scored 0.00 vs arm2 0.50
- T2-02: arm2 scored 0.00 vs arm1 1.00
- T2-05: arm2 scored 0.00 vs arm1 1.00
