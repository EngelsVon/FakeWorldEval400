# Reproducing the archived FakeWorldEval400 snapshot

Run `python -m evaluation.rescore` for corrected strict results. See
[README.md](README.md) for the revised actor inputs and scoring.

Use Python 3.12 or newer and run from the repository root:

```bash
python -m unittest discover -s tests -v
python -m evaluation.reproduce --output artifacts/reproduction.json
```

These commands use the Python standard library and the included data.

## Review entry points

- `benchmark/TASK_MANIFEST.json`: 400 tasks across 22 families.
- `evaluation/protocol.py`: actor prompts, DeepSeek judge prompts, schemas,
  response parsing, and score aggregation.
- `prompts/`: readable templates and populated examples.
- `evaluation/run.py`: actor generation and saved-action evaluation.
- `paired_records/`: actor actions, criterion evidence, panel summaries,
  and Rule/Hybrid results for 1,600 model-task pairs.
- `verification/REPRODUCTION.json`: reproduced metrics and integrity checks.
- `metadata/croissant.json`: machine-readable dataset and resource description.

See `README.md` for CLI usage and provider configuration, and `MODEL_RESULTS.md`
for the reported metrics.
