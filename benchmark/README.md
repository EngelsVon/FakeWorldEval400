# Task manifest

`TASK_MANIFEST.json` lists 400 tasks across 22 workflow families. Task definitions
reside in 14 modules under `../fakeworld/`, with shared evaluation helpers.
The CLI accepts canonical task IDs and short aliases.

Each entry records its family, source file, and source hash. Paired actor/judge
records use the same task IDs. Run `python -m evaluation.reproduce` from the
repository root to verify task sources, action and decision hashes, evaluation
results, and judge prompts.
