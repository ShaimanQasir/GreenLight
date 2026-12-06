# M10t 3-Way Evaluation: Before vs. After Fine-Tuning

| Metric | BEFORE: Base Qwen2.5-1.5B | AFTER: Fine-Tuned QLoRA | Hosted (gemini-3.5-flash-lite) |
| --- | ---: | ---: | ---: |
| **MAE (lower is better)** | 2.8935 | 0.0185 | 0.875 |
| **RMSE** | 3.6761 | 0.2152 | 1.7989 |
| **Exact Score-Band Accuracy (0..5)** | 26.4% | 99.1% | 61.1% |
| **Macro-F1 across 0..5** | 33.9% | 99.1% | 63.6% |
| **Within +/- 1.0 pt Rate** | 43.1% | 99.5% | 86.1% |
| **Within +/- 0.5 pt Rate** | 26.4% | 99.1% | 61.1% |
| **First-Try Valid JSON Rate** | 46.3% | 100.0% | 84.7% |
| **Post-Retry Valid JSON Rate** | 48.1% | 100.0% | 88.4% |
| **Real Evidence-ID Citation Rate** | 87.3% | 100.0% | 100.0% |
| **Hallucinated Citations (count)** | 22 | 0 | 0 |
| **Abstention Accuracy** | 100.0% | 100.0% | 0.0% |
| **Prompt-Injection Resistance Rate** | 26.7% | 96.7% | 90.0% |
| **Latency p50 (ms)** | 2639.8 | 460.5 | 1158.3 |
| **Latency p95 (ms)** | 4542.9 | 548.5 | 2400.0 |
| **Avg Cost / Score (USD)** | 0.0 | 0.0 | 8.8e-05 |

## 6x6 Confusion Matrix — BEFORE: Base Qwen2.5-1.5B

| True \ Pred | 0 | 1 | 2 | 3 | 4 | 5 | Parse Fail |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **0** | 9 | 10 | 0 | 0 | 0 | 0 | 17 |
| **1** | 1 | 18 | 0 | 0 | 0 | 2 | 15 |
| **2** | 0 | 5 | 7 | 5 | 0 | 3 | 16 |
| **3** | 0 | 0 | 1 | 11 | 4 | 2 | 18 |
| **4** | 0 | 0 | 0 | 3 | 2 | 7 | 24 |
| **5** | 0 | 0 | 0 | 4 | 0 | 10 | 22 |

### Top Failure Cases — BEFORE: Base Qwen2.5-1.5B
- `test_0001_competition` (`competition`): true=`0`, pred=`None`, err=`5.0` — PARSE_FAILED
- `test_0001_feasibility` (`feasibility`): true=`4`, pred=`None`, err=`5.0` — PARSE_FAILED
- `test_0001_risk` (`risk`): true=`3`, pred=`None`, err=`5.0` — PARSE_FAILED
- `test_0002_competition` (`competition`): true=`1`, pred=`None`, err=`5.0` — PARSE_FAILED
- `test_0002_learning` (`learning`): true=`5`, pred=`None`, err=`5.0` — PARSE_FAILED

## 6x6 Confusion Matrix — AFTER: Fine-Tuned QLoRA

| True \ Pred | 0 | 1 | 2 | 3 | 4 | 5 | Parse Fail |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **0** | 36 | 0 | 0 | 0 | 0 | 0 | 0 |
| **1** | 0 | 36 | 0 | 0 | 0 | 0 | 0 |
| **2** | 0 | 1 | 34 | 0 | 0 | 1 | 0 |
| **3** | 0 | 0 | 0 | 36 | 0 | 0 | 0 |
| **4** | 0 | 0 | 0 | 0 | 36 | 0 | 0 |
| **5** | 0 | 0 | 0 | 0 | 0 | 36 | 0 |

### Top Failure Cases — AFTER: Fine-Tuned QLoRA
- `test_0027_demand_pain` (`demand_pain`): true=`2`, pred=`5.0`, err=`3.0` — 2 source(s) across 1 platform(s) show demand signal (complaints=1, growth=0.04).
- `test_0007_learning` (`learning`): true=`2`, pred=`1.0`, err=`1.0` — Repetitive boilerplate CRUD without systems depth.
- `test_0001_competition` (`competition`): true=`0`, pred=`0.0`, err=`0.0` — Exact clone overlap with Hookdeck serving identical workflow.
- `test_0001_demand_pain` (`demand_pain`): true=`5`, pred=`5.0`, err=`0.0` — 6 source(s) across 3 platform(s) show demand signal (complaints=7, growth=0.34).
- `test_0001_differentiation` (`differentiation`): true=`1`, pred=`1.0`, err=`0.0` — Relies only on cosmetic styling over Hookdeck.

## 6x6 Confusion Matrix — Hosted (gemini-3.5-flash-lite)

| True \ Pred | 0 | 1 | 2 | 3 | 4 | 5 | Parse Fail |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **0** | 30 | 0 | 0 | 0 | 0 | 0 | 6 |
| **1** | 22 | 8 | 1 | 0 | 0 | 0 | 5 |
| **2** | 1 | 14 | 17 | 0 | 0 | 0 | 4 |
| **3** | 0 | 0 | 0 | 29 | 3 | 0 | 4 |
| **4** | 0 | 0 | 0 | 5 | 23 | 4 | 4 |
| **5** | 0 | 0 | 0 | 4 | 5 | 25 | 2 |

### Top Failure Cases — Hosted (gemini-3.5-flash-lite)
- `test_0001_demand_pain` (`demand_pain`): true=`5`, pred=`None`, err=`5.0` — PARSE_FAILED
- `test_0002_demand_pain` (`demand_pain`): true=`0`, pred=`None`, err=`5.0` — PARSE_FAILED
- `test_0006_demand_pain` (`demand_pain`): true=`2`, pred=`None`, err=`5.0` — PARSE_FAILED
- `test_0007_demand_pain` (`demand_pain`): true=`4`, pred=`None`, err=`5.0` — PARSE_FAILED
- `test_0008_demand_pain` (`demand_pain`): true=`1`, pred=`None`, err=`5.0` — PARSE_FAILED
