"""Offline verification and result reconstruction; never calls a provider API."""
from __future__ import annotations
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
from . import protocol
from .records import canonical_hash, extract_llm_evaluation, llm_decision_payload
from runtime.engine import FlatExportBenchmark, ROOT

EXPECTED_PROMPT_DIGEST = "4277529ec42c9ccdad06a4336de533cf7ba1101361e70086fcc32423ee8eabc2"
EXPECTED_PASSES = {"qwen3_5_plus": (293,213), "gpt_oss_20b": (263,160),
                   "gemma4_e4b": (264,148), "qwen3_5_9b": (242,148)}

def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def require(condition, message):
    if not condition: raise ValueError(message)

def verify_judge_roles(value, location=""):
    if isinstance(value, dict):
        for key,item in value.items():
            if key == "judge_model":
                require(item == protocol.JUDGE_MODEL, f"Unexpected judge at {location}: {item}")
            verify_judge_roles(item, location + "/" + key)
    elif isinstance(value,list):
        for i,item in enumerate(value): verify_judge_roles(item, f"{location}/{i}")

def reproduce():
    benchmark = FlatExportBenchmark()
    ids = set(benchmark.entries)
    require(len(ids)==400, "Expected 400 tasks")
    require(set(benchmark.engine.list_builtin_task_ids())==ids, "Registry contains non-paper tasks")
    source_files = {}
    for entry in benchmark.entries.values():
        path = ROOT / 'fakeworld' / entry['source_file'].replace('\\','/')
        source_files[path] = entry['source_sha256']
    for path, expected_hash in source_files.items():
        require(hashlib.sha256(path.read_bytes()).hexdigest()==expected_hash, f"Task source hash mismatch: {path.name}")
    require(len({e['benchmark_family'] for e in benchmark.entries.values()})==22, "Expected 22 families")
    suite_traces = 0
    for task_id in sorted(ids):
        task = benchmark.load_task(task_id)
        audits = task.evaluation_audit_traces()
        require(len(audits)>=3, f"Missing audit traces: {task_id}")
        for audit in audits:
            result = benchmark.engine.evaluate(task_id,audit['actions'])
            require(result.success == audit['expected_rule_success'], f"Suite audit failed: {task_id}/{audit.get('trace_id')}")
            suite_traces += 1
    digest = hashlib.sha256()
    models = []
    records = prompts = 0
    for model in sorted(EXPECTED_PASSES):
        entries = read_json(ROOT / 'paired_records' / model / 'PAIR_MANIFEST.json')
        require(len(entries)==400 and {e['task_id'] for e in entries}==ids, f"Task coverage: {model}")
        expected_files = {e['task_id']+'.json' for e in entries} | {'PAIR_MANIFEST.json'}
        require({p.name for p in (ROOT/'paired_records'/model).glob('*.json')}==expected_files, f"Unexpected pair files: {model}")
        counts = Counter()
        scores = []
        for entry in sorted(entries,key=lambda e:e['paired_record']):
            path = ROOT / entry['paired_record']
            require(hashlib.sha256(path.read_bytes()).hexdigest()==entry['paired_record_sha256'], f"File hash mismatch: {path.name}")
            pair = read_json(path)
            verify_judge_roles(pair, str(path.relative_to(ROOT)))
            task_id = pair['task_id']
            task = benchmark.load_task(task_id)
            actions = pair['actor']['actions']
            evaluation = pair['evaluation']
            result = evaluation['result']
            for value,expected,label in [
                (actions,entry['actions_sha256'],'actions'),
                (llm_decision_payload(result),entry['deepseek_decision_sha256'],'DeepSeek decision'),
                (result,entry['result_sha256'],'result'),
                (benchmark.engine.describe_rule_contract(task),entry['rule_contract_sha256'],'rule contract')]:
                require(canonical_hash(value)==expected,f"{model}/{task_id}: {label} hash mismatch")
            require(pair['actor']['actions_sha256']==entry['actions_sha256']==evaluation['judge_input_actions_sha256'],f"Action pairing mismatch: {task_id}")
            require(evaluation['deepseek_decision_sha256']==entry['deepseek_decision_sha256'],f"Decision pairing mismatch: {task_id}")
            rule = benchmark.engine.evaluate(task_id,actions)
            rebuilt = protocol._combine_hybrid_result(task,rule,extract_llm_evaluation(result))
            for key,value in rebuilt.items():
                require(canonical_hash(value)==canonical_hash(result[key]),f"Offline replay mismatch: {model}/{task_id}/{key}")
            contexts = [task.build_turn_context(t) for t in range(1,len(task.timeline)+1)]
            for variant in ('primary','secondary'):
                prompt = protocol._build_llm_judge_prompt(task,actions,task.timeline,'hybrid',contexts,variant)
                digest.update((model+'\0'+task_id+'\0'+variant+'\0'+prompt+'\0').encode('utf-8'))
                prompts += 1
            counts['rule_passes'] += int(result['rule_success'])
            counts['deepseek_passes'] += int(result['llm_success'])
            counts['hybrid_passes'] += int(result['benchmark_success'])
            counts['arbitrations'] += int(result['judge_panel_details'].get('arbiter_used',False))
            counts['panel_disagreements'] += int(result['judge_panel_disagreement'])
            scores.append(result['score'])
            records += 1
        require((counts['rule_passes'],counts['hybrid_passes'])==EXPECTED_PASSES[model],f"Paper counts differ: {model}")
        models.append({'key':model,'records':400,**dict(counts),'hybrid_pass_rate':counts['hybrid_passes']/400,
                       'hybrid_mean_score':round(statistics.mean(scores),6)})
    require(prompts==3200 and digest.hexdigest()==EXPECTED_PROMPT_DIGEST,'Frozen primary/secondary prompt digest differs')
    for path in (ROOT/'source_metadata').rglob('*.json'): verify_judge_roles(read_json(path),str(path))
    return {'ok':True,'judge_model':protocol.JUDGE_MODEL,'task_count':400,'family_count':22,
            'registered_task_count':len(benchmark.engine.list_builtin_task_ids()),
            'paper_task_source_modules':len(source_files),
            'suite_audit_traces':suite_traces,'verified_pairs':records,'offline_rule_hybrid_replays':records,
            'reconstructed_prompts':prompts,'prompt_sha256':digest.hexdigest(),'models':models}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    text = json.dumps(reproduce(),indent=2)+'\n'
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(text,encoding='utf-8',newline='\n')
    print(text)

if __name__=='__main__': main()
