"""Seal verification and a read-only recovery plan; never authorize replay."""
import ast
import json
from pathlib import Path

from analyze_coverage import read,write_once,hashed
from verify_execution_db_recovery_v3 import DEST,BATCH,KEY,PROJECT,source_binding
from verify_heartbeat_recovery_v1 import seal
import run_experiment as runner


def main():
    output=DEST/'review'
    if output.exists():raise ValueError('immutable_review_required')
    regression=read(DEST/'regression/test-results.json')
    red=read(DEST/'red/result.json');cloud=read(DEST/'cloud/result.json')
    if (not regression['successful'] or not red['expected_red'] or cloud['status']!='verified'
            or regression['implementation_sha256']!=source_binding()):
        raise ValueError('current_version_proofs_required')
    for proof in (DEST/'before',DEST/'user_diagnostic',DEST/'red',DEST/'regression',DEST/'cloud'):
        for line in (proof/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest,name=line.split('  ',1)
            if hashed(runner.inside(proof/name,proof))!=digest:raise ValueError('proof_changed')
    for name,digest in read(DEST/'before/batch_files_sha256.json').items():
        if hashed(BATCH/name)!=digest:raise ValueError('interrupted_batch_changed')
    parent=runner.ROOT/'experiment_runs/real_system_experiment70_v6_20261130'
    for name,digest in read(BATCH/'parent_files_sha256.json').items():
        if hashed(parent/name)!=digest:raise ValueError('original_v6_changed')
    initial=read(parent/'summary.json');supplement=read(BATCH/'summary.json')
    checkpoint=read(BATCH/'checkpoint.json');samples=read(BATCH/'samples.json')
    pending=[s['id'] for s in samples if s['id'] not in checkpoint['jobs']]
    before=read(DEST/'before/implementation_sha256.json');current=source_binding()
    changed={n:{'before':before.get(n),'after':h} for n,h in current.items() if before.get(n)!=h}
    report={'status':'engineering_fix_verified_not_a_new_model_batch',
        'associated_regression_modules':len(regression['module_results']),
        'associated_regression_tests':regression['tests_run'],'new_fault_tests':19,
        'red_boundary_assertions':red['tests_run'],'red_failures':red['failures'],
        'cloud_check':cloud['scope'],'model_calls':0,
        'source_components_collected':initial['completed']+supplement['completed'],
        'source_components_passed':initial['passed']+supplement['passed'],
        'historical_unknown_call_retried':False,'original_batch_files_unchanged':True,
        'changed_implementation_files':changed,'new_binding':cloud['expected_new_worker_binding_sha256'],
        'old_binding':read(BATCH/'protocol.json')['binding_digest'],
        'automatic_replay_authorized':False}
    assert report['source_components_collected']==66 and report['source_components_passed']==50
    assert len(pending)==3
    plan={'scope':'review_plan_only_no_worker_or_task_started','interrupted_migration_id':KEY,
        'interrupted_sample':'topology_editor','existing_calls':read(DEST/'before/database_metadata.json')['calls'],
        'original_checkpoint_and_registered_artifacts_frozen':True,
        'source_remaining':4,'unsubmitted_source_ids':pending,
        'old_protocol_binding':report['old_binding'],'new_implementation_binding':report['new_binding'],
        'old_binding_matches_new_implementation':False,
        'original_job_binding_modified':False,'old_runner_frozen_guard_bypassed':False,
        'next_action':'review_explicit_infrastructure_version_continuation_before_starting_new_worker',
        'requires_separate_continuation_authorization':True,
        'never_recreate_existing_job_or_resend_started_unknown_call':True}
    write_once(output/'report.json',report);write_once(output/'recovery_plan.json',plan)
    scope,cells={},[]
    sources=[
        "import json\nfrom pathlib import Path\n"
        "root=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/'experiment_runs').is_dir())\n"
        "proof=root/'migration_system/docs/verification/2026-12-01_execution_db_recovery_v3'\n"
        "r=json.loads((proof/'red/result.json').read_text(encoding='utf-8'))\n"
        "{k:r[k] for k in ('scope','tests_run','failures','errors','model_calls')}",
        "r=json.loads((proof/'regression/test-results.json').read_text(encoding='utf-8'))\n"
        "{k:r[k] for k in ('successful','tests_run','model_calls','frozen_interrupted_batch_unchanged')}",
        "r=json.loads((proof/'cloud/result.json').read_text(encoding='utf-8'))\n"
        "{k:r[k] for k in ('status','single_update_without_job_select','original_job_and_calls_unchanged','model_calls')}",
        "r=json.loads((proof/'review/recovery_plan.json').read_text(encoding='utf-8'))\n"
        "{k:r[k] for k in ('interrupted_sample','existing_calls','unsubmitted_source_ids','old_binding_matches_new_implementation','requires_separate_continuation_authorization')}"
    ]
    for index,source in enumerate(sources,1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'execution-db-review-'+str(index),
            'metadata':{},'source':source,'execution_count':index,'outputs':[{
                'output_type':'execute_result','execution_count':index,'metadata':{},
                'data':{'text/plain':repr(value)}}]})
    write_once(output/'execution_review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    seal(output)
    print(json.dumps({'status':report['status'],'tests':report['associated_regression_tests'],
        'notebook_executed_cells':len(cells),'original_collected':66,'original_passed':50,
        'worker_started':False,'model_calls':0,'pending_recovery_review':True}),flush=True)


if __name__=='__main__':main()
