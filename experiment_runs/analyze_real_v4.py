"""Post-batch read-only comparison; no DB, engine, model, CSV edits or reruns."""
import argparse,ast,json,re
from collections import Counter
from pathlib import Path
from analyze_coverage import RUNS,collect,hashed,inside,read,write_once

OLD='real_system_experiment70_v3_general_repairs_20261119'
NEW='real_system_experiment70_v4_20261127'


def compare_rows(old,new):
    a={r['sample_id']:r for r in old};b={r['sample_id']:r for r in new}
    if len(a)!=len(old) or len(b)!=len(new) or set(a)!=set(b):raise ValueError('sample_set_mismatch')
    result=[]
    for name in a:
        x,y=a[name],b[name]
        if any(x[k]!=y[k] for k in ('source_sha256','complexity')):raise ValueError('source_or_stratum_mismatch')
        result.append({'sample_id':name,'component':y['component'],'complexity':y['complexity'],
            'source_sha256':y['source_sha256'],'old_passed':x['passed'],'new_passed':y['passed'],
            'transition':('kept_pass' if x['passed'] else 'gained_pass') if y['passed'] else ('lost_pass' if x['passed'] else 'still_not_passed'),
            'old_status':x['status'],'new_status':y['status'],'old_stop_reason':x['stop_reason'],
            'new_stop_reason':y['stop_reason'],'new_diagnostic_codes':y['final_diagnostic_codes'],
            'old_model_calls':x['model_calls'],'new_model_calls':y['model_calls'],
            'old_known_tokens':x['known_tokens'],'new_known_tokens':y['known_tokens'],
            'old_report':x['report'],'new_report':y['report']})
    return result


def usage_by_batch(rows):
    """Keep versions separate and never label known usage as a complete total."""
    result={}
    for row in rows:
        group=result.setdefault(row['batch'],{'model_calls_started':0,'calls_with_receipts':0,
            'unknown_calls':0,'known_tokens':0,'usage_complete':True})
        group['model_calls_started']+=row['model_calls']
        group['calls_with_receipts']+=row['model_calls']-row['unknown_calls']
        group['unknown_calls']+=row['unknown_calls']
        group['known_tokens']+=row['known_tokens']
        group['usage_complete']=group['usage_complete'] and row['usage_complete']
    for group in result.values():
        group['token_interpretation']='complete_recorded_total' if group['usage_complete'] else 'known_lower_bound_not_total'
    return result


def incidents_for(batch,rows):
    known={r['sample_id']:r for r in rows};result=[]
    for path in sorted((batch/'operational_incidents').glob('*.json')):
        value=read(path);row=known.get(value.get('sample_id'))
        if not row or row['migration_id']!=value.get('migration_id'):raise ValueError('incident_job_mismatch')
        if value.get('batch_id')!=batch.name:raise ValueError('incident_batch_mismatch')
        evidence=value.get('job_observation',{})
        if evidence.get('failure_file'):
            failure=inside(batch/evidence['failure_file'],batch/'samples')
            if hashed(failure)!=evidence['failure_file_sha256']:raise ValueError('incident_failure_hash_mismatch')
        result.append({'file':path.relative_to(RUNS).as_posix(),'sha256':hashed(path),
            'sample_id':row['sample_id'],'migration_id':row['migration_id'],'classification':value['classification'],
            'causality':value.get('causality'),'all70_denominator_unchanged':True})
    return result


