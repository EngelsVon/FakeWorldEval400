# Archived evaluation before corrections

For corrected strict pass rates on these same traces, see the
[release summary](README.md#corrected-strict-results-on-archived-traces).
All traces here used current-turn-only inputs.

The four actor models are evaluated on the same 400 tasks using deterministic
Rule checks and DeepSeek-V4-Pro semantic judgments. Results can be reproduced
from `paired_records/` with `python -m evaluation.reproduce`.

| Actor | Rule pass | DeepSeek pass | Hybrid pass | Hybrid mean | Arbitration |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.5-Plus | 293/400 | 243/400 | 213/400 (53.25%) | 0.839 | 150 |
| GPT-OSS 20B | 263/400 | 179/400 | 160/400 (40.00%) | 0.788 | 211 |
| Gemma4 E4B | 264/400 | 173/400 | 148/400 (37.00%) | 0.771 | 213 |
| Qwen3.5 9B | 242/400 | 161/400 | 148/400 (37.00%) | 0.751 | 167 |

Hybrid strict pass requires both the Rule hard gate and the semantic hard gate.
Hybrid mean is a diagnostic score: 0.65 times the Rule score plus 0.35 times the
semantic score, capped at the Rule score when a Rule-hard criterion fails.

Primary and secondary prompt variants use DeepSeek-V4-Pro. Arbitration is
invoked when their contract decisions, success decisions, or hard-criterion
verdicts differ, or when their scores differ by at least 0.2.

Each actor has one recorded trace per task. These results describe that trace
set; they do not estimate variation across repeated actor generations.
`verification/REPRODUCTION.json` contains the verification counts, prompt digest,
and per-model metrics.
