"""Evidence-only checkpoint after the composed v5 replay; never queues jobs."""
import ast
import argparse
import json
import re

from analyze_coverage import read, write_once, hashed
from verify_heartbeat_recovery_v1 import seal
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import SYSTEM, write_once as write_bytes


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--progress',default='progress_02')
    parser.add_argument('--replay',default='composed_failure_replay_v5')
    parser.add_argument('--tests',default='composed_tests_v5')
    args=parser.parse_args()
    if not all(re.fullmatch(r'[A-Za-z0-9_]+',value) for value in [args.progress,args.replay,args.tests]):
        raise ValueError('invalid_evidence_phase')
    output = DEST / args.progress
    if output.exists():
        raise ValueError('immutable_progress_exists')
    phase = DEST / args.replay
    tests = read(DEST / args.tests / 'result.json')
    if not tests['successful']:
        raise ValueError('matching_green_regression_required')
    summary = read(phase / 'summary.json')
    core = binding()
    if core != read(phase / 'protocol.json')['implementation_sha256']:
        raise ValueError('replay_version_changed')
    if core != read(DEST / args.tests / 'protocol.json')['implementation_sha256']:
        raise ValueError('test_version_changed')
    for name, sha in read(DEST / args.tests / 'protocol.json')['test_sha256'].items():
        if hashed(SYSTEM / 'tests' / (name + '.py')) != sha:
            raise ValueError('regression_test_changed')
    if not summary['historical_evidence_unchanged']:
        raise ValueError('historical_payload_changed')
    corpus = read(DEST / 'before/corpus.json')
    all_results = read(phase / 'results.json')
    known_ids={r['sample']['id'] for r in corpus if not r['result']['passed'] and not r['result']['unknown_calls']}
    results=[r for r in all_results if r['sample_id'] in known_ids]
    if len(all_results) not in (17,68) or len(results)!=17 or {r['sample_id'] for r in results}!=known_ids:
        raise ValueError('incomplete_known_failure_replay')
    if len({r['sample_id'] for r in all_results})!=len(all_results):
        raise ValueError('duplicate_replay_sample')
    original = {r['sample']['id']: r for r in corpus}
    matrix = []
    for result in results:
        name = result['sample_id']
        row = original[name]
        assessment = result.get('assessment') or {}
        matrix.append({'sample_id': name, 'historical_status': row['result']['status'],
            'historical_stop_reason': row['result']['stop_reason'],
            'historical_error_codes': row['result']['error_codes'],
            'current_syntax': result['syntax']['status'],
            'current_static_passed': result.get('static_passed'),
            'current_static_codes': result.get('codes'),
            'current_dimensions': assessment.get('dimensions'),
            'current_diagnostic_codes': sorted({x.get('code') for x in assessment.get('diagnostics', []) if x.get('code')}),
            'candidate_gate':result.get('candidate_gate'),
            'offline_configured_checks_passed': assessment.get('passed') is True
                and (not summary.get('candidate_gate_executed') or result.get('candidate_gate',{}).get('accepted_artifact_passed') is True),
            'historical_result_overwritten': False})
    verified = [r['sample_id'] for r in matrix if r['offline_configured_checks_passed']]
    old_passes=[r for r in all_results if r['historical_passed']]
    preserved=[r['sample_id'] for r in old_passes if r.get('assessment',{}).get('passed') is True
        and (not summary.get('candidate_gate_executed') or r.get('candidate_gate',{}).get('accepted_artifact_passed') is True)]
    progress = {'status': 'generic_repair_work_active_not_new_model_batch', 'objective_complete': False,
        'known_nonpassed_records': 17, 'verified_offline_repairs': verified,
        'outstanding_sample_ids': [r['sample_id'] for r in matrix if not r['offline_configured_checks_passed']],
        'associated_tests': tests, 'historical_results_unchanged': True,
        'old_passing_corpus_replayed':len(old_passes),'old_passing_corpus_preserved':len(preserved),
        'old_passing_corpus_replay_still_required':51-len(old_passes),
        'old_passing_corpus_unresolved':[r['sample_id'] for r in old_passes if r['sample_id'] not in preserved],
        'new70_prepared': False, 'new70_started': False,
        'model_calls_during_repair_work': 0, 'cloud_database_changes': 0,
        'unknown_response_preserved_without_retry': ['localization_workspace'],
        'operator_skip_preserved_without_retry': ['topology_editor'],
        'thresholds_and_model_budget_relaxed': False,
        'remaining_work': ['Finish remaining real generated-code failure families.',
            'Replay previous passes and complete the full relevant regression suite.',
            'Freeze final runtime, verify matching Worker, and run a new 70-source real-model batch.'],
        'interpretation': 'Reused development sources; offline repair checks are not fresh model generation or independent test rates.'}
    write_once(output / 'progress.json', progress)
    write_once(output / 'issue_matrix.json', matrix)
    write_once(output / 'implementation_sha256.json', core)
    for name in core:
        write_bytes(output / 'implementation' / name, (SYSTEM / name).read_bytes())
    scope, cells = {}, []
    sources = [
        "import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/'experiment_runs').is_dir())\n"
        "folder=root/'experiment_runs/generation_repairs_v7_20261201'\n"
        f"summary=json.loads((folder/'{args.replay}/summary.json').read_bytes())\nsummary",
        f"tests=json.loads((folder/'{args.tests}/result.json').read_bytes())\ntests",
        f"progress=json.loads((folder/'{args.progress}/progress.json').read_bytes())\n"
        "{k:progress[k] for k in ('verified_offline_repairs','outstanding_sample_ids','objective_complete','new70_started')}"
    ]
    for count, source in enumerate(sources, 1):
        tree = ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<review>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<review>', 'eval'), scope)
        cells.append({'cell_type': 'code', 'id': 'v7-progress02-' + str(count), 'metadata': {},
            'source': source, 'execution_count': count, 'outputs': [{'output_type': 'execute_result',
                'execution_count': count, 'metadata': {}, 'data': {'text/plain': repr(value)}}]})
    write_once(output / 'review.ipynb', {'nbformat': 4, 'nbformat_minor': 5,
        'metadata': {'execution': {'runner': 'local_python_ast_cells', 'executed_cells': len(cells)}}, 'cells': cells})
    seal(output)
    print(json.dumps({'status': progress['status'], 'verified': verified,
        'remaining': len(progress['outstanding_sample_ids']), 'new70_started': False}))


if __name__ == '__main__':
    main()
