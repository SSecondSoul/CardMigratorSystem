"""Seal native numeric-model, method-receiver and mounted-order observations."""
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
from test_native_number_model_v105 import NativeNumberModelTests
from test_source_method_bindings_v106 import SourceMethodBindingsTests
from test_source_mounted_v107 import SourceMountedTests
from card_migration_system.adapters.browser import BrowserEvaluator


def main():
    out = DEST / 'number_method_mount_v107_review'
    if out.exists():
        raise ValueError('immutable_review_exists')
    phase = DEST / 'source_bound_owner_v107_joint_closed'
    result, protocol, core = read(phase / 'result.json'), read(phase / 'protocol.json'), binding()
    if not result['successful'] or result['tests_run'] != 89 or core != protocol['implementation_sha256']:
        raise ValueError('complete_matching_core_joint_tests_required')
    evidence = {path.relative_to(ROOT).as_posix(): hashed(path) for path in phase.rglob('*') if path.is_file()}
    evidence[Path(__file__).relative_to(ROOT).as_posix()] = hashed(Path(__file__))
    for name, digest in protocol['extra_source_sha256'].items():
        if hashed(ROOT / name) != digest:
            raise ValueError('joint_runtime_changed')
        evidence[name] = digest
    for name, digest in protocol['test_sha256'].items():
        path = SYSTEM / 'tests' / (name + '.py')
        if hashed(path) != digest:
            raise ValueError('joint_test_changed')
        evidence[path.relative_to(ROOT).as_posix()] = digest
    write_once(out / 'protocol.json', dict(implementation_sha256=core, evidence_sha256=evidence,
        model_calls=0, cloud_database_access=False, production_admission=False))
    cases = [
        (NativeNumberModelTests, 'test_number_blank_exponent_text_and_business_writes_have_source_value_types'),
        (NativeNumberModelTests, 'test_root_input_component_uses_the_same_native_provenance_rule'),
        (SourceMethodBindingsTests, 'test_callbacks_installed_on_window_keep_the_component_receiver'),
        (SourceMethodBindingsTests, 'test_child_mounted_effects_and_listener_removal_follow_visible_source_lifetime'),
        (SourceMountedTests, 'test_child_then_parent_mounted_precedes_parent_watch_and_rerender'),
        (SourceMountedTests, 'test_thrown_child_mounted_does_not_silently_execute_remaining_parent_hook')
    ]
    captures, original = [], BrowserEvaluator.evaluate
    for case_type, name in cases:
        def capture(self, source, target, props, actions):
            raw = original(self, source, target, props, actions)
            folder = out / ('flow-' + str(len(captures) + 1).zfill(2))
            write_bytes(folder / 'SOURCE_DIAGNOSTIC.vue', source.encode())
            write_bytes(folder / 'TARGET_DIAGNOSTIC_UNPROVEN.san', target.encode())
            write_once(folder / 'inputs.json', dict(props=props, actions=actions, case=name))
            for side in ('vue', 'san'):
                write_bytes(folder / (side + '.png'), base64.b64decode(raw[side].pop('png')))
            heatmap = raw['image'].pop('heatmap', None)
            if heatmap:
                write_bytes(folder / 'heatmap.png', base64.b64decode(heatmap.split(',')[-1]))
            write_once(folder / 'browser.json', raw)
            captures.append(dict(case=name, snapshots=len(raw['san']['snapshots']),
                source_errors=raw['vue']['errors'], target_errors=raw['san']['errors'],
                assertions='exact selected fixture DOM, controls, types and error observations; no whole-component claim'))
            return raw

        BrowserEvaluator.evaluate = capture
        try:
            case = case_type(name)
            getattr(case, name)()
        finally:
            BrowserEvaluator.evaluate = original
        print(json.dumps(dict(case=name, passed=True)), flush=True)
    summary = dict(status='native_number_method_and_initial_mounted_capabilities_verified_production_pending',
        joint_tests=result, joint_phase=phase.name, captures=captures,
        implementation_sha256=core, evidence_sha256=evidence,
        model_calls=0, cloud_database_access=False, production_admission=False, new70_started=False, objective_complete=False,
        retained_failed_phases=['source_method_bindings_v106_initial', 'source_mounted_v107_order_and_fault'],
        limitations=['Native number conversion is authorized only for exact Source model paths and attached native input nodes; business assignments are not coerced.',
            'Method binding requires complete body and lexical capture matches, and does not certify unsupported San namespace collisions.',
            'Initial mounted completion is flushed synchronously after all initial native DOM attaches; its queued updates remain asynchronous.',
            'Mounted tests cover the recorded normal and initial-fault cases, not arbitrary error handlers, updated hooks or teardown errors.',
            'Default model value protocols, complete resize/disposal/lifecycle mapping and whole-asset reentry still need production admission.',
            'This joint run is not the prior 76 tests and is not a new model generation or full70 pass rate.'])
    if core != binding() or any(hashed(ROOT / name) != digest for name, digest in evidence.items()):
        raise ValueError('review_evidence_changed')
    if any(hashed(ROOT / name) != digest for name, digest in read(DEST / 'before/input_sha256.json').items()):
        raise ValueError('historical_original_changed')
    write_once(out / 'summary.json', summary)
    expressions = [
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/number_method_mount_v107_review/summary.json").read_bytes())\nrecord["joint_tests"]',
        'record["captures"]', 'record["retained_failed_phases"]', 'record["limitations"]',
        '{key:record[key] for key in ("model_calls","cloud_database_access","production_admission","new70_started","objective_complete")}'
    ]
    cells, scope = [], {}
    for index, code in enumerate(expressions, 1):
        tree = ast.parse(code)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<review>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<review>', 'eval'), scope)
        cells.append(dict(cell_type='code', id='v107-native-' + str(index), source=code, metadata={}, execution_count=index,
            outputs=[dict(output_type='execute_result', execution_count=index, metadata={}, data={'text/plain': repr(value)})]))
    write_once(out / 'review.ipynb', dict(nbformat=4, nbformat_minor=5, cells=cells,
        metadata={'execution': {'runner': 'local_python_ast_cells', 'executed_cells': len(cells)}}))
    seal(out)
    print(json.dumps(dict(status=summary['status'], tests=89, browser_captures=len(captures), notebook_cells=len(cells), new70_started=False)), flush=True)


if __name__ == '__main__':
    main()
