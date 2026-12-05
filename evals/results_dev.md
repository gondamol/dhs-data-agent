# Evaluation results

Generated 20261205T131436Z by `evals/run_evals.py` (split: dev).

| Setting | Value |
|---|---|
| Mode | LIVE (Claude API) |
| Model | `claude-opus-5-5` (effort `low`) |
| Prompt version | v2 |
| Max steps | 8 |
| Questions | 8 (7 answerable, 1 not available) |

## Summary

| Metric | Result |
|---|---|
| answer_accuracy | 86% (6/7) |
|   value | 100% (2/2) |
|   trend | 0% (0/1) |
|   county | 100% (1/1) |
|   compare | 100% (1/1) |
|   ranking | 100% (1/1) |
|   background | 100% (1/1) |
| indicator_choice | 100% (7/7) |
| false_not_available (answerable) | 0% (0/7) |
| not_available_correct (unanswerable) | 100% (1/1) |
| false_answers (unanswerable answered) | 0% (0/1) |
| unverified (all facts removed) | 0% (0/8) |
| facts_removed_by_grounding | 1 of 21 |
| errors_or_limits | 0% (0/8) |
| model_calls_mean | 3.6 |
| tool_calls_mean | 3.0 |
| latency_mean_s | 9.5 |
| latency_max_s | 15.2 |
| cost_per_question_usd | 0.0457 |
| cost_total_usd | 0.37 |

## Failures and removed facts

- **d03** (trend, answered): expected 0.9. Got: - In Kenya, the share of children wasted rose from 4% in the 2014 DHS to 4.9% in the 2022 DHS. [KE2014DHS, CN_NUTS_C_WH2, Total; KE2022DHS, CN_NUTS_C_WH2, Total]
- **d03** fact removed: cites unknown refs ['C5']: "That is a rise of 0.9 percentage points, or 22.5% compared with the 2014 level."

## Per question

| id | type | status | correct | calls | tools | cost | latency |
|---|---|---|---|---|---|---|---|
| d01 | value | answered | yes | 4 | 3 | $0.038 | 9.1s |
| d02 | value | answered | yes | 4 | 3 | $0.038 | 8.63s |
| d03 | trend | answered | no | 4 | 4 | $0.038 | 11.1s |
| d04 | county | answered | yes | 3 | 2 | $0.029 | 8.09s |
| d05 | compare | answered | yes | 4 | 5 | $0.039 | 9.43s |
| d06 | ranking | answered | yes | 4 | 3 | $0.120 | 15.25s |
| d07 | background | answered | yes | 3 | 2 | $0.034 | 7.92s |
| d08 | unavailable | not_available | yes | 3 | 2 | $0.029 | 6.41s |

Data: The DHS Program API (ICF). Gold answers are computed from the same API by `evals/build_questions.py`.
