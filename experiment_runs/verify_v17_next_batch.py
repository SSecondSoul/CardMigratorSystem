"""Verify immutable v17 prerequisites and a prepared next70; never queue jobs."""
import json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding as core_binding
from summarize_v4_v17 import verify
from run_experiment import imports,assert_frozen

BATCH=RUNS/'real_system_experiment70_v5_20261128'
PREVIOUS=RUNS/'real_system_experiment70_v4_20261127'
TESTS=PROJECT/'docs/verification/2026-11-28_full_v17_scoped'
SUPPLEMENT=RUNS/'reused_source_contracts_v17_verified_20261128'
REVIEW=RUNS/'v4_parents_v17_scoped_review_20261128'
STANDALONE=PROJECT/'var/refactor-verification/20261128_v17_scoped_watch_timer.json'


def main():
    output=BATCH/'prepare-verification.json'
    if output.exists():raise ValueError('preparation_already_verified_do_not_overwrite')
    protocol=read(BATCH/'protocol.json');old=read(PREVIOUS/'protocol.json');core=core_binding()
    tests=read(TESTS/'test-results.json');supplement=read(SUPPLEMENT/'test-results.json');review=read(REVIEW/'summary.json')
    if not tests['successful'] or not supplement['successful'] or not review['tests_successful']:
        raise ValueError('passing_full_and_supplemental_tests_required')
    if tests['implementation_sha256']!=core or supplement['implementation_sha256']!=core:
        raise ValueError('same_version_tests_required')
    for name,digest in read(TESTS/'protocol.json')['tests_sha256'].items():
        if hashed(PROJECT/'tests'/(name+'.py'))!=digest:raise ValueError('tested_file_changed')
    if supplement['test_sha256']!=hashed(PROJECT/'tests/test_reused_source_contract_witnesses_v17.py'):
        raise ValueError('supplemental_test_changed')
    standalone=read(STANDALONE)
    if standalone['status']!='standalone_verified' or not standalone['isolated_outside_checkout']:
        raise ValueError('standalone_verification_required')
    for name,digest in standalone['implementation_sha256'].items():
        if hashed(PROJECT/name)!=digest:raise ValueError('standalone_implementation_changed')
    payloads={k:verify(p) for k,p in [('tests',TESTS),('supplement',SUPPLEMENT),('review',REVIEW)]}
    # Verify every copied implementation byte, not only the high-level binding.
    implementation=read(BATCH/'implementation_sha256.json')
    for name,digest in implementation.items():
        relative=Path(name).relative_to('implementation')
        if hashed(BATCH/name)!=digest or hashed(PROJECT/relative)!=digest:
            raise ValueError('frozen_implementation_changed')
    if any(implementation.get('implementation/'+name)!=digest for name,digest in core.items()):
        raise ValueError('tested_core_not_frozen')
    invariant_fields=('strategy','max_repair_rounds','props','actions','thresholds','max_calls_per_sample',
        'max_calls_whole_batch','model_temperature','runtime_profile','dataset_evidence_class',
        'excluded_example_groups','old_jobs_reused','reference_san_used_as_input','validation_and_test_executed')
    if any(protocol[k]!=old[k] for k in invariant_fields):raise ValueError('comparability_setting_changed')
    samples=read(BATCH/'samples.json');old_samples=read(PREVIOUS/'samples.json')
    identity=lambda rows:[(r['id'],r['vue_sha256'],r['complexity']) for r in rows]
    if len(samples)!=70 or identity(samples)!=identity(old_samples):raise ValueError('same70_source_order_required')
    if protocol['complexity_counts']!={'simple':24,'medium':23,'complex':23}:
        raise ValueError('stratification_changed')
    excluded=set(protocol['excluded_example_groups'])
    if any(s['id'] not in excluded or s['component_name'] not in excluded for s in samples):
        raise ValueError('all70_few_shot_exclusions_required')
    if protocol['runner_sha256']!=hashed(ROOT/'experiment_runs/run_experiment.py') or hashed(BATCH/'runner.py')!=protocol['runner_sha256']:
        raise ValueError('frozen_runner_changed')
    load,_,_,_,_,_=imports();settings=load(config_file=protocol['system_config'])
    expected=assert_frozen(BATCH,settings)
    checkpoint=read(BATCH/'checkpoint.json')
    if checkpoint['status']!='prepared' or checkpoint['jobs'] or checkpoint['results']:
        raise ValueError('untouched_prepared_batch_required')
    result={'status':'prepared_and_verified_waiting_for_matching_worker_not_started',
        'batch_id':BATCH.name,'scope':'next_real70_prerequisites_not_a_model_result',
        'samples':70,'complexity_counts':protocol['complexity_counts'],
        'frozen_implementation_files':len(implementation),'same_version_core_files':len(core),
        'tests_passed':tests['tests_run']+supplement['tests_run'],
        'test_modules':len(tests['module_results'])+len(supplement['module_results']),
        'standalone_verified':True,'offline_replay_passed':review['effective_passed'],
        'offline_replay_regressions':review['historical_pass_now_failed'],
        'real_v4_result_preserved':{'passed':48,'denominator':70,'unknown_model_calls':1},
        'unchanged_comparability_fields':list(invariant_fields),'same70_sources_verified':True,
        'runner_sha256':protocol['runner_sha256'],'expected_worker_binding_sha256':expected,
        'payloads_verified':payloads,'model_calls_triggered':0,'jobs_submitted':0,
        'worker_online_claim':False,'generation_route':'full_ssm_and_real_model_not_whole_component_rule_generation',
        'unknown_old_calls_retried':False,'script_sha256':hashed(Path(__file__)),
        'evidence_sha256':{'tests':hashed(TESTS/'SHA256SUMS.txt'),'supplement':hashed(SUPPLEMENT/'SHA256SUMS.txt'),
            'review':hashed(REVIEW/'SHA256SUMS.txt'),'standalone':hashed(STANDALONE)}}
    write_once(output,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('unchanged_comparability_fields','evidence_sha256')},ensure_ascii=True),flush=True)


if __name__=='__main__':main()
