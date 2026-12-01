"""Freeze the untouched v6 remainder under the verified heartbeat-only version.

Never edits v6 protocol/checkpoint/results or resubmits its unknown model call.
"""
import json
import ast
from pathlib import Path

import run_experiment as runner
from analyze_coverage import read, write_once, hashed
from verify_heartbeat_recovery_v1 import BASELINE, DEST, CHANGED, changes, source_binding

NAME = 'real_system_experiment70_v6_remaining8_hb1_20261201'


def main():
    folder = runner.batch_dir(NAME)
    if folder.exists(): raise ValueError('supplement_already_exists_resume_only')
    report = read(DEST / 'regression/test-results.json')
    cloud = read(DEST / 'cloud/result.json')
    if not report['successful'] or report['implementation_sha256'] != source_binding():
        raise ValueError('same_version_complete_regression_required')
    if cloud['status'] != 'verified' or cloud['changes_from_v6'] != changes():
        raise ValueError('same_version_cloud_lock_verification_required')
    project = runner.SYSTEM
    for relative, digest in read(BASELINE / 'implementation_sha256.json').items():
        name = str(Path(relative).relative_to('implementation')).replace('\\', '/')
        if name not in CHANGED and hashed(project / name) != digest:
            raise ValueError('non_heartbeat_config_dependency_or_source_changed')
    for proof in (DEST / 'regression', DEST / 'cloud'):
        for line in (proof / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest, relative = line.split('  ', 1)
            if hashed(runner.inside(proof / relative, proof)) != digest:
                raise ValueError('verification_payload_changed')
    original = read(BASELINE / 'checkpoint.json')
    samples = read(BASELINE / 'samples.json')
    for sample in samples:
        if hashed(runner.inside(BASELINE / sample['frozen_vue'], BASELINE / 'inputs')) != sample['vue_sha256']:
            raise ValueError('original_frozen_source_changed')
    remainder = [s for s in samples if s['id'] not in original['results']]
    if len(original['results']) != 62 or len(remainder) != 8 or original.get('active_migration_id'):
        raise ValueError('expected_62_collected_8_unsubmitted_no_active_job')
    if any(s['id'] in original['jobs'] for s in remainder):
        raise ValueError('remainder_has_existing_jobs_do_not_duplicate')
    if sum(r['unknown_calls'] for r in original['results'].values()) != 1:
        raise ValueError('unknown_call_inventory_changed_requires_review')
    if (original['results']['localization_workspace']['unknown_calls'] != 1
            or sum(r['passed'] for r in original['results'].values()) != 47):
        raise ValueError('parent_outcome_inventory_changed')
    preserved = {}
    for sample in samples:
        if sample['id'] not in original['results']: continue
        directory = BASELINE / 'samples' / sample['slug']
        for line in (directory / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest, relative = line.split('  ', 1)
            if hashed(runner.inside(directory / relative, directory)) != digest:
                raise ValueError('historical_sample_payload_changed')
        preserved[sample['id']] = {
            'migration_id':original['jobs'][sample['id']]['migration_id'],
            'report_sha256':hashed(directory / 'report.json'),
            'export_manifest_sha256':hashed(directory / 'SHA256SUMS.txt'),
        }
    baseline_files = {p.relative_to(BASELINE).as_posix():hashed(p)
                      for p in BASELINE.rglob('*') if p.is_file()}
    runner.prepare(folder, sample_ids=[s['id'] for s in remainder])
    planned = read(folder / 'samples.json')
    identity = lambda rows: [(s['id'], s['vue_sha256'], s['complexity'], s['component_name']) for s in rows]
    if identity(planned) != identity(remainder):
        raise ValueError('supplement_sources_do_not_match_original_remainder')
    old_protocol, new_protocol = read(BASELINE / 'protocol.json'), read(folder / 'protocol.json')
    invariant = ('strategy', 'max_repair_rounds', 'props', 'actions', 'thresholds',
                 'max_calls_per_sample', 'runtime_profile', 'excluded_example_groups',
                 'model_temperature', 'dataset_evidence_class', 'runner_sha256',
                 'input_manifest_sha256', 'source_group_policy')
    if any(old_protocol[k] != new_protocol[k] for k in invariant):
        raise ValueError('migration_configuration_changed_beyond_heartbeat_version')
    if any(hashed(BASELINE / path) != digest for path, digest in baseline_files.items()):
        raise ValueError('parent_v6_bytes_changed_during_preparation')
    continuation = {
        'scope':'remaining_source_coverage_after_disclosed_heartbeat_infrastructure_change',
        'parent_batch':BASELINE.name, 'supplement_batch':NAME,
        'decision_source':'explicit_user_confirmation', 'user_confirmation':'按照此方案实施',
        'parent_collected':62, 'parent_passed':47, 'supplement_configured':8,
        'all_source_denominator':70, 'same_frozen_implementation_for_all70':False,
        'report_separate_version_counts':True,
        'infrastructure_changes':changes(), 'unchanged_migration_configuration':list(invariant),
        'old_binding_sha256':old_protocol['binding_digest'],
        'new_binding_sha256':new_protocol['binding_digest'],
        'preserved_parent_results':preserved,
        'unknown_call':{'sample_id':'localization_workspace',
                        'migration_id':'105234fa07ee4aa5be0f57f92614df76',
                        'ordinal':3, 'status':'unknown', 'retry':False, 'reclassify':False},
        'supplement_sample_ids':[s['id'] for s in planned],
        'old_jobs_recreated':False, 'old_protocol_or_results_overwritten':False,
        'real_model_calls_during_preparation':0,
        'proofs':{str(proof.relative_to(runner.ROOT)):hashed(proof)
                  for proof in (DEST/'regression/SHA256SUMS.txt', DEST/'cloud/SHA256SUMS.txt')},
    }
    write_once(folder / 'continuation.json', continuation)
    write_once(folder / 'parent_files_sha256.json', baseline_files)
    # A small authoritative mapping supports later per-source coverage without
    # pretending these two infrastructure versions are one controlled batch.
    write_once(folder / 'source_coverage_plan.json', {
        'configured_unique_sources':70,
        'rows':[{'sample_id':s['id'], 'vue_sha256':s['vue_sha256'],
                 'batch':BASELINE.name if s['id'] in original['results'] else NAME,
                 'result_reused_from_other_attempt':False} for s in samples],
    })
    # Execute a small local review; no model/network/SQL in notebook cells.
    scope, cells = {}, []
    sources = [
        "import json\nfrom pathlib import Path\n"
        "root=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/'experiment_runs').is_dir())\n"
        "proof=root/'migration_system/docs/verification/2026-12-01_heartbeat_recovery_v1'\n"
        "regression=json.loads((proof/'regression/test-results.json').read_text(encoding='utf-8'))\n"
        "{k:regression[k] for k in ('successful','tests_run','model_calls')}",
        "cloud=json.loads((proof/'cloud/result.json').read_text(encoding='utf-8'))\n"
        "{k:cloud[k] for k in ('status','original_mutex_path_under_contention',"
        "'independent_presence_committed_while_mutex_held','model_call_count_unchanged')}",
        "continuation=json.loads((root/'experiment_runs'/" + repr(NAME) +
        "/'continuation.json').read_text(encoding='utf-8'))\n"
        "{k:continuation[k] for k in ('parent_collected','parent_passed','supplement_configured',"
        "'same_frozen_implementation_for_all70','unknown_call','supplement_sample_ids')}",
    ]
    for index, source in enumerate(sources, 1):
        tree = ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<review>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<review>', 'eval'), scope)
        cells.append({'cell_type':'code','id':'heartbeat-review-'+str(index),
                      'metadata':{},'source':source,'execution_count':index,
                      'outputs':[{'output_type':'execute_result','execution_count':index,
                                  'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(folder / 'infrastructure_review.ipynb', {
        'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{'runner':'local_python_ast_cells',
                                                             'executed_cells':3}},'cells':cells})
    evidence = ('continuation.json','source_coverage_plan.json','parent_files_sha256.json',
                'infrastructure_review.ipynb','protocol.json','samples.json','implementation_sha256.json')
    write_once(folder / 'continuation_SHA256SUMS.txt', ''.join(
        hashed(folder / name)+'  '+name+'\n' for name in evidence))
    print(json.dumps({'status':'prepared_waiting_for_matching_worker','batch':NAME,
                      'remaining':8,'parent_preserved':62,'old_unknown_call_retried':False,
                      'expected_worker_binding_sha256':new_protocol['binding_digest'],
                      'real_model_calls':0}), flush=True)


if __name__ == '__main__': main()
