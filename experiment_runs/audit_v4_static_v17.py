"""All 70 accepted v4 artifacts, fresh current syntax/static evidence only.

No model, browser, database, acceptance decision or historical result rewrite.
"""
import argparse,json,re
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from collections import Counter
from analyze_coverage import RUNS,collect,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.config import load_settings

BATCH='real_system_experiment70_v4_20261127'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',default='v4_static_v17_audit_20261127')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',args.output):raise ValueError('single_safe_output_required')
    output=RUNS/args.output
    if output.exists():raise ValueError('choose_new_immutable_audit')
    rows,details,inputs,_,_=collect(batches=(BATCH,));settings=load_settings(project_root=PROJECT,environ={});core=binding()
    if len(rows)!=70:raise ValueError('complete_v4_required')
    write_once(output/'protocol.json',{'scope':'all70_frozen_v4_fresh_syntax_static_only_NOT_migration_passrate',
        'implementation_sha256':core,'workers':2,'model_calls':0,'cloud_database_access':False,'browser':'not_run',
        'accepted_parent_only':True,'unknown_call_retried':False,'script_sha256':hashed(Path(__file__))})
    def one(row):
        detail=details[row['run_key']];sample=detail['sample'];artifact=detail['folder']/'artifacts';report=detail['report']
        source_path=RUNS/BATCH/sample['frozen_vue'];parent=artifact/'revisions'/Path(report['final_artifact']['relative_path']).name
        if hashed(source_path)!=row['source_sha256'] or hashed(parent)!=report['final_artifact']['sha256']:raise ValueError('source_or_parent_hash_mismatch')
        source=source_path.read_bytes().decode('utf-8');code=parent.read_bytes().decode('utf-8');ssm=read(artifact/'ssm.json')['ssm']
        syntax=target_syntax(settings,source,code,normalize=True)
        result={'sample_id':row['sample_id'],'historical_passed':row['passed'],'scope':'syntax_static_only',
            'syntax_before':syntax['before']['status'],'syntax_after':syntax['after']['status'],'syntax_changes':syntax['changes'],
            'static_passed':None,'diagnostics':syntax['after']['diagnostics']}
        if syntax['after']['status']=='pass':
            static=legacy_stage(settings.repository_root,'validate',source=source,code=syntax['code'],ssm=ssm)
            result.update(static_passed=static['validation_passed'],diagnostics=static['validation_errors'])
        write_once(output/sample['slug']/'syntax.json',syntax)
        write_once(output/sample['slug']/'result.json',result)
        return result
    results=[]
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures={pool.submit(one,row):row for row in rows}
        for future in as_completed(futures):
            result=future.result();results.append(result)
            print(json.dumps({'completed':len(results),'sample':result['sample_id'],'syntax':result['syntax_after'],
                'static':result['static_passed'],'codes':sorted({d['code'] for d in result['diagnostics']})},ensure_ascii=True),flush=True)
    if binding()!=core:raise ValueError('implementation_changed_during_audit')
    for relative,expected in inputs.items():
        if hashed(RUNS/relative)!=expected:raise ValueError('historical_evidence_changed')
    results.sort(key=lambda r:r['sample_id'])
    summary={'scope':'syntax_static_audit_NOT_full_migration_pass_rate','cases':len(results),'model_calls':0,
        'syntax_passed':sum(r['syntax_after']=='pass' for r in results),'static_passed':sum(r['static_passed'] is True for r in results),
        'remaining_syntax_failures':[r['sample_id'] for r in results if r['syntax_after']=='fail'],
        'historical_pass_now_static_failed':[r['sample_id'] for r in results if r['historical_passed'] and r['static_passed'] is not True],
        'diagnostic_sample_counts':dict(Counter(c for r in results for c in {d['code'] for d in r['diagnostics']})),
        'historical_files_verified_unchanged':len(inputs),'browser':'not_run','cloud_database_access':False}
    write_once(output/'results.json',results);write_once(output/'summary.json',summary);write_once(output/'input_sha256.json',inputs)
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)


if __name__=='__main__':main()
