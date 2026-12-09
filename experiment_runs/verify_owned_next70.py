"""Read-only admission gate for the next real 70 after generation repairs.

Does not create jobs, change cloud state or call a model. Successful offline
checks are not a new generation rate and never rewrite prior unknown calls.
"""
import argparse
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST,inventory,BATCHES
from replay_general_repairs_v3 import binding as core_binding
from run_experiment import ROOT,SYSTEM,imports,assert_frozen,batch_dir

REGRESSION=DEST/'owned_automatic_complete_regression_retained_proofs'
CORPUS=DEST/'owned_automatic_final_full_corpus_retained_proofs'
REVIEW=DEST/'owned_production_entry_review'


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--batch',required=True);args=parser.parse_args()
    batch=batch_dir(args.batch);out=batch/'prepare-verification.json'
    if out.exists():raise ValueError('immutable_verification_exists')
    core=core_binding();regression=read(REGRESSION/'result.json');coverage=read(REGRESSION/'protocol.json')
    replay=read(CORPUS/'summary.json');replay_protocol=read(CORPUS/'protocol.json')
    if not regression['successful'] or regression['modules']!=len(coverage['modules']) or regression['tests_run']!=len(coverage['case_ids']):
        raise ValueError('complete_regression_required')
    if coverage['implementation_sha256']!=core or replay_protocol['implementation_sha256']!=core:
        raise ValueError('same_tested_core_required')
    for row in regression['partitions']:
        protocol=read(DEST/row['phase']/'protocol.json')
        if protocol['implementation_sha256']!=core or not row['successful'] or row['failures'] or row['errors']:
            raise ValueError('passing_same_core_partition_required')
        for name,sha in protocol['test_sha256'].items():
            if hashed(SYSTEM/'tests'/(name+'.py'))!=sha:raise ValueError('tested_source_changed')
        for name,sha in protocol['extra_source_sha256'].items():
            if hashed(ROOT/name)!=sha:raise ValueError('tested_auxiliary_source_changed')
    if (replay['records'],replay['syntax_passed'],replay['static_passed'],replay['accepted_artifacts_passed'],
        replay['historical_passes_still_passing'])!=(68,68,68,67,51):
        raise ValueError('complete_known_corpus_and_old_pass_protection_required')
    rows=read(CORPUS/'results.json')
    remaining=[row for row in rows if not row['candidate_gate']['accepted_artifact_passed']]
    if len(remaining)!=1 or remaining[0]['sample_id']!='NotificationCard' or remaining[0]['assessment']['dimensions']!={
        'compile_runtime':'pass','interaction':'not_run','source_baseline':'blocked','static':'pass','structure':'pass','visual':'pass'}:
        raise ValueError('residual_classification_changed_review_required')
    browser=read(CORPUS/'NotificationCard/browser.json')
    if not all(any('Missing required prop: "'+name+'"' in warning for warning in browser['vue']['warnings'])
               for name in ('title','message')):raise ValueError('original_required_prop_warning_evidence_missing')
    if inventory()[1]!=read(DEST/'before/input_sha256.json'):raise ValueError('historical_model_evidence_changed')
    review=read(REVIEW/'summary.json')
    if review['implementation_sha256']!=core or not review['historical_evidence_unchanged']:
        raise ValueError('current_notebook_review_required')
    from card_migration_system.adapters.engine import verify_engine
    engine=verify_engine(SYSTEM/'engine')
    if engine['external_repository_required']:raise ValueError('standalone_engine_required')
    samples=read(batch/'samples.json');previous=read(batch_dir(BATCHES[0])/'samples.json')
    if len(samples)!=70 or len({row['id'] for row in samples})!=70:raise ValueError('all70_required')
    identity=lambda values:[(row['id'],row['vue_sha256'],row['complexity']) for row in values]
    if identity(samples)!=identity(previous):raise ValueError('original70_source_order_or_bytes_changed')
    for sample in previous:
        if hashed(batch_dir(BATCHES[0])/sample['frozen_vue'])!=sample['vue_sha256']:
            raise ValueError('historical_source_changed_including_operator_skipped_input')
    protocol=read(batch/'protocol.json');checkpoint=read(batch/'checkpoint.json')
    if checkpoint['status']!='prepared' or checkpoint['jobs'] or checkpoint['results']:
        raise ValueError('untouched_prepared_batch_required')
    if (protocol['sample_selection']!='all_experiment_70' or protocol['strategy']!='ssm'
        or protocol['max_repair_rounds']!=3 or protocol['props']!={} or protocol['actions']!=[]
        or protocol['thresholds']!={'structure':.95,'ui':.95,'pixel_difference':.05}
        or protocol['old_jobs_reused'] or protocol['reference_san_used_as_input']
        or protocol['validation_and_test_executed'] or protocol['complexity_counts']!={'simple':24,'medium':23,'complex':23}):
        raise ValueError('original_real_batch_protocol_required')
    if any(row['id'] not in protocol['excluded_example_groups'] or row['component_name'] not in protocol['excluded_example_groups'] for row in samples):
        raise ValueError('all70_few_shot_exclusions_required')
    frozen=read(batch/'implementation_sha256.json')
    if any(frozen.get('implementation/'+name)!=sha for name,sha in core.items()):raise ValueError('tested_core_not_frozen')
    for name,sha in frozen.items():
        if hashed(batch/name)!=sha or hashed(SYSTEM/Path(name).relative_to('implementation'))!=sha:
            raise ValueError('frozen_implementation_changed')
    load,_,_,_,_,_=imports();settings=load(config_file=protocol['system_config']);expected=assert_frozen(batch,settings)
    write_once(out,{'status':'offline_admission_passed_worker_still_required','binding_sha256':expected,
        'test_modules':regression['modules'],'test_cases':regression['tests_run'],
        'known_artifacts':68,'accepted_artifacts_passed':67,'protected_prior_passes':51,
        'source_baseline_block_retained':'NotificationCard: original title/message props missing',
        'new_model_batch_size':70,'new_model_calls_started':0,'cloud_business_writes':False,
        'not_an_independent_unseen_test':True,'historical_unknown_and_operator_skip_unchanged':True,
        'evidence_sha256':{str(p.relative_to(ROOT)):hashed(p) for p in [REGRESSION/'result.json',
            REGRESSION/'protocol.json',CORPUS/'summary.json',CORPUS/'protocol.json',REVIEW/'summary.json']}})
    print(json.dumps({'status':'offline_admission_passed_worker_still_required','samples':70,
        'binding_sha256':expected,'model_calls':0,'cloud_business_writes':False}))


if __name__=='__main__':main()
