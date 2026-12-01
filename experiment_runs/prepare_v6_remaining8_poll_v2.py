"""Freeze only the eight never-submitted samples after polling recovery.

No task creation/model calls; retain original v6 and the unused hb1 protocol.
"""
import ast
import json
from pathlib import Path

import run_experiment as runner
from analyze_coverage import read,write_once,hashed
from verify_worker_poll_recovery_v2 import DEST,BASELINE,CHANGED,changes,source_binding

NAME='real_system_experiment70_v6_remaining8_hb2_20261201'
HB1=runner.ROOT/'experiment_runs/real_system_experiment70_v6_remaining8_hb1_20261201'


def main():
    folder=runner.batch_dir(NAME)
    if folder.exists():raise ValueError('supplement_already_exists_resume_only')
    report=read(DEST/'confirmed/test-results.json')
    cloud=read(DEST/'cloud/result.json')
    if not report['successful'] or report['implementation_sha256']!=source_binding():
        raise ValueError('same_version_associated_regression_required')
    if cloud['status']!='verified' or cloud['changes_from_v6']!=changes():
        raise ValueError('same_version_native_timeout_probe_required')
    # hb1 remains an immutable, unused protocol; never overwrite or run it with
    # hb2 code. Its preserved parent file inventory verifies all v6 evidence.
    hb1_checkpoint=read(HB1/'checkpoint.json')
    if hb1_checkpoint['jobs'] or hb1_checkpoint['results']:
        raise ValueError('hb1_jobs_exist_requires_reconciliation')
    for proof in (DEST/'regression',DEST/'confirmed',DEST/'cloud'):
        for line in (proof/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest,relative=line.split('  ',1)
            if hashed(runner.inside(proof/relative,proof))!=digest:
                raise ValueError('verification_payload_changed')
    for line in (HB1/'continuation_SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest,relative=line.split('  ',1)
        if hashed(runner.inside(HB1/relative,HB1))!=digest:raise ValueError('hb1_evidence_changed')
    inventory=read(HB1/'parent_files_sha256.json')
    for relative,digest in inventory.items():
        if hashed(runner.inside(BASELINE/relative,BASELINE))!=digest:
            raise ValueError('parent_v6_evidence_changed')
    for relative,digest in read(BASELINE/'implementation_sha256.json').items():
        name=relative.removeprefix('implementation/')
        if name not in CHANGED and hashed(runner.SYSTEM/name)!=digest:
            raise ValueError('migration_config_dependency_or_source_drift')
    parent=read(BASELINE/'checkpoint.json')
    samples=read(BASELINE/'samples.json')
    pending=[s for s in samples if s['id'] not in parent['results']]
    if len(parent['results'])!=62 or len(pending)!=8 or parent.get('active_migration_id'):
        raise ValueError('expected_62_collected_8_unsubmitted')
    if any(s['id'] in parent['jobs'] for s in pending):raise ValueError('pending_job_already_exists')
    if sum(r['passed'] for r in parent['results'].values())!=47 or sum(r['unknown_calls'] for r in parent['results'].values())!=1:
        raise ValueError('historical_outcome_inventory_changed')
    runner.prepare(folder,sample_ids=[s['id'] for s in pending])
    planned=read(folder/'samples.json')
    identity=lambda rows:[(s['id'],s['vue_sha256'],s['complexity'],s['component_name']) for s in rows]
    if identity(planned)!=identity(pending):raise ValueError('remainder_source_mismatch')
    old,new=read(BASELINE/'protocol.json'),read(folder/'protocol.json')
    invariant=read(HB1/'continuation.json')['unchanged_migration_configuration']
    if any(old[k]!=new[k] for k in invariant):raise ValueError('migration_configuration_changed')
    continuation={
        'scope':'remaining8_after_heartbeat_and_read_only_poll_infrastructure_fixes',
        'parent_batch':BASELINE.name,'supplement_batch':NAME,
        'superseded_unused_preparation':HB1.name,'hb1_jobs':0,
        'decision_source':'existing_user_authorization_to_preserve_unknown_and_continue_only_remaining8',
        'parent_collected':62,'parent_passed':47,'supplement_configured':8,
        'same_frozen_implementation_for_all70':False,'report_separate_version_counts':True,
        'infrastructure_changes':changes(),'unchanged_migration_configuration':invariant,
        'old_binding_sha256':old['binding_digest'],'new_binding_sha256':new['binding_digest'],
        'supplement_sample_ids':[s['id'] for s in planned],
        'unknown_call':read(HB1/'continuation.json')['unknown_call'],
        'old_jobs_recreated':False,'old_protocol_or_results_overwritten':False,
        'real_model_calls_during_preparation':0,
        'associated_regression_tests':report['tests_run'],
        'previous_hb1_full_531_not_claimed_as_current_full_suite':True}
    write_once(folder/'continuation.json',continuation)
    write_once(folder/'parent_files_sha256.json',inventory)
    write_once(folder/'source_coverage_plan.json',{'configured_unique_sources':70,
        'rows':[{'sample_id':s['id'],'vue_sha256':s['vue_sha256'],
            'batch':BASELINE.name if s['id'] in parent['results'] else NAME,
            'result_reused_from_other_attempt':False} for s in samples]})
    scope,cells={},[]
    sources=[
        "import json\nfrom pathlib import Path\n"
        "root=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/'experiment_runs').is_dir())\n"
        "proof=root/'migration_system/docs/verification/2026-12-01_worker_poll_recovery_v2'\n"
        "r=json.loads((proof/'confirmed/test-results.json').read_text(encoding='utf-8'))\n"
        "{k:r[k] for k in ('successful','tests_run','initial_failure_preserved','model_calls')}",
        "r=json.loads((proof/'cloud/result.json').read_text(encoding='utf-8'))\n"
        "{k:r[k] for k in ('status','original_driver_code_preserved','fresh_poll_succeeded','model_call_count_unchanged')}",
        "r=json.loads((root/'experiment_runs'/"+repr(NAME)+"/'continuation.json').read_text(encoding='utf-8'))\n"
        "{k:r[k] for k in ('parent_collected','parent_passed','supplement_configured','unknown_call','supplement_sample_ids')}"
    ]
    for index,source in enumerate(sources,1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'poll-review-'+str(index),'metadata':{},
            'source':source,'execution_count':index,'outputs':[{
                'output_type':'execute_result','execution_count':index,'metadata':{},
                'data':{'text/plain':repr(value)}}]})
    write_once(folder/'infrastructure_review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':3}},'cells':cells})
    names=('continuation.json','parent_files_sha256.json','source_coverage_plan.json',
        'infrastructure_review.ipynb','protocol.json','samples.json','implementation_sha256.json')
    write_once(folder/'continuation_SHA256SUMS.txt',''.join(hashed(folder/n)+'  '+n+'\n' for n in names))
    if any(hashed(BASELINE/n)!=h for n,h in inventory.items()):raise ValueError('parent_mutated_during_prepare')
    print(json.dumps({'status':'prepared_waiting_for_matching_worker','batch':NAME,
        'remaining':8,'old_results_preserved':62,'model_calls':0,
        'expected_worker_binding_sha256':new['binding_digest']}),flush=True)


if __name__=='__main__':main()
