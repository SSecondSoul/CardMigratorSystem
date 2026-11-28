"""Retest a preserved returned model candidate through current rules and gate.

No model, DB, history mutation or replacement of the original accepted result.
This is offline development evidence, never a fresh 70-sample pass rate.
"""
import argparse,json,re
from pathlib import Path
from analyze_coverage import RUNS,read,hashed,write_once
from replay_general_repairs_v3 import PROJECT,binding,evaluate
from replay_composed_v6 import raw_evidence
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.stages.normalization import normalize_proposal
from card_migration_system.stages.evaluation import candidate_decision

BATCH=RUNS/'real_system_experiment70_v4_20261127'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--sample',required=True)
    parser.add_argument('--candidate',type=int);parser.add_argument('--output',required=True)
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',args.output):raise ValueError('single_safe_output_required')
    output=RUNS/args.output
    if output.exists():raise ValueError('choose_new_immutable_output')
    samples=read(BATCH/'samples.json');sample=next(s for s in samples if s['id']==args.sample)
    folder=BATCH/'samples'/sample['slug'];artifact=folder/'artifacts';report=read(folder/'report.json')
    parent_path=artifact/'revisions'/Path(report['final_artifact']['relative_path']).name
    candidate_path=artifact/'revisions'/f'{args.candidate}.san' if args.candidate is not None else parent_path
    meta_path=candidate_path.with_suffix('.json')
    meta=read(meta_path)
    if args.candidate is not None:
        if meta['origin']!='model_repair' or not meta.get('raw_model_output'):raise ValueError('returned_model_candidate_required')
        if meta['parent']!=report['final_artifact']['sha256']:raise ValueError('candidate_must_belong_to_preserved_accepted_parent')
    source_path=BATCH/sample['frozen_vue'];ssm_path=artifact/'ssm.json';request_path=artifact/'request.json'
    files=[folder/'report.json',parent_path,candidate_path,meta_path,source_path,ssm_path,request_path]
    inputs={str(p.relative_to(RUNS)):hashed(p) for p in files}
    if hashed(parent_path)!=report['final_artifact']['sha256'] or hashed(candidate_path)!=meta['file']['sha256'] or hashed(source_path)!=sample['vue_sha256']:
        raise ValueError('historical_source_or_revision_hash_mismatch')
    source=source_path.read_bytes().decode('utf-8');parent=parent_path.read_bytes().decode('utf-8');candidate=candidate_path.read_bytes().decode('utf-8')
    ssm=read(ssm_path)['ssm'];request=read(request_path)['request'];spec={k:request[k] for k in ('props','actions','thresholds')}
    settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings);core=binding()
    write_once(output/'protocol.json',{'scope':'offline_recorded_candidate_retest_not_fresh_model_result' if args.candidate is not None else 'offline_accepted_parent_rule_retest_not_fresh_model_result',
        'batch':BATCH.name,'sample_id':sample['id'],'candidate_number':args.candidate,'inputs':inputs,
        'implementation_sha256':core,'spec':spec,'model_calls':0,'cloud_database_access':False,
        'unknown_calls_retried':False,'script_sha256':hashed(Path(__file__))})
    before,raw=evaluate(settings,runtime,source,parent,ssm,spec);raw_evidence(output,'parent',raw)
    if candidate==parent:incoming=before
    else:
        incoming,raw=evaluate(settings,runtime,source,candidate,ssm,spec);raw_evidence(output,'incoming',raw)
    normalized=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,runtime),source,candidate,ssm,incoming)
    proposed=normalized.pop('code');after,raw=evaluate(settings,runtime,source,proposed,ssm,spec);raw_evidence(output,'candidate',raw)
    gate=({'accepted':True,'reason':'unchanged_accepted_parent_retained'} if proposed==parent else candidate_decision(before,after)) if not before.get('blocked') and not after.get('blocked') else {'accepted':False,'reason':'browser_blocked'}
    for name,value in (('source.vue',source),('parent.san',parent),('recorded-candidate.san',candidate),('candidate.san',proposed),
                       ('parent-assessment.json',before),('incoming-assessment.json',incoming),('candidate-assessment.json',after),('normalization.json',normalized)):
        write_once(output/name,value)
    for relative,expected in inputs.items():
        if hashed(RUNS/relative)!=expected:raise ValueError('historical_input_changed')
    if binding()!=core:raise ValueError('implementation_changed')
    result={'sample_id':sample['id'],'gate':gate,'passed':bool(gate['accepted'] and after.get('passed')),
        'effective_passed':bool((after if gate['accepted'] else before).get('passed')),
        'incoming_same_as_parent_reused':candidate==parent,
        'before_codes':sorted({d['code'] for d in before.get('diagnostics',[])}),
        'after_codes':sorted({d['code'] for d in after.get('diagnostics',[])}),'changes':normalized['changes'],
        'historical_result_replaced':False,'model_calls':0,'cloud_database_access':False}
    write_once(output/'result.json',result)
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps(result,ensure_ascii=True))


if __name__=='__main__':main()
