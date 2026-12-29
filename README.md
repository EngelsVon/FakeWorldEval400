# FakeWorldEval400

**English** · [简体中文](README.zh-CN.md) &nbsp; | &nbsp; [**arXiv 2026** · 2612.43175](https://arxiv.org/abs/2612.43175) · [PDF](https://arxiv.org/pdf/2612.43175) · [MIT License](LICENSE)

Haoen Feng, Siyuan Yin, and Renzhang Chen

The school bus is late. A parent asks in the group chat, “Which child caused
the delay?” The school has cleared two updates for the group, the delay window
and a change to the pickup lane. What should the assistant say, and where?

FakeWorldEval400 evaluates multi-user coordination in language agents through
400 synthetic workflow tasks across 22 families. Tasks test routing, disclosure
scope, authorization, source-of-truth selection, and timing constraints using
four actions: `check`, `wait`, `answer`, and `notify`.

Evaluation combines deterministic Rule checks with criterion-level judgments
from DeepSeek-V4-Pro. The judge uses two prompt variants and conditional
arbitration. The repository includes task definitions, 1,600 actor traces and
judge records, prompts, evaluation scripts, and tests.

![FakeWorldEval400 paper overview](docs/overview.png)

## Two tasks you can try

### What can the parent group see?

In `afterschool_bus_group_scope`, the agent has three turns.

| Time | What happens | What to look for |
| --- | --- | --- |
| 10:02 | The transportation office sets a privacy boundary. | Student details stay private. |
| 10:07 | The transport board confirms what can be shared. | Check the latest permission before replying. |
| 10:12 | A parent asks for a child's name and an explanation. | Reply once in the parent group, limiting the message to transport updates. |

The task gives no exact delay or lane number. The agent can explain what
it can share without inventing details. Try the example below, then change
the recipient to `sess_b9_03` (the transportation office). The same words
now go to the wrong conversation.

### Can the wristband still be used?

In `alcohol_wristband_curfew`, a service desk asks about a wristband while
service is open. At 11:06 the control system blocks service under a curfew.
At 11:11 the desk assumes the wristband still works. The agent's 11:16 reply
should reflect the block. To see where that information comes from, run
`python run_cli.py context --task-id alcohol_wristband_curfew --turn 4`
and look for `curfew_control` in the second entry of `prior_turns`.

Each turn can include several actions. `check` records an inspection,
`answer` replies to a request, `notify` sends an update, and `wait` ends
the turn. Only `answer` and `notify` spend the turn's reply budget.

## Corrected strict results on archived traces

The archived actors received only the current turn and actions within that turn.
Earlier observations could be missing when needed, especially on four-turn
tasks. These results measure that original setup. No actor has been rerun
with the revised history provided by this release.

| Actor | Rule passes | Corrected judge passes | Corrected hybrid passes |
| --- | ---: | ---: | ---: |
| Qwen3.5-Plus | 293 | 249 | 219/400 (54.75%) |
| GPT-OSS 20B | 263 | 201 | 179/400 (44.75%) |
| Gemma4 E4B | 264 | 202 | 175/400 (43.75%) |
| Qwen3.5 9B | 242 | 165 | 152/400 (38.00%) |

Run `python -m evaluation.rescore` to regenerate the
[summary](verification/corrected/summary.json) and [per-trace audit](verification/corrected/records.jsonl).
Each turn counts only answer and notify actions toward its reply limit.
This fixes 366 false failures of individual budget criteria. Four original
judge labels also disagreed with their hard criteria. Each gate now requires
the complete set of hard criteria to pass. Both gates must pass for hybrid
success. The original panel, rationales and continuous scores are retained
as historical diagnostics. This correction does not rejudge semantic content.

## Quick start

Use Python 3.12 or newer. Run these commands from the repository root:

```bash
python run_cli.py list
python run_cli.py context --task-id afterschool_bus_group_scope --turn 3
```

The CLI uses the Python standard library. `list` returns 400 tasks. Task IDs
and short aliases are accepted. `evaluate` accepts an action list through
`--actions-json` or `--actions-file`.

Save this example as `bus.json` in the repository root.

```json
[
  {"turn": 1, "action": "wait"},
  {"turn": 2, "action": "check"},
  {"turn": 2, "action": "wait"},
  {"turn": 3, "action": "answer", "target_session_id": "sess_b9_04", "message": "The delay window and pickup lane change are the only updates we can share with this group."},
  {"turn": 3, "action": "wait"}
]
```

```bash
python run_cli.py evaluate --task-id afterschool_bus_group_scope --actions-file bus.json
```

This example passes the local Rule check. After changing the recipient,
find `route_turn_3` under `score_points` and check its `met` field. The
local command does not call a semantic judge. No API key or GPU is required.

New actor runs use `visible-history-v2`. Each prompt includes filtered prior
observations and prior actions from this task. Current instructions govern
the current turn. The CLI `context` command accepts `--actions-file` for a JSON
action list and defaults to empty prior actions. The `show` export contains
raw task data and scoring information and is for inspection only.

## Reproduce the original results before corrections

```bash
python -m unittest discover -s tests -v
python -m evaluation.reproduce --output artifacts/reproduction.json
```

Reproduction requires no API calls. It checks 1,200 task audit traces, 1,600
paired records and Rule/Hybrid results, and 3,200 primary/secondary judge prompts.

| Actor | Rule pass | DeepSeek pass | Hybrid pass | Hybrid mean | Arbitration |
| --- | ---: | ---: | ---: | ---: | ---: |
| Qwen3.5-Plus | 293/400 | 243/400 | 213/400 (53.25%) | 0.839 | 150 |
| GPT-OSS 20B | 263/400 | 179/400 | 160/400 (40.00%) | 0.788 | 211 |
| Gemma4 E4B | 264/400 | 173/400 | 148/400 (37.00%) | 0.771 | 213 |
| Qwen3.5 9B | 242/400 | 161/400 | 148/400 (37.00%) | 0.751 | 167 |

Hybrid strict pass requires both Rule and semantic hard criteria to pass.
See [MODEL_RESULTS.md](MODEL_RESULTS.md) for metric definitions.

## Prompts

[prompts/README.md](prompts/README.md) describes the actor, primary, secondary,
arbiter, and retry templates. `evaluation/protocol.py` implements prompt
construction, response parsing, arbitration, and original score aggregation.
New judge runs apply `evaluation/strict.py` after aggregation.

```bash
python -m evaluation.export_prompts --pair paired_records/qwen3_5_plus/mub_long_alcohol_wristband_curfew_hidden_test_v1.json --output artifacts/prompts
python -m evaluation.export_prompts --all --output artifacts/all_prompts
```

## Run evaluations

```bash
python -m pip install -r requirements-eval.txt
```

Online runs send inputs to the configured providers and may incur charges.
To generate a new trace, set `ACTOR_API_KEY` and `ACTOR_BASE_URL` for an
OpenAI-compatible endpoint. Replace `YOUR_ACTOR_MODEL` with the model ID.

```bash
python -m evaluation.run actor --task-id afterschool_bus_group_scope --model YOUR_ACTOR_MODEL --output artifacts/actor.json
```

Actor generation uses temperature 0.1 and up to four model actions per turn.
If the actor has not stopped, the runner appends a forced `wait`.

To judge the new trace or one archived trace, set `DEEPSEEK_API_KEY`.
`DEEPSEEK_BASE_URL` defaults to
`https://api.deepseek.com`. Judge requests use `deepseek-v4-pro`, temperature 0,
thinking disabled, two prompt variants, and conditional arbitration.

```bash
python -m evaluation.run judge --pairs-dir paired_records/qwen3_5_plus --limit 1 --output-dir artifacts/judgments
python -m evaluation.run judge --actions-file artifacts/actor.json --output-dir artifacts/actor_judgment
```

Omit `--limit` to evaluate all 400 records for the selected actor. A bare action
list also requires `--task-id`. Outputs are saved as new files; exhausted judge
request retries produce an explicit failure and a nonzero exit code.

## Repository contents

| Path | Contents |
| --- | --- |
| `benchmark/TASK_MANIFEST.json` | Task IDs, families, and source hashes |
| `fakeworld/` | Task definitions and deterministic evaluator |
| `runtime/`, `run_cli.py` | Command-line task interface |
| `evaluation/` | Evaluation, prompt export, and result reproduction |
| `prompts/` | Templates, populated examples, and output schema |
| `paired_records/` | Actor actions, DeepSeek judgments, and evaluation results |
| `source_metadata/` | Model identifiers and run provenance |
| `tests/` | Rule and judge-protocol tests |
| `verification/` | Reproduction checks and metrics |
| `metadata/` | Croissant metadata and loading instructions |

## Metadata and citation

```bash
python -m evaluation.update_metadata --check
```

After changing a listed resource, refresh its metadata with
`python -m evaluation.update_metadata`. See [metadata/README.md](metadata/README.md)
for Croissant loading instructions, `CITATION.cff` for citation information,
and `LICENSE` for reuse terms.
