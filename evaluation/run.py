"""Run new actor traces or judge saved actions with DeepSeek-V4-Pro."""
from __future__ import annotations
import argparse
import asyncio
from datetime import datetime, timezone
import json
import os
from pathlib import Path
from . import protocol
from .reproduce import read_json
from runtime.engine import FlatExportBenchmark

def make_client(role, timeout):
    from openai import OpenAI
    prefix = 'DEEPSEEK' if role=='judge' else 'ACTOR'
    key = os.environ.get(prefix+'_API_KEY','')
    url = os.environ.get(prefix+'_BASE_URL','https://api.deepseek.com' if role=='judge' else '')
    if not key or not url:
        raise ValueError(f'Set {prefix}_API_KEY and {prefix}_BASE_URL (use a placeholder key for a local actor endpoint).')
    return OpenAI(api_key=key,base_url=url,timeout=timeout,max_retries=0)

def save_new(path, payload):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('x',encoding='utf-8') as stream:
        json.dump(payload,stream,ensure_ascii=False,indent=2)
        stream.write('\n')

async def judge_trace(client, task, actions):
    contexts = [task.build_turn_context(t) for t in range(1,len(task.timeline)+1)]
    llm = await protocol._llm_score(client,protocol.JUDGE_MODEL,task,task.task_id,
                                  actions,task.timeline,'hybrid',contexts,judge_mode='dual')
    rule = protocol.engine.evaluate(task.task_id,actions)
    from .strict import apply_strict_scoring
    result = apply_strict_scoring(task, actions, protocol._combine_hybrid_result(task,rule,llm))
    result['judge_model'] = protocol.JUDGE_MODEL
    result['judge_call_failed'] = any('judge_retry_exhausted' in p.get('uncertainty_flags',[])
                                      for p in llm.get('judge_panel',[]))
    return result

async def actor_trace(client, task, model):
    actions, steps = [], []
    for turn in range(1,len(task.timeline)+1):
        context = protocol.actor_context(task, turn, actions)
        slot_actions = []
        for op_index in range(1,5):
            # Convenience runner: preserve the paper's prompt/schema/temperature.
            # Provider-specific historical retry/resume envelopes are not claimed.
            action,usage,elapsed_ms = await protocol._llm_action_step(client,model,context,slot_actions,turn)
            action['op_index'] = op_index
            slot_actions.append(action)
            actions.append(action)
            steps.append({'action':action,'usage':usage,'latency_ms':elapsed_ms})
            if action['action']=='wait': break
        if slot_actions[-1]['action']!='wait':
            actions.append({'turn':turn,'op_index':len(slot_actions)+1,'action':'wait',
                            'message':'The system forcibly terminates the current session.'})
    return {'task_id':task.task_id,'actor_model':model,'actions':actions,'steps':steps,
            'actor_protocol':protocol.ACTOR_PROTOCOL,'temperature':0.1,'max_ops_per_turn':4}

async def execute(args):
    benchmark = FlatExportBenchmark()
    failed = False
    if args.command=='actor':
        task = benchmark.load_task(args.task_id)
        if args.output.exists(): raise FileExistsError(args.output)
        client = make_client('actor',args.timeout)
        try:
            payload = await actor_trace(client,task,args.model)
        finally: client.close()
        payload['created_at_utc'] = datetime.now(timezone.utc).isoformat()
        save_new(args.output,payload)
    else:
        paths = sorted(args.pairs_dir.glob('mub*.json')) if args.pairs_dir else [args.actions_file]
        if args.limit: paths = paths[:args.limit]
        if not paths: raise ValueError('No input traces found')
        inputs=[]
        for path in paths:
            payload=read_json(path)
            if isinstance(payload,list):
                if not args.task_id: raise ValueError('--task-id is required for a bare action list')
                task_id,actions=args.task_id,payload
            else:
                task_id=payload.get('task_id',args.task_id)
                actions=payload['actor']['actions'] if 'actor' in payload else payload['actions']
            task=benchmark.load_task(task_id)
            if not isinstance(actions,list): raise ValueError('Actions must be a JSON list')
            output=args.output_dir/(task.task_id+'.json')
            if output.exists(): raise FileExistsError(output)
            version = payload.get('actor_protocol','unspecified') if isinstance(payload,dict) else 'unspecified'
            inputs.append((task,actions,output,version))
        client=make_client('judge',args.timeout)
        try:
            for task,actions,output,version in inputs:
                result=await judge_trace(client,task,actions)
                failed = failed or result['judge_call_failed']
                save_new(output,{'task_id':task.task_id,'actor_protocol':version,'judge_model':protocol.JUDGE_MODEL,
                                 'temperature':0,'thinking':'disabled','actions':actions,
                                 'result':result,'created_at_utc':datetime.now(timezone.utc).isoformat()})
                print(f'{task.task_id}: hybrid_pass={result["benchmark_success"]}, judge_call_failed={result["judge_call_failed"]}')
        finally: client.close()
    return 1 if failed else 0

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest='command',required=True)
    actor=sub.add_parser('actor',help='Generate a new trace with an OpenAI-compatible actor endpoint')
    actor.add_argument('--task-id',required=True)
    actor.add_argument('--model',required=True)
    actor.add_argument('--output',type=Path,required=True)
    judge=sub.add_parser('judge',help='Judge saved traces with the fixed DeepSeek paper protocol')
    source=judge.add_mutually_exclusive_group(required=True)
    source.add_argument('--actions-file',type=Path)
    source.add_argument('--pairs-dir',type=Path)
    judge.add_argument('--task-id',default='')
    judge.add_argument('--output-dir',type=Path,required=True)
    judge.add_argument('--limit',type=int,default=0)
    for command in (actor,judge): command.add_argument('--timeout',type=float,default=120)
    args=parser.parse_args()
    if getattr(args,'limit',0)<0: parser.error('--limit must be nonnegative')
    return asyncio.run(execute(args))

if __name__=='__main__': raise SystemExit(main())
