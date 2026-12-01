"""Verify final v20 prerequisites and an untouched prepared next70, no job writes."""
import argparse,json
from pathlib import Path
from analyze_coverage import ROOT,RUNS,read,write_once,hashed,inside
from replay_general_repairs_v3 import PROJECT,binding as core_binding
from run_experiment import imports,assert_frozen,batch_dir

TESTS=PROJECT/'docs/verification/2026-11-30_full_v20_guard'
CONTROLS=RUNS/'historical_controls_v20_guard_20261130'
REPLAY=RUNS/'v5_parents_v20_guard_full_replay_20261130'
PREVIOUS=RUNS/'real_system_experiment70_v5_20261128'


def sealed(folder):
    manifest=folder/'SHA256SUMS.txt'
    for line in manifest.read_text(encoding='utf-8').splitlines():
        digest,relative=line.split('  ',1)
        if hashed(inside(folder/relative,folder))!=digest:raise ValueError('sealed_payload_changed')
    return hashed(manifest)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--batch',required=True)
    parser.add_argument('--standalone',required=True,help='Evidence JSON below migration_system/var')
    args=parser.parse_args();batch=batch_dir(args.batch);output=batch/'prepare-verification.json'
    standalone_path=inside(ROOT/args.standalone,PROJECT/'var')
    if output.exists():raise ValueError('immutable_verification_required')
    core=core_binding();payloads={k:sealed(p) for k,p in [('tests',TESTS),('controls',CONTROLS),('replay',REPLAY)]}
    tests=read(TESTS/'test-results.json');controls=read(CONTROLS/'summary.json');replay=read(REPLAY/'summary.json')
    if not tests['successful'] or tests['tests_run']!=468 or len(tests['module_results'])!=81:
        raise ValueError('complete_passing_468_regression_required')
    for folder in (TESTS,CONTROLS,REPLAY):
        if read(folder/'protocol.json')['implementation_sha256']!=core:raise ValueError('same_core_evidence_required')
    if controls['witnesses']!=124 or controls['status_counts']!={'replayed':124} or controls['ordinary_replay_passed']!=124 or controls['new_normalization_regressions']:
        raise ValueError('all_historical_witnesses_and_forced_normalization_protection_required')
    if replay['samples']!=70 or replay['status_counts']!={'replayed':70} or replay['historical_pass_now_failed']:
        raise ValueError('complete70_without_prior_pass_regression_required')
    test_protocol=read(TESTS/'protocol.json')
    if any(hashed(PROJECT/'tests'/(name+'.py'))!=digest for name,digest in test_protocol['test_sha256'].items()):
        raise ValueError('tested_file_changed')
    standalone=read(standalone_path)
    if standalone['status']!='standalone_verified' or not standalone['isolated_outside_checkout'] or standalone['real_model_calls']:
        raise ValueError('standalone_without_paid_calls_required')
    if any(hashed(PROJECT/name)!=digest for name,digest in standalone['implementation_sha256'].items()):
        raise ValueError('standalone_version_changed')
    frozen=read(batch/'implementation_sha256.json')
    if any(frozen.get('implementation/'+name)!=digest for name,digest in core.items()):raise ValueError('tested_core_not_frozen')
    for name,digest in frozen.items():
        relative=Path(name).relative_to('implementation')
        if hashed(inside(batch/name,batch))!=digest or hashed(PROJECT/relative)!=digest:raise ValueError('frozen_bytes_changed')
    protocol=read(batch/'protocol.json');old=read(PREVIOUS/'protocol.json')
    invariant=('strategy','max_repair_rounds','props','actions','thresholds','max_calls_per_sample','max_calls_whole_batch',
        'model_temperature','runtime_profile','dataset_evidence_class','excluded_example_groups','old_jobs_reused',
        'reference_san_used_as_input','validation_and_test_executed')
    if any(protocol[k]!=old[k] for k in invariant):raise ValueError('comparability_setting_changed')
    samples=read(batch/'samples.json');before=read(PREVIOUS/'samples.json')
    identity=lambda rows:[(r['id'],r['vue_sha256'],r['complexity']) for r in rows]
    if len(samples)!=70 or identity(samples)!=identity(before):raise ValueError('same70_source_order_required')
    if protocol['complexity_counts']!={'simple':24,'medium':23,'complex':23}:raise ValueError('stratification_changed')
    excluded=set(protocol['excluded_example_groups'])
    if any(s['id'] not in excluded or s['component_name'] not in excluded for s in samples):raise ValueError('all70_few_shot_exclusions_required')
    if protocol['runner_sha256']!=hashed(ROOT/'experiment_runs/run_experiment.py') or hashed(batch/'runner.py')!=protocol['runner_sha256']:
        raise ValueError('runner_changed')
    load,_,_,_,_,_=imports();settings=load(config_file=protocol['system_config']);expected=assert_frozen(batch,settings)
    checkpoint=read(batch/'checkpoint.json')
    if checkpoint['status']!='prepared' or checkpoint['jobs'] or checkpoint['results']:raise ValueError('untouched_prepared_batch_required')
    result={'status':'prepared_verified_waiting_for_matching_worker','scope':'next_real70_prerequisites_not_model_result',
        'batch_id':batch.name,'samples':70,'tests_passed':468,'test_modules':81,'historical_witnesses_passed':124,
        'forced_normalization_regressions':[],'offline_v5_replay_passed':replay['effective_passed'],
        'real_v5_passed_preserved':49,'real_v5_unknown_call_preserved':True,'old_unknown_calls_retried':False,
        'same70_sources_verified':True,'unchanged_comparability_fields':list(invariant),
        'expected_worker_binding_sha256':expected,'worker_online_claim':False,
        'generation_route':'complete_ssm_and_real_model_not_whole_component_rule_generation',
        'standalone_verified':True,'payloads_sha256':payloads,'standalone_sha256':hashed(standalone_path),
        'script_sha256':hashed(Path(__file__)),'jobs_submitted':0,'model_calls_triggered':0}
    write_once(output,result)
    print(json.dumps({k:v for k,v in result.items() if k not in ('unchanged_comparability_fields','payloads_sha256')},ensure_ascii=True),flush=True)


if __name__=='__main__':main()
