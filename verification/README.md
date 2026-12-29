# Verification

Generate the report with:

```bash
python -m evaluation.reproduce --output artifacts/reproduction.json
```

`REPRODUCTION.json` records checks of the 400-task registry, 14 task-source hashes,
1,200 authored audit traces, 1,600 paired records and reconstructed evaluation
results, and the aggregate digest of 3,200 primary/secondary prompts.

Run `python -m unittest discover -s tests -v` for Rule regression tests and
judge-protocol tests, including arbitration, request failure handling, and
actor-context filtering.
