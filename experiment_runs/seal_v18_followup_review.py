"""Seal the current source-bound followups and execute a small evidence notebook."""
import ast
import json
from analyze_coverage import RUNS, hashed, read, write_once, inside
from replay_general_repairs_v3 import binding

OUTPUT = RUNS / 'v18_followup_review_20261128'


def main():
    if OUTPUT.exists():
        raise ValueError('immutable_review_exists')
    names = ('v18_followup_focused_verified_20261128', 'single_reparent_v18_20261128',
        'repair_context_followup_v18_20261128', 'template_receiver_modifier_v18_20261128',
        'v5_syntax_parents_v18_first_20261128', 'v5_structure_parent_v18_20261128')
    inputs = {}
    for name in names:
        folder = RUNS / name
        for line in (folder / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest, relative = line.split('  ', 1)
            if hashed(inside(folder / relative, folder)) != digest:
                raise ValueError('frozen_evidence_changed')
        inputs[name + '/SHA256SUMS.txt'] = hashed(folder / 'SHA256SUMS.txt')
    core = binding()
    focused = read(RUNS / names[0] / 'summary.json')
    if not focused['successful'] or focused['implementation_sha256'] != core:
        raise ValueError('same_core_focused_verification_required')
    structural = read(RUNS / names[-1] / 'summary.json')
    syntax = read(RUNS / names[-2] / 'summary.json')
    summary = {'status': 'intermediate_repairs_verified_full_regression_running',
        'scope': 'offline_generic_repairs_not_new_real_model_results',
        'implementation_sha256': core, 'focused_tests_passed': focused['tests'],
        'reparent_initial_harness_failure_preserved': True,
        'same_core_structure_parent': structural,
        'earlier_syntax_parent_observation': syntax,
        'earlier_syntax_observation_is_not_final_core_full_replay': True,
        'real_v5_completed': 70, 'real_v5_passed_unchanged': 49,
        'real_model_calls': 0, 'unknown_response_retries': 0,
        'cloud_database_access': False, 'all_failures_resolved': False,
        'full_related_suite': 'migration_system/docs/verification/2026-11-28_full_v18_intermediate',
        'full_frozen_replay': 'v5_parents_v18_intermediate_full_replay_20261128',
        'full_runs_status_when_sealed': 'running_no_pass_claim',
        'next_real_batch_prepared_or_submitted': False}
    write_once(OUTPUT / 'summary.json', summary)
    write_once(OUTPUT / 'input_sha256.json', inputs)
    code = ('import json\nfrom pathlib import Path\nname=' + repr(OUTPUT.name) + '\n'
        "base=next(p for root in [Path.cwd(),*Path.cwd().parents] for p in [root,root/'experiment_runs'/name] "
        "if p.name==name and (p/'summary.json').is_file())\n"
        "record=json.loads((base/'summary.json').read_text(encoding='utf-8'))\n"
        "{k:v for k,v in record.items() if k!='implementation_sha256'}")
    second = ("checks={k:record[k] for k in ('focused_tests_passed','real_v5_passed_unchanged',"
        "'all_failures_resolved','next_real_batch_prepared_or_submitted')}\n"
        "assert checks['focused_tests_passed']==21 and checks['real_v5_passed_unchanged']==49\n"
        "assert not checks['all_failures_resolved'] and not checks['next_real_batch_prepared_or_submitted']\nchecks")
    scope, cells = {}, []
    for number, source in enumerate((code, second), 1):
        tree = ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<v18-followup-review>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<v18-followup-review>', 'eval'), scope)
        cells.append({'id': 'v18-followup-' + str(number), 'cell_type': 'code', 'metadata': {},
            'execution_count': number, 'source': source, 'outputs': [{'output_type': 'execute_result',
                'execution_count': number, 'metadata': {}, 'data': {'text/plain': repr(value)}}]})
    write_once(OUTPUT / 'analysis.ipynb', {'nbformat': 4, 'nbformat_minor': 5, 'cells': cells,
        'metadata': {'execution': {'runner': 'local_python_ast_cells', 'executed_cells': 2}}})
    if binding() != core:
        raise ValueError('core_changed_during_seal')
    write_once(OUTPUT / 'SHA256SUMS.txt', ''.join(hashed(p) + '  ' + p.name + '\n'
        for p in sorted(OUTPUT.iterdir()) if p.is_file()))
    print(json.dumps({'sealed': OUTPUT.name, 'executed_notebook_cells': 2, 'real_model_calls': 0}), flush=True)


if __name__ == '__main__':
    main()
