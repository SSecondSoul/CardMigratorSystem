"""Record partial repair evidence and all outstanding work; never claim completion."""
import ast
import json
from pathlib import Path

from analyze_coverage import read, write_once, hashed
from repair_v7_corpus import DEST, inventory, binding
from verify_heartbeat_recovery_v1 import seal


def main():
    output = DEST / 'progress_01'
    if output.exists():
        raise ValueError('immutable_progress_already_exists')
    tests = read(DEST / 'first_closure_recheck/result.json')
    if not tests['successful'] or tests['implementation_sha256'] != binding():
        raise ValueError('matching_completed_regression_required')
    for name, fingerprint in read(DEST / 'first_closure_recheck/protocol.json')['test_sha256'].items():
        if hashed(DEST.parents[1] / 'migration_system/tests' / (name + '.py')) != fingerprint:
            raise ValueError('tested_source_changed')
    rows, original = inventory()
    if original != read(DEST / 'before/input_sha256.json'):
        raise ValueError('historical_evidence_changed')
    verified = {}
    for sample, phase in [('NotificationCard', 'first_closure'), ('meeting_poll_scheduler', 'key_closure_recheck')]:
        evidence = read(DEST / phase / sample / 'result.json')
        if evidence['assessment'].get('passed') is not True:
            raise ValueError('configured_checks_not_proven')
        verified[sample] = {'scope': 'offline_frozen_artifact', 'model_calls': 0,
            'proof': (DEST / phase / sample / 'result.json').relative_to(DEST).as_posix(),
            'candidate_sha256': hashed(DEST / phase / sample / 'candidate.san')}
    matrix = []
    for row in rows:
        if row['result']['passed'] or row['result']['unknown_calls']:
            continue
        key = row['sample']['id']
        matrix.append({'sample_id': key, 'historical_batch': row['batch'],
            'historical_status': row['result']['status'], 'historical_stop_reason': row['result']['stop_reason'],
            'historical_error_codes': row['result']['error_codes'],
            'repair_status': 'offline_configured_checks_verified' if key in verified else 'outstanding',
            'historical_result_overwritten': False,
            'note': 'Historical blocked stop is not relabelled as a model quality failure; actual DOM findings remain in scope.'
                if row['result']['status'] == 'blocked' else None})
    remaining = [r['sample_id'] for r in matrix if r['repair_status'] == 'outstanding']
    progress = {'status': 'partial_repairs_continue_before_new70',
        'objective_complete': False, 'real_model_calls_during_this_repair_work': 0,
        'cloud_database_changes': 0, 'known_nonpassed_records': len(matrix),
        'verified_offline_repairs': verified, 'outstanding_sample_ids': remaining,
        'initial_associated_test_failure_preserved': 'first_closure_tests/result.json',
        'initial_test_failure_cause': 'stale_test_only_ui_selector_after_existing_frontend_redesign',
        'test_harness_updated_not_frontend_or_quality_thresholds': True,
        'associated_recheck_tests': tests['tests_run'],
        'historical_payloads_verified_unchanged': len(original),
        'unknown_response_preserved_without_retry': ['localization_workspace'],
        'operator_skip_preserved_without_retry': ['topology_editor'],
        'new70_prepared': False, 'new70_started': False,
        'remaining_work': [
            'Close malformed-script and template failures with source-bound repairs plus syntax-focused generation/repair instructions.',
            'Coordinate native class reflection aliases with explicit reactive render dependencies; preserve source NaN/complement behavior.',
            'Complete source-internal setter, watcher, record/filter and shared-record contract repair without blanket waivers.',
            'Preserve nested state writes, prop-derived initialization and looped select state under real browser actions.',
            'Replay all known failures and existing passes, run complete associated suite, freeze final implementation.',
            'Check final matching Worker and run a new explicitly versioned batch of all 70 sources.'],
        'interpretation': 'Existing development sources; offline improvements are not fresh generation or independent test rates.'}
    write_once(output / 'progress.json', progress)
    write_once(output / 'issue_matrix.json', matrix)
    core = binding()
    write_once(output / 'implementation_sha256.json', core)
    for name in core:
        path = DEST.parents[1] / 'migration_system' / name
        from run_experiment import write_once as write_bytes
        write_bytes(output / 'implementation' / name, path.read_bytes())
    sources = [
        "import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/'experiment_runs').is_dir())\n"
        "folder=root/'experiment_runs/generation_repairs_v7_20261201'\n"
        "baseline=json.loads((folder/'before/summary.json').read_bytes())\n{k:baseline[k] for k in ('collected','passed','known_nonpassed','unknown_response','operator_skipped')}",
        "tests=json.loads((folder/'first_closure_recheck/result.json').read_bytes())\n{k:tests[k] for k in ('successful','tests_run','model_calls','cloud_database_access')}",
        "progress=json.loads((folder/'progress_01/progress.json').read_bytes())\n"
        "{k:progress[k] for k in ('status','verified_offline_repairs','outstanding_sample_ids','objective_complete','new70_started')}"
    ]
    cells, scope = [], {}
    for count, source in enumerate(sources, 1):
        tree = ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<review>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<review>', 'eval'), scope)
        cells.append({'cell_type': 'code', 'id': 'closure-' + str(count), 'metadata': {},
            'source': source, 'execution_count': count, 'outputs': [{'output_type': 'execute_result',
                'execution_count': count, 'metadata': {}, 'data': {'text/plain': repr(value)}}]})
    write_once(output / 'review.ipynb', {'nbformat': 4, 'nbformat_minor': 5,
        'metadata': {'execution': {'runner': 'local_python_ast_cells', 'executed_cells': len(cells)}}, 'cells': cells})
    seal(output)
    print(json.dumps({'status': progress['status'], 'associated_tests': tests['tests_run'],
        'verified_offline_repairs': list(verified), 'outstanding': len(remaining),
        'objective_complete': False, 'new70_started': False}), flush=True)


if __name__ == '__main__':
    main()
