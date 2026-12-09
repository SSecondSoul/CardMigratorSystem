"""Freeze actual default-scope watch/form observations, without production waiver."""
import ast
import base64
import json
from pathlib import Path
import sys

from analyze_coverage import read, hashed, write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT, SYSTEM, write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal

sys.path.insert(0, str(SYSTEM / 'tests'))
from test_source_bound_owner_assembly_v102 import SourceBoundOwnerAssemblyTests, assemble
from test_identity_readonly_cache_v95 import actual
from card_migration_system.adapters.browser import BrowserEvaluator


def main():
    out = DEST / 'actual_watch_model_v104_review'
    if out.exists():
        raise ValueError('immutable_review_exists')
    phase = DEST / 'source_bound_owner_v104_source_prop_arrays'
    receipt, protocol, core = read(phase / 'result.json'), read(phase / 'protocol.json'), binding()
    if not receipt['successful'] or receipt['tests_run'] != 27 or core != protocol['implementation_sha256']:
        raise ValueError('complete_same_core_focused_regression_required')
    evidence = {path.relative_to(ROOT).as_posix(): hashed(path) for path in phase.rglob('*') if path.is_file()}
    evidence[Path(__file__).relative_to(ROOT).as_posix()] = hashed(Path(__file__))
    for name, digest in protocol['extra_source_sha256'].items():
        if hashed(ROOT / name) != digest:
            raise ValueError('bound_runtime_changed')
        evidence[name] = digest
    for name, digest in protocol['test_sha256'].items():
        path = SYSTEM / 'tests' / (name + '.py')
        if hashed(path) != digest:
            raise ValueError('bound_test_changed')
        evidence[path.relative_to(ROOT).as_posix()] = digest
    write_once(out / 'protocol.json', dict(implementation_sha256=core, evidence_sha256=evidence,
        model_calls=0, cloud_database_access=False, production_admission=False))
    flows = []
    names = [
        'test_actual_task_default_deep_watch_updates_statistics_and_shared_row_views',
        'test_actual_task_settings_and_shallow_form_watch_compose_without_user_field_configuration',
        'test_actual_monitor_boolean_checkboxes_can_toggle_back_and_save_under_default_source_shape'
    ]
    original = BrowserEvaluator.evaluate
    for index, name in enumerate(names, 1):
        folder = out / ('flow-' + str(index))

        def capture(self, source, target, props, actions):
            raw = original(self, source, target, props, actions)
            write_bytes(folder / 'SOURCE_ORIGINAL.vue', source.encode())
            write_bytes(folder / 'TARGET_DIAGNOSTIC_UNPROVEN.san', target.encode())
            write_once(folder / 'inputs.json', dict(props=props, actions=actions, case=name))
            for side in ('vue', 'san'):
                write_bytes(folder / (side + '.png'), base64.b64decode(raw[side].pop('png')))
            heatmap = raw['image'].pop('heatmap', None)
            if heatmap:
                write_bytes(folder / 'heatmap.png', base64.b64decode(heatmap.split(',')[-1]))
            write_once(folder / 'browser.json', raw)
            flows.append(dict(case=name, snapshots=len(raw['san']['snapshots']), compared_observations='case assertions only; not whole-component equivalence'))
            return raw

        BrowserEvaluator.evaluate = capture
        try:
            case = SourceBoundOwnerAssemblyTests(name)
            getattr(case, name)()
        finally:
            BrowserEvaluator.evaluate = original
        print(json.dumps(dict(case=name, passed=True)), flush=True)
    plans = []
    corpus = read(DEST / 'before/corpus.json')
    for sample in ('TaskManager', 'MonitoringDashboard'):
        source, target = actual(sample)
        proposal = assemble(source, target)
        if not proposal['eligible']:
            raise ValueError('fresh_actual_assembly_failed')
        folder = out / sample
        write_once(folder / 'assembly.json', {key: value for key, value in proposal.items() if key != 'code'})
        write_bytes(folder / 'DIAGNOSTIC_UNPROVEN.san', proposal['code'].encode())
        plans.append(dict(sample=sample, owner_definitions=len(proposal['owners']),
            callback_and_effect_graph_bound=proposal['source_watch_callbacks_and_effect_graph_bound'],
            exact_nested_model_paths=sum(len(owner['source_model_owned_paths']) for owner in proposal['owners']),
            checkbox_attribute_repairs=sum(len(owner['model_attribute_repairs']) for owner in proposal['owners']),
            value_semantics_or_lifecycle_proven=False, production_admission=False))
        row = next(row for row in corpus if row['sample']['id'] == sample)
        for path in (ROOT / 'experiment_runs' / row['batch'] / row['sample']['frozen_vue'],
                     DEST / 'full_known_corpus_gate_v88' / sample / 'candidate.san'):
            evidence[path.relative_to(ROOT).as_posix()] = hashed(path)
    full = DEST / 'console_capture_v102_full_known_corpus'
    for path in (full / 'summary.json', full / 'protocol.json'):
        evidence[path.relative_to(ROOT).as_posix()] = hashed(path)
    summary = dict(status='actual_default_watch_form_and_checkbox_flows_verified_production_pending',
        focused_receipt=receipt, flows=flows, actual_plans=plans,
        console_capture_full_corpus=read(full / 'summary.json'),
        classification={'source_baseline_missing_inputs': ['NotificationCard'], 'retained_production_migration_failures': ['TaskManager', 'MonitoringDashboard']},
        model_calls=0, cloud_database_access=False, new70_started=False, objective_complete=False, production_admission=False,
        implementation_sha256=core, evidence_sha256=evidence,
        limitations=['27 focused cases are not the earlier 64-case joint run, and neither is a new full70 model generation.',
            'Checkbox correction uses declared Boolean defaults and registered parent-prop links, not arbitrary external/persisted values.',
            'Numeric input/select value types, all native model semantics, resize/disposal and whole artifact reentry remain unproven.',
            'Actual flows compare explicit row/statistic/form/checkbox observations; random chart pixels and all component APIs are not certified.',
            'These assemblers remain experimental and do not suppress production static findings.'],
        retained_failed_phases=['source_bound_owner_v103_watch_composition', 'source_bound_owner_v104_model_paths', 'source_bound_owner_v104_boolean_checkbox'])
    if core != binding() or any(hashed(ROOT / name) != digest for name, digest in evidence.items()):
        raise ValueError('review_inputs_changed')
    if any(hashed(ROOT / name) != digest for name, digest in read(DEST / 'before/input_sha256.json').items()):
        raise ValueError('historical_input_changed')
    write_once(out / 'summary.json', summary)
    cells, scope = [], {}
    expressions = [
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/actual_watch_model_v104_review/summary.json").read_bytes())\nrecord["focused_receipt"]',
        'record["actual_plans"]', 'record["flows"]', 'record["console_capture_full_corpus"]', 'record["limitations"]'
    ]
    for index, code in enumerate(expressions, 1):
        tree = ast.parse(code)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<review>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<review>', 'eval'), scope)
        cells.append(dict(cell_type='code', id='v104-native-flow-' + str(index), metadata={}, source=code, execution_count=index,
            outputs=[dict(output_type='execute_result', execution_count=index, metadata={}, data={'text/plain': repr(value)})]))
    write_once(out / 'review.ipynb', dict(nbformat=4, nbformat_minor=5,
        metadata={'execution': {'runner': 'local_python_ast_cells', 'executed_cells': len(cells)}}, cells=cells))
    seal(out)
    print(json.dumps(dict(status=summary['status'], actual_flows=len(flows), notebook_cells=len(cells), new70_started=False)), flush=True)


if __name__ == '__main__':
    main()
