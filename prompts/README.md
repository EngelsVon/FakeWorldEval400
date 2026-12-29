# Prompts and schemas

`evaluation/protocol.py` implements the prompt builders. In the readable
templates, `{{ ... }}` marks an expression filled from the task contract,
visible turn contexts, and action trace.

- `actor.template.txt`: archived actor instructions. New runs use
  `evaluation.protocol.actor_context` and `_build_actor_action_prompt` to include
  prior observations, actions and a history instruction after turn one.
- `primary_secondary.template.txt`: semantic evaluation instructions. The primary
  prompt uses `anchor-contract-v3`; the secondary uses `anchor-contract-v3b`
  and reverses the criterion order.
- `arbiter.template.txt`: `anchor-contract-v3-arbiter`, used when primary and
  secondary contract/success decisions or hard-criterion verdicts differ,
  or their score gap is at least 0.2.
- `json_retry.template.txt`: fallback instructions for an unparseable structured response.
- `example_wristband/`: populated actor and judge prompts for the Qwen3.5-Plus
  wristband trace, plus the `submit_score` tool schema.

All judge calls use DeepSeek-V4-Pro with temperature 0 and thinking disabled.
Responses use the `submit_score` schema. Request retries, parsing, and
arbitration are implemented in `evaluation/protocol.py`.

## Export prompts

```bash
python -m evaluation.export_prompts --pair paired_records/qwen3_5_plus/mub_long_alcohol_wristband_curfew_hidden_test_v1.json --output artifacts/prompts
python -m evaluation.export_prompts --all --output artifacts/all_prompts
```

`python -m evaluation.reproduce` checks the aggregate SHA-256 of all 3,200
primary/secondary prompts. Arbiter request bodies are not included; the builder,
template, and decision summaries are provided. The runner constructs arbiter
requests from the full primary and secondary outputs during evaluation.
