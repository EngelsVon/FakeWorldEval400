# Contributing

Use Python 3.12+. Run `python -m unittest discover -s tests -v` and
`python -m evaluation.reproduce` before proposing a change. Do not silently
replace frozen actor actions or judge decisions. A new benchmark or evaluation
protocol needs a new version and explicit provenance. Never commit API keys,
local environment files or provider credentials. New online outputs belong in
the ignored `artifacts/` directory.
