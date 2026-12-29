# Croissant metadata

`croissant.json` describes the paper artifact and its citation. It lists 16 file
resources with SHA-256 hashes: manifests, the reproduction report, executable
prompt/scoring code, readable prompt templates/examples and the output schema.

Five record sets expose 400 tasks and four 400-row actor/judge pair indexes.
Each pair-index row includes a repository-relative `paired_record` path to the
full JSON with `actor.actions` and `evaluation.result`. The pair JSON files
contain criterion evidence, panel summaries, Rule/Hybrid outcomes and hashes.
Semantic judgments use DeepSeek-V4-Pro.

Citation and date fields correspond to `CITATION.cff`. RAI fields describe
the synthetic data, evaluation setting, and limitations. License terms are
specified in `LICENSE`.

From the repository root:

```bash
python -m evaluation.update_metadata --check
python -m evaluation.update_metadata
```

The first command fails on stale resources, citations or hashes. The second
refreshes the metadata after an intentional change. CI runs the check. Hashing
follows `.gitattributes`: paired files are hashed byte-for-byte;
other listed resources use LF. Reproduction reports are also written with LF.

Optional loading with `mlcroissant` (validated with version 1.1.0):

```python
import json
from pathlib import Path
import mlcroissant as mlc

root = Path.cwd()
path = root / "metadata/croissant.json"
metadata = json.loads(path.read_text(encoding="utf-8"))
mapping = {item["@id"]: str(root / item["name"])
           for item in metadata["distribution"]}
dataset = mlc.Dataset(str(path), mapping=mapping)
tasks = list(dataset.records(record_set="tasks"))  # 400 rows
pairs = list(dataset.records(record_set="qwen3_5_plus_pairs"))  # 400 rows
```
