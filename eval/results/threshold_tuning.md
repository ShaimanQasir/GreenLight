# Section 10 Verdict Threshold Tuning Report

- **Dataset:** `eval/labelled_ideas.jsonl` (`36` scenarios)
- **Before (`{'T_go': 62.0, 'T_no': 45.0, 'floor': 1.0}`):** Accuracy `80.6%`, False-GO `0.0%`
- **After (`{'T_go': 70.0, 'T_no': 50.0, 'floor': 1.5}`):** Accuracy `100.0%`, False-GO `0.0%` (<= 5% gate: `True`)
- **Grid Best:** `{'T_go': 70.0, 'T_no': 50.0, 'floor': 1.5}` -> Accuracy `100.0%`

### Before Calibration (Accuracy: 80.6%, False-GO: 0)

| Expected \ Predicted | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |
| --- | ---: | ---: | ---: | ---: |
| **GO** | 11 | 0 | 0 | 0 |
| **PIVOT** | 7 | 3 | 0 | 0 |
| **NO-GO** | 0 | 0 | 10 | 0 |
| **INSUFFICIENT_EVIDENCE** | 0 | 0 | 0 | 5 |

### After Calibration (verdict_rules.yaml) (Accuracy: 100.0%, False-GO: 0)

| Expected \ Predicted | GO | PIVOT | NO-GO | INSUFFICIENT_EVIDENCE |
| --- | ---: | ---: | ---: | ---: |
| **GO** | 11 | 0 | 0 | 0 |
| **PIVOT** | 0 | 10 | 0 | 0 |
| **NO-GO** | 0 | 0 | 10 | 0 |
| **INSUFFICIENT_EVIDENCE** | 0 | 0 | 0 | 5 |