def decisions_for(batch,rows):
    """Verify resume authority without rewriting the preserved review result."""
    known={r['sample_id']:r for r in rows};result=[]
    for path in sorted((batch/'operational_decisions').glob('*.json')):
        value=read(path);row=known.get(value.get('review_sample'))
        if value.get('batch_id')!=batch.name:raise ValueError('decision_batch_mismatch')
        if not row or row['migration_id']!=value.get('review_job_id'):raise ValueError('decision_job_mismatch')
        if (value.get('decision_source')!='explicit_user_confirmation' or
            not value.get('user_confirmation') or value.get('retry_unknown_call') is not False or
            value.get('replace_old_result') is not False or
            value.get('change_protocol_or_implementation') is not False or
            value.get('keep_review_sample_in_denominator') is not True):
            raise ValueError('decision_authority_or_preservation_mismatch')
        report=inside(RUNS/row['report'],batch/'samples')
        if (hashed(report)!=value.get('review_report_sha256') or
            hashed(report.parent/'SHA256SUMS.txt')!=value.get('review_export_manifest_sha256')):
            raise ValueError('decision_preserved_evidence_hash_mismatch')
        recorded=read(report)
        calls=[{'ordinal':x['ordinal'],'status':x['status']} for x in recorded['calls']]
        if (calls!=value.get('review_calls_before_resume') or row['passed'] or
            recorded['status']!='review_required' or not recorded['unknown_calls']):
            raise ValueError('decision_review_outcome_changed')
        result.append({'file':path.relative_to(RUNS).as_posix(),'sha256':hashed(path),
            'sample_id':row['sample_id'],'migration_id':row['migration_id'],
            'source':'explicit_user_confirmation','preserved_unknown_calls':True,
            'old_result_unchanged':True,'all70_denominator_unchanged':True})
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',default='analysis_real_v4_vs_v3_20261127')
    args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',args.output):raise ValueError('analysis_output_must_be_a_single_directory_name')
    output=inside(RUNS/args.output,RUNS)
    if output==RUNS or output.exists():raise ValueError('choose_new_immutable_analysis_directory')
    for name in (OLD,NEW):
        checkpoint=read(RUNS/name/'checkpoint.json')
        if checkpoint['status']!='completed' or len(checkpoint['results'])!=70:
            print(json.dumps({'status':'not_ready','batch':name,'completed':len(checkpoint['results']),
                'batch_status':checkpoint['status'],'analysis_written':False},ensure_ascii=True));return 2
    rows,details,snapshots,stats,protocols=collect(batches=(OLD,NEW))
    old=[r for r in rows if r['batch']==OLD];new=[r for r in rows if r['batch']==NEW]
    if len(old)!=70 or len(new)!=70:raise ValueError('two_complete_seventy_batches_required')
    pairs=compare_rows(old,new);incidents=incidents_for(RUNS/NEW,new)
    decisions=decisions_for(RUNS/NEW,new)
    flagged={r['sample_id'] for r in incidents}
    for item in incidents:snapshots[item['file']]=item['sha256']
    for item in decisions:snapshots[item['file']]=item['sha256']
    missing=[{'sample_id':r['sample_id'],'missing_receipts':r['missing_receipts_unknown_outcome']} for r in new if r['missing_receipts_unknown_outcome']]
    summary={'scope':'real_model_development_rerun_same_sources_not_independent_holdout',
        'batches':stats,'usage_by_batch':usage_by_batch(rows),
        'transitions':dict(Counter(r['transition'] for r in pairs)),
        'by_complexity':{k:{'configured':sum(r['complexity']==k for r in pairs),
            'old_passed':sum(r['old_passed'] for r in pairs if r['complexity']==k),
            'new_passed':sum(r['new_passed'] for r in pairs if r['complexity']==k)} for k in ('simple','medium','complex')},
        'new_final_code_sample_counts':dict(Counter(c for r in new if not r['passed'] for c in set(r['final_diagnostic_codes']))),
        'new_stop_reasons':dict(Counter(r['stop_reason'] for r in new)),
        'operational_incidents':incidents,'operational_resume_decisions':decisions,
        'infrastructure_review_samples':sorted(flagged),
        'flagged_samples_remain_in_all70_not_passed_count':True,'unknown_receipts':missing,
        'different_versions_not_pooled':True,'interaction_and_manual':'not_run_not_pass',
        'no_model_or_db_calls_from_analysis':True,'old_results_not_reclassified':True,
        'analysis_script_sha256':hashed(Path(__file__))}
    compare_keys=('strategy','max_repair_rounds','props','actions','thresholds','runtime_profile','max_calls_per_sample','dataset_evidence_class')
    summary['protocol_comparison']={k:{'same':protocols[OLD].get(k)==protocols[NEW].get(k),
        'old':protocols[OLD].get(k),'new':protocols[NEW].get(k)} for k in compare_keys}
    for name,digest in snapshots.items():
        if hashed(RUNS/name)!=digest:raise ValueError('evidence_changed_during_analysis')
    for name,value in (('summary.json',summary),('pairs.json',pairs),('sample_records.json',rows),
                       ('input_sha256.json',snapshots)):write_once(output/name,value)
    source="import json\nfrom pathlib import Path\nname="+repr(output.name)+"\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] if p.name==name and (p/'summary.json').is_file())\nsummary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nsummary"
    # Execute precisely these stored Python cells; no claim of a Jupyter kernel.
    cells=[];scope={}
    for i,text in enumerate((source,"pairs=json.loads((base/'pairs.json').read_text(encoding='utf-8'))\n[(r['component'],r['transition'],r['new_diagnostic_codes']) for r in pairs if not r['new_passed']]"),1):
        tree=ast.parse(text);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<analysis-cell>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<analysis-cell>','eval'),scope)
        cells.append({'id':'v4-analysis-'+str(i),'cell_type':'code','metadata':{},'execution_count':i,'source':text,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(output/'analysis.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':2}},'cells':cells})
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    print(json.dumps({'status':'analyzed','output':output.name,'transitions':summary['transitions'],
        'infrastructure_review_samples':summary['infrastructure_review_samples']},ensure_ascii=True));return 0


if __name__=='__main__':raise SystemExit(main())
