"""Fresh assessments of all frozen v4 accepted parents, ordinary bounded gate.

No model calls, cloud database access, historical mutation, response retries,
random seeding or threshold changes. This is retrospective development replay,
not a next real-generation experiment or an independent holdout result.
"""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
from analyze_coverage import RUNS, read, write_once, hashed
from replay_general_repairs_v3 import PROJECT, binding, evaluate
from replay_composed_v6 import raw_evidence
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.engine import verify_engine
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.stages.normalization import normalize_proposal
from card_migration_system.stages.evaluation import candidate_decision

BATCH=RUNS/'real_system_experiment70_v4_20261127'


def fingerprint(text):return sha256(text.encode()).hexdigest()


def replay(sample,output,settings,runtime):
    dest=output/sample['slug'];folder=BATCH/'samples'/sample['slug'];artifacts=folder/'artifacts'
    report=read(folder/'report.json');request=read(artifacts/'request.json')['request']
    source_path=BATCH/sample['frozen_vue'];ssm=read(artifacts/'ssm.json')['ssm']
    result={'sample_id':sample['id'],'component':sample['component_name'],'complexity':sample['complexity'],
        'historical_passed':bool((report.get('assessment') or {}).get('passed')),
        'historical_stop_reason':report.get('stop_reason'),'model_calls':0,'steps':[]}
    parent=report.get('final_artifact')
    if not parent:
        result.update(status='no_accepted_parent_unknown_outcome_not_retried',effective_passed=False)
        write_once(dest/'result.json',result);return result
    code_path=artifacts/'revisions'/Path(parent['relative_path']).name
    if hashed(source_path)!=sample['vue_sha256'] or hashed(code_path)!=parent['sha256']:
        raise ValueError('historical_parent_or_source_hash_mismatch')
    source=source_path.read_bytes().decode('utf-8');code=code_path.read_bytes().decode('utf-8')
    result['parent_sha256']=fingerprint(code)
    write_once(dest/'parent.san',code)
    spec={k:request[k] for k in ('props','actions','thresholds')}
    current,raw=evaluate(settings,runtime,source,code,ssm,spec)
    raw_evidence(dest,'baseline',raw);write_once(dest/'baseline-assessment.json',current)
    result.update(fresh_baseline_passed=bool(current.get('passed')),
        baseline_codes=sorted({d['code'] for d in current.get('diagnostics',[])}))
    rejected=set();rejected_on_parent=False
    # Fixed production proposal budget, NOT extra model repair slots.
    for number in range(1,min(3,request.get('max_repair_rounds',3))+1):
        if current.get('passed') or current.get('blocked'):break
        normalized=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,runtime),
            source,code,ssm,current,prefer_runtime_recovery=not rejected_on_parent)
        candidate=normalized.pop('code');pair=(fingerprint(code),fingerprint(candidate))
        if candidate==code:
            result['stop']='rule_fixed_point_requires_other_proven_rule_or_model';break
        if pair in rejected:
            result['stop']='repeated_rejected_candidate_not_retried';break
        prefix=f'step-{number}'
        write_once(dest/(prefix+'.san'),candidate);write_once(dest/(prefix+'-normalization.json'),normalized)
        after,raw=evaluate(settings,runtime,source,candidate,ssm,spec)
        raw_evidence(dest,prefix,raw);write_once(dest/(prefix+'-assessment.json'),after)
        gate=candidate_decision(current,after) if not after.get('blocked') else {'accepted':False,'reason':'candidate_browser_blocked'}
        result['steps'].append({'number':number,'parent_sha256':pair[0],'candidate_sha256':pair[1],
            'changes':normalized['changes'],'normalization_stop':normalized['stop'],'gate':gate,
            'passed':bool(after.get('passed')),'codes':sorted({d['code'] for d in after.get('diagnostics',[])})})
        if gate['accepted']:code,current=candidate,after;rejected_on_parent=False
        else:rejected.add(pair);rejected_on_parent=True
    result.update(status='replayed',effective_passed=bool(current.get('passed')),
        effective_sha256=fingerprint(code),effective_dimensions=current.get('dimensions',{}),
        effective_codes=sorted({d['code'] for d in current.get('diagnostics',[])}),blocked=current.get('blocked'))
    write_once(dest/'effective.san',code);write_once(dest/'effective-assessment.json',current)
    write_once(dest/'result.json',result);return result


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',required=True)
    parser.add_argument('--workers',type=int,choices=[1,2],default=2);args=parser.parse_args()
    if not args.output.replace('_','').isalnum():raise ValueError('single_safe_output_name_required')
    output=RUNS/args.output
    if output.exists():raise ValueError('choose_new_immutable_output')
    settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings);core=binding()
    samples=read(BATCH/'samples.json')
    inputs={str(p.relative_to(RUNS)):hashed(p) for p in sorted(BATCH.rglob('*')) if p.is_file() and p.name!='.execution.lock'}
    write_once(output/'protocol.json',{'scope':'offline_frozen_v4_accepted_parents_NOT_fresh_model_pass_rate',
        'batch':BATCH.name,'samples':len(samples),'browser_workers':args.workers,
        'model_calls':0,'cloud_database_access':False,'unknown_model_calls_retried':False,
        'historical_result_replaced':False,'threshold_or_budget_changed':False,
        'max_rule_proposals':3,'returned_rejected_model_candidates_used':False,
        'implementation_sha256':core,'inputs_sha256':inputs,'engine':verify_engine(settings.repository_root),
        'script_sha256':hashed(Path(__file__)),'browser':runtime['browser']})
    for relative,digest in core.items():
        write_once(output/'implementation'/relative,(PROJECT/relative).read_bytes().decode('utf-8'))
        if hashed(output/'implementation'/relative)!=digest:raise ValueError('core_snapshot_mismatch')
    results=[]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        pending={pool.submit(replay,s,output,settings,runtime):s for s in samples}
        for future in as_completed(pending):
            sample=pending[future]
            try:r=future.result()
            except Exception as exc:
                r={'sample_id':sample['id'],'component':sample['component_name'],'status':'replay_error',
                    'effective_passed':False,'error':str(exc)}
                write_once(output/sample['slug']/'error.json',r)
            results.append(r);write_once(output/'progress'/f'{len(results):03d}.json',r)
            print(json.dumps({'completed':len(results),'sample':r['sample_id'],'status':r['status'],
                'passed':r['effective_passed'],'steps':len(r.get('steps',[])),
                'codes':r.get('effective_codes',[]),'error':r.get('error')},ensure_ascii=True),flush=True)
    if binding()!=core:raise ValueError('implementation_changed_during_replay')
    for relative,digest in inputs.items():
        if hashed(RUNS/relative)!=digest:raise ValueError('historical_input_changed:'+relative)
    results.sort(key=lambda r:r['sample_id']);write_once(output/'results.json',results)
    summary={'scope':'offline_frozen_v4_development_NOT_fresh_generation_rate','samples':len(results),
        'model_calls':0,'cloud_database_access':False,'historical_files_unchanged':len(inputs),
        'implementation_unchanged':True,'effective_passed':sum(r['effective_passed'] for r in results),
        'fresh_baseline_passed':sum(bool(r.get('fresh_baseline_passed')) for r in results),
        'historical_pass_now_failed':[r['sample_id'] for r in results if r.get('historical_passed') and not r['effective_passed']],
        'newly_passed':[r['sample_id'] for r in results if not r.get('historical_passed') and r['effective_passed']],
        'status_counts':dict(Counter(r['status'] for r in results)),
        'remaining_codes':dict(Counter(c for r in results if not r['effective_passed'] for c in r.get('effective_codes',[]))),
        'real_v4_result_unchanged':{'passed':48,'denominator':70,'unknown_calls':1}}
    write_once(output/'summary.json',summary)
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)


if __name__=='__main__':main()
