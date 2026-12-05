# Evaluation results

Generated 20261205T132754Z by `evals/run_evals.py` (split: eval).

| Setting | Value |
|---|---|
| Mode | LIVE (Claude API) |
| Model | `claude-opus-5-5` (effort `low`) |
| Prompt version | v2 |
| Max steps | 8 |
| Questions | 40 (33 answerable, 7 not available) |

## Summary

| Metric | Result |
|---|---|
| answer_accuracy | 94% (31/33) |
|   value | 100% (8/8) |
|   trend | 86% (6/7) |
|   county | 83% (5/6) |
|   compare | 100% (5/5) |
|   background | 100% (4/4) |
|   ranking | 100% (3/3) |
| indicator_choice | 91% (30/33) |
| false_not_available (answerable) | 0% (0/33) |
| not_available_correct (unanswerable) | 100% (7/7) |
| false_answers (unanswerable answered) | 0% (0/7) |
| unverified (all facts removed) | 2% (1/40) |
| facts_removed_by_grounding | 4 of 92 |
| errors_or_limits | 0% (0/40) |
| model_calls_mean | 3.3 |
| tool_calls_mean | 3.0 |
| latency_mean_s | 8.9 |
| latency_max_s | 13.0 |
| cost_per_question_usd | 0.0386 |
| cost_total_usd | 1.54 |

## Failures and removed facts

- **t02** (trend, answered): expected -74. Got: - The 2003 Kenya DHS put the under-five mortality rate at 115 deaths per 1,000 live births for the five years before the survey (confidence interval 100–129). [KE2003DHS, CM_ECMT_C_U5M, 0-4]
- **t02** fact removed: number 64.4 not found in cited refs: "The rate fell by 74 deaths per 1,000 live births between the two surveys, a drop of about 64.4%."
- **s02** (county, unverified): expected 11.1. Got: I could not verify the numbers in my answer against the DHS data, so I am not showing it. Try rephrasing the question.
- **s02** fact removed: number 2 not found in cited refs: "In the 2022 Kenya DHS, 11.1% of children in Nairobi were stunted, meaning their height for age was more than 2 standard deviations below the WHO stand"
- **c05** fact removed: number 95 not found in cited refs: "In the 1998 DHS, the under-five mortality rate for the five years before the survey was 111 deaths per 1,000 live births (95% CI 97 to 126)."
- **c05** fact removed: number 95 not found in cited refs: "In the 2022 DHS, it was 41 deaths per 1,000 live births (95% CI 37 to 45)."

## Per question

| id | type | status | correct | calls | tools | cost | latency |
|---|---|---|---|---|---|---|---|
| a01 | value | answered | yes | 3 | 3 | $0.032 | 7.49s |
| a02 | value | answered | yes | 3 | 2 | $0.036 | 6.53s |
| a03 | value | answered | yes | 3 | 2 | $0.035 | 8.34s |
| a04 | value | answered | yes | 3 | 3 | $0.031 | 6.47s |
| a05 | value | answered | yes | 3 | 2 | $0.034 | 8.15s |
| a06 | value | answered | yes | 3 | 2 | $0.031 | 6.28s |
| a07 | value | answered | yes | 3 | 3 | $0.031 | 7.23s |
| a08 | value | answered | yes | 3 | 2 | $0.032 | 7.77s |
| t01 | trend | answered | yes | 4 | 3 | $0.034 | 9.67s |
| t02 | trend | answered | no | 4 | 4 | $0.044 | 12.81s |
| t03 | trend | answered | yes | 4 | 4 | $0.044 | 9.84s |
| t04 | trend | answered | yes | 4 | 3 | $0.048 | 10.95s |
| t05 | trend | answered | yes | 4 | 4 | $0.043 | 9.34s |
| t06 | trend | answered | yes | 5 | 5 | $0.050 | 12.58s |
| t07 | trend | answered | yes | 4 | 4 | $0.038 | 11.07s |
| s01 | county | answered | yes | 3 | 3 | $0.031 | 6.71s |
| s02 | county | unverified | no | 3 | 3 | $0.031 | 8.02s |
| s03 | county | answered | yes | 3 | 2 | $0.032 | 8.38s |
| s04 | county | answered | yes | 3 | 3 | $0.031 | 5.58s |
| s05 | county | answered | yes | 3 | 3 | $0.036 | 6.85s |
| s06 | county | answered | yes | 3 | 2 | $0.032 | 7.89s |
| c01 | compare | answered | yes | 4 | 5 | $0.039 | 12.09s |
| c02 | compare | answered | yes | 4 | 4 | $0.042 | 10.53s |
| c03 | compare | answered | yes | 4 | 5 | $0.052 | 12.99s |
| c04 | compare | answered | yes | 4 | 5 | $0.042 | 12.43s |
| c05 | compare | answered | yes | 4 | 3 | $0.042 | 9.73s |
| b01 | background | answered | yes | 3 | 2 | $0.031 | 8.88s |
| b02 | background | answered | yes | 4 | 4 | $0.048 | 11.53s |
| b03 | background | answered | yes | 3 | 2 | $0.031 | 7.08s |
| b04 | background | answered | yes | 4 | 3 | $0.068 | 9.32s |
| r01 | ranking | answered | yes | 4 | 3 | $0.065 | 10.79s |
| r02 | ranking | answered | yes | 4 | 3 | $0.068 | 9.51s |
| r03 | ranking | answered | yes | 4 | 4 | $0.070 | 11.4s |
| u01 | unavailable | not_available | yes | 3 | 3 | $0.031 | 8.7s |
| u02 | unavailable | not_available | yes | 3 | 3 | $0.038 | 8.7s |
| u03 | unavailable | not_available | yes | 3 | 3 | $0.032 | 8.11s |
| u04 | unavailable | not_available | yes | 1 | 0 | $0.015 | 3.02s |
| u05 | unavailable | not_available | yes | 2 | 1 | $0.016 | 4.81s |
| u06 | unavailable | not_available | yes | 3 | 3 | $0.040 | 12.24s |
| u07 | unavailable | not_available | yes | 1 | 0 | $0.016 | 4.67s |

Data: The DHS Program API (ICF). Gold answers are computed from the same API by `evals/build_questions.py`.
