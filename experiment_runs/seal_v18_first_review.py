"""Seal the first v18 evidence checkpoint, explicitly not next70 completion."""
import ast
import json
from pathlib import Path

from analyze_coverage import RUNS, ROOT, read, write_once, hashed, inside
from replay_general_repairs_v3 import binding

OUTPUT = RUNS / 'v18_first_repair_review_20261128'


def verify(folder):
    lines = (folder / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines()
    for line in lines:
        digest, relative = line.split('  ', 1)
        if hashed(inside(folder / relative, folder)) != digest:
            raise ValueError('sealed_payload_changed')
    return len(lines)


def main():
    if OUTPUT.exists():
        raise ValueError('choose_new_immutable_review')
    # Retain, label and seal the failed analysis probe rather than overwrite it.
    failed = RUNS / 'v5_repair_context_v18_projection_20261128'
    write_once(failed / 'failure-observation.json', {
        'status': 'analysis_probe_failed_not_a_model_or_migration_failure',
        'error': 'semantic_builder_did_not_apply_projection',
        'cause': 'probe_incorrectly_required_full_SSM_boundary_for_already_focused_legacy_builder',
        'completed_case_folders': len(list(failed.glob('*/before-context.json'))),
        'later_complete_probe': 'v5_repair_context_v18_projection_verified_20261128',
        'old_files_overwritten': False, 'model_calls': 0, 'cloud_database_access': False})
    if not (failed / 'SHA256SUMS.txt').exists():
        write_once(failed / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(failed).as_posix() + '\n'
            for p in sorted(failed.rglob('*')) if p.is_file()))
    names = ('v5_failure_catalog_v18_20261128', 'v1_v5_passing_controls_v18_20261128',
             'repair_context_catalog_v18_20261128', 'class_branch_factor_v18_20261128',
             'v5_regression_parents_v18_first_20261128',
             'v5_repair_context_v18_projection_verified_20261128', failed.name)
    payloads, inputs = {}, {}
    for name in names:
        folder = RUNS / name
        payloads[name] = verify(folder)
        inputs[name + '/SHA256SUMS.txt'] = hashed(folder / 'SHA256SUMS.txt')
    core = binding()
    for name in ('repair_context_catalog_v18_20261128', 'class_branch_factor_v18_20261128'):
        red, green = read(RUNS / name / 'red/result.json'), read(RUNS / name / 'green/result.json')
        if red['errors'] or not red['failures'] or not green['successful']:
            raise ValueError('focused_RED_GREEN_required')
        if green['implementation_sha256'] != core:
            raise ValueError('same_version_focused_GREEN_required')
    context = read(RUNS / names[5] / 'summary.json')
    replay = read(RUNS / names[4] / 'summary.json')
    controls = read(RUNS / names[1] / 'summary.json')
    if read(RUNS / names[4] / 'protocol.json')['implementation_sha256'] != core:
        raise ValueError('same_version_first_replay_required')
    if read(RUNS / names[5] / 'protocol.json')['implementation_sha256'] != core:
        raise ValueError('same_version_context_probe_required')
    current_results = read(RUNS / 'real_system_experiment70_v5_20261128/summary.json')
    if current_results['completed'] != 70 or current_results['passed'] != 49:
        raise ValueError('historical_real_v5_changed')
    summary = {'status': 'first_two_repairs_verified_full_cycle_incomplete',
        'scope': 'v18_development_checkpoint_not_a_new_real_model_result',
        'v5_real_passed_unchanged': 49, 'all_v5_cases_catalogued': 70,
        'v5_unresolved_or_review': 21, 'v5_final_diagnostic_codes_catalogued': 32,
        'historical_passing_control_components': controls['unique_components'],
        'historical_passing_artifact_witnesses': controls['passing_artifact_witnesses'],
        'all_historical_passing_witnesses_replayed': False,
        'focused_tests_GREEN': 8, 'existing_related_tests_observed_passed': 31,
        'existing_related_tests_observation_source': 'unittest_tool_result_Ran_31_tests_149.886s_OK',
        'complete_375_tests_rerun_for_this_core': False,
        'first_parent_replay': {'samples': replay['samples'], 'passed': replay['effective_passed'],
            'newly_passed': replay['newly_passed'], 'remaining_codes': replay['remaining_codes']},
        'semantic_context_cases': context['semantic_cases_compared'],
        'before_characters': context['before_characters'], 'after_characters': context['after_characters'],
        'remaining_known_code_full_fallback_cases': context['remaining_full_fallback_cases'],
        'model_calls': 0, 'cloud_database_access': False, 'old_unknown_calls_retried': False,
        'implementation_sha256': core, 'payload_files_verified': payloads,
        'next_real70_started': False, 'all_failures_resolved': False,
        'script_sha256': hashed(Path(__file__))}
    write_once(OUTPUT / 'summary.json', summary)
    write_once(OUTPUT / 'input_sha256.json', inputs)
    write_once(OUTPUT / 'remaining_codes.json', read(RUNS / names[0] / 'coverage.json'))
    code = ("import json\nfrom pathlib import Path\nname=" + repr(OUTPUT.name) +
        "\nbase=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] "
        "if p.name==name and (p/'summary.json').is_file())\n"
        "summary=json.loads((base/'summary.json').read_text(encoding='utf-8'))\nsummary")
    scope, cells = {}, []
    for index, source in enumerate((code,
            "remaining=json.loads((base/'remaining_codes.json').read_text(encoding='utf-8'))\n"
            "[(r['code'],r['samples'],r['status']) for r in remaining]"), 1):
        tree = ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<v18-checkpoint>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<v18-checkpoint>', 'eval'), scope)
        cells.append({'id': 'v18-first-' + str(index), 'cell_type': 'code', 'metadata': {},
            'execution_count': index, 'source': source, 'outputs': [{'output_type': 'execute_result',
            'execution_count': index, 'metadata': {}, 'data': {'text/plain': repr(value)}}]})
    write_once(OUTPUT / 'analysis.ipynb', {'nbformat': 4, 'nbformat_minor': 5, 'cells': cells,
        'metadata': {'execution': {'runner': 'local_python_ast_cells', 'executed_cells': 2}}})
    if binding() != core:
        raise ValueError('implementation_changed_during_review')
    write_once(OUTPUT / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.relative_to(OUTPUT).as_posix() + '\n'
        for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps({k: v for k, v in summary.items() if k != 'implementation_sha256'}, ensure_ascii=True), flush=True)


if __name__ == '__main__':
    main()
