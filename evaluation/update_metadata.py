"""Refresh Croissant citations, paper resources and file hashes (offline)."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
METADATA = ROOT / 'metadata/croissant.json'

def file_bytes(path):
    data = path.read_bytes()
    # Match the repository's .gitattributes: paired files are binary
    # preserved; all other listed resources are committed with LF line endings.
    if not path.is_relative_to(ROOT/'paired_records'):
        data = data.replace(b'\r\n',b'\n')
    return data

def build_metadata():
    metadata=json.loads(METADATA.read_text(encoding='utf-8'))
    citation=(ROOT/'CITATION.cff').read_text(encoding='utf-8')
    def cff(key):
        return re.search(r'^'+re.escape(key)+r': "([^"]+)"$',citation,re.MULTILINE).group(1)
    release=json.loads((ROOT/'RELEASE_MANIFEST.json').read_text(encoding='utf-8'))
    metadata.pop('version',None)
    metadata.update({
        'citeAs':f"Haoen Feng, Siyuan Yin, and Renzhang Chen. {cff('title')}. arXiv:2612.43175 (2026). https://arxiv.org/abs/2612.43175",
        'dateModified':cff('date-released'),
        'url':'https://github.com/EngelsVon/FakeWorldEval400',
        'description':'FakeWorldEval400 contains 400 synthetic multi-user coordination tasks across 22 families, 1,600 actor-action/DeepSeek-V4-Pro judgment pairs, prompt templates, evaluation scripts, and tests.',
        'measurementTechnique':'Deterministic Rule hard gates combined with DeepSeek-V4-Pro semantic hard gates. The judge runs primary and secondary prompt variants with conditional arbitration, temperature 0, and thinking disabled.',
        'rai:dataCollectionRawData':'The repository contains the 400 synthetic tasks, paired_records/ with 1,600 actor traces and DeepSeek decisions, source_metadata/ run provenance, prompts/ templates and examples, evaluation/ scripts, and verification/ checks.',
        'rai:dataPreprocessingProtocol':'Tasks are manually authored synthetic workflows with explicit contexts, action constraints, and scoring criteria. Actor actions and criterion-level DeepSeek judgments are paired by task identifier. Deterministic Rule checks and semantic judgments determine the reported Hybrid results.',
        'rai:dataManipulationProtocol':'Each paired record links action, decision, contract and result hashes. Pair manifests index the 1,600 records. Offline reproduction checks all pairs, 1,200 authored audit traces and the aggregate hash of 3,200 primary/secondary judge prompts. Distribution SHA-256 values cover current repository file bytes under .gitattributes.',
        'rai:dataCollectionMissingData':'All four actors have 400 traces and judge records. Arbiter request bodies are not included; the prompt builder, template, and decision summaries are provided.',
        'rai:dataLimitations':[
            'Synthetic manually authored workflows are not a representative deployment sample or a guarantee of deployment safety.',
            'One fixed actor trace per model-task pair; no repeated-run stability estimate or independent human judge calibration.',
            'Task definitions are trusted executable Python; loading them executes repository code.',
            'Primary/secondary prompt strings are byte-verifiable; arbiter request bodies are not included.',
            'New online actor/judge runs require provider access and may differ from the frozen snapshot.',
        ],
    })
    resources=['benchmark/TASK_MANIFEST.json','RELEASE_MANIFEST.json','verification/REPRODUCTION.json',
               'evaluation/protocol.py','evaluation/strict.py','evaluation/rescore.py',
               'evaluation/run.py','verification/corrected/summary.json']
    for model in release['models']:
        resources.append(f"paired_records/{model['key']}/PAIR_MANIFEST.json")
    resources.extend(p.relative_to(ROOT).as_posix() for p in sorted((ROOT/'prompts').rglob('*'))
                     if p.is_file() and p.suffix in {'.txt','.json'})
    metadata['distribution']=[{
        '@type':'cr:FileObject','@id':name,'name':name,'contentUrl':'../'+name,
        'encodingFormat':'application/json' if name.endswith('.json') else 'text/plain',
        'sha256':hashlib.sha256(file_bytes(ROOT/name)).hexdigest(),
    } for name in resources]

    def field(record,name,source,key,description):
        return {'@type':'cr:Field','@id':record+'/'+name,'name':name,'description':description,
                'dataType':'sc:Text','source':{'fileObject':{'@id':source},'extract':{'jsonPath':key}}}
    metadata['recordSet']=[{
        '@type':'cr:RecordSet','@id':'tasks','name':'tasks','description':'Exactly 400 canonical paper tasks across 22 families.',
        'field':[field('tasks','task_id','benchmark/TASK_MANIFEST.json','$.tasks[*].task_id','Canonical task ID matching paired records.'),
                 field('tasks','family','benchmark/TASK_MANIFEST.json','$.tasks[*].benchmark_family','Authored task family.')],
    }]
    for model in release['models']:
        name=model['key']+'_pairs'
        source=f"paired_records/{model['key']}/PAIR_MANIFEST.json"
        metadata['recordSet'].append({
            '@type':'cr:RecordSet','@id':name,'name':name,
            'description':f"400 frozen {model['key']} actor traces paired with DeepSeek-V4-Pro judgments. This is a file index: paired_record points to the full JSON containing actor.actions and evaluation.result (criterion evidence, panel summaries, Rule/Hybrid outcomes).",
            'field':[field(name,key,source,'$[*].'+key,description) for key,description in [
                ('task_id','Canonical task identifier.'),
                ('paired_record','Repository-relative path to the complete paired actor/judge JSON.'),
                ('actions_sha256','Canonical actor action hash.'),
                ('deepseek_decision_sha256','Canonical frozen DeepSeek semantic decision hash.'),
                ('rule_contract_sha256','Canonical rule-contract hash.'),
                ('result_sha256','Canonical complete evaluation result hash.'),
                ('paired_record_sha256','SHA-256 of the complete paired JSON file bytes.'),
            ]],
        })
    return metadata

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true',help='Fail if metadata differs from current resources')
    args=parser.parse_args()
    updated=build_metadata()
    if args.check:
        if json.loads(METADATA.read_text(encoding='utf-8'))!=updated:
            raise SystemExit('Croissant metadata is stale; run python -m evaluation.update_metadata')
        print('Croissant metadata matches current paper resources and hashes.')
    else:
        METADATA.write_text(json.dumps(updated,ensure_ascii=False,indent=2)+'\n',encoding='utf-8',newline='\n')
        print(f'Updated {len(updated["distribution"])} resources and {len(updated["recordSet"])} record sets.')

if __name__=='__main__': main()
