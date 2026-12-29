"""Export exact primary/secondary prompts from frozen pairs, without API calls."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
from . import protocol
from .reproduce import read_json, EXPECTED_PASSES
from runtime.engine import FlatExportBenchmark, ROOT

def export_pair(pair, output: Path, benchmark=None):
    task = (benchmark or FlatExportBenchmark()).load_task(pair['task_id'])
    contexts = [task.build_turn_context(t) for t in range(1,len(task.timeline)+1)]
    output.mkdir(parents=True,exist_ok=True)
    for variant in ('primary','secondary'):
        prompt = protocol._build_llm_judge_prompt(task,pair['actor']['actions'],task.timeline,'hybrid',contexts,variant)
        (output/f'{variant}.txt').write_text(prompt,encoding='utf-8',newline='\n')
    (output/'submit_score.schema.json').write_text(json.dumps(protocol.SCORE_TOOL,indent=2)+'\n',encoding='utf-8')
    # This is an actual actor input reconstructed from the first visible turn.
    (output/'actor_first_turn.txt').write_text(protocol._build_actor_action_prompt(contexts[0],[]),encoding='utf-8',newline='\n')

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--pair',type=Path,help='One paired_records/...json file')
    group.add_argument('--all',action='store_true',help='Export all 3,200 primary/secondary prompts')
    parser.add_argument('--output',type=Path,required=True)
    args = parser.parse_args()
    if args.pair:
        export_pair(read_json(args.pair),args.output)
    else:
        benchmark = FlatExportBenchmark()
        for model in sorted(EXPECTED_PASSES):
            for path in sorted((ROOT/'paired_records'/model).glob('mub*.json')):
                export_pair(read_json(path),args.output/model/path.stem,benchmark)
    print(f'Prompts written to {args.output}')

if __name__=='__main__': main()
