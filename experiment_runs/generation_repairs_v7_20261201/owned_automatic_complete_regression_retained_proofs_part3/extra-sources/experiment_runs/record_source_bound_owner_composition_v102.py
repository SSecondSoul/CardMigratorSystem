"""Seal automatic owner/read/write composition evidence; never waive failures."""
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
from test_identity_readonly_cache_v95 import actual
from test_profile_owner_runtime_v100 import ProfileOwnerRuntimeTests
from test_source_bound_owner_assembly_v102 import SourceBoundOwnerAssemblyTests, assemble
from test_owned_writer_plan_v101 import plan
from test_source_owner_profiles_v98 import compile_profile


def main():
    out = DEST / 'source_bound_v102_review_closed'
    if out.exists():
        raise ValueError('immutable_review_exists')
    phase = DEST / 'source_bound_owner_v102_joint_closed'
    core, protocol, result = binding(), read(phase / 'protocol.json'), read(phase / 'result.json')
    if not result['successful'] or result['tests_run'] != 64 or core != protocol['implementation_sha256']:
        raise ValueError('complete_same_core_joint_regression_required')
    evidence = {p.relative_to(ROOT).as_posix(): hashed(p) for p in phase.rglob('*') if p.is_file()}
    recorder_name = Path(__file__).relative_to(ROOT).as_posix()
    evidence[recorder_name] = hashed(Path(__file__))
    for name, digest in protocol['extra_source_sha256'].items():
        if name == recorder_name:
            # The recorder is not imported by the 64 tests. Revision 2 only
            # shortens evidence paths for Windows MAX_PATH. Preserve and verify
            # its old frozen bytes; bind this recorder revision separately.
            if hashed(phase / 'extra-sources' / name) != digest:
                raise ValueError('frozen_prior_recorder_changed')
            continue
        if hashed(ROOT / name) != digest:
            raise ValueError('bound_extra_source_changed')
        evidence[name] = digest
    for name, digest in protocol['test_sha256'].items():
        path = SYSTEM / 'tests' / (name + '.py')
        if hashed(path) != digest:
            raise ValueError('bound_test_changed')
        evidence[path.relative_to(ROOT).as_posix()] = digest
    write_once(out / 'protocol.json', dict(implementation_sha256=core, evidence_sha256=evidence,
        model_calls=0, cloud_database_access=False, production_admission=False))
    flows = []

    def save(folder, source, target, actions, raw):
        write_bytes(folder / 'SOURCE_DIAGNOSTIC.vue', source.encode())
        write_bytes(folder / 'TARGET_DIAGNOSTIC_ONLY_UNPROVEN.san', target.encode())
        write_once(folder / 'actions.json', actions)
        for side in ('vue', 'san'):
            write_bytes(folder / (side + '.png'), base64.b64decode(raw[side].pop('png')))
        heatmap = raw['image'].pop('heatmap', None)
        if heatmap:
            write_bytes(folder / 'heatmap.png', base64.b64decode(heatmap.split(',')[-1]))
        write_once(folder / 'browser.json', raw)

    for name in [
        'test_native_renderer_adds_hidden_record_reads_without_double_evaluating_callback',
        'test_hiding_branch_does_not_eagerly_refresh_previously_observed_getter_via_change_notice'
    ]:
        case = ProfileOwnerRuntimeTests(name)
        original = case.check

        def capture(source, target, actions):
            raw = original(source, target, actions)
            save(out / 'native-flows' / ('case-' + str(len(flows) + 1).zfill(2)), source, target, actions, raw)
            flows.append(dict(case=name, snapshots=len(raw['san']['snapshots']), all_raw_dom_distances_zero=True,
                diagnostic_console_probes=True, full_component_migration_claimed=False))
            return raw

        case.check = capture
        getattr(case, name)()
        print(json.dumps(flows[-1]), flush=True)
    for name in [
        'test_automatic_compiled_setup_keeps_source_data_factory_literal_and_composes_live_native_lists',
        'test_source_async_completion_and_native_owned_sort_keep_original_target_constructors',
        'test_automatically_registered_child_owners_keep_drafts_across_moves_and_reset_only_changed_keys'
    ]:
        case = SourceBoundOwnerAssemblyTests(name)
        original = case.check

        def capture(source, target, actions):
            raw, proposal = original(source, target, actions)
            folder = out / 'native-flows' / ('case-' + str(len(flows) + 1).zfill(2))
            save(folder, source, proposal['code'], actions, raw)
            write_bytes(folder / 'TARGET_MODEL_SHAPE_INPUT.san', target.encode())
            write_once(folder / 'assembly.json', {key: value for key, value in proposal.items() if key != 'code'})
            flows.append(dict(case=name, snapshots=len(raw['san']['snapshots']), all_raw_dom_distances_zero=True,
                automatic_owner_count=len(proposal['owners']), full_component_migration_claimed=False))
            return raw, proposal

        case.check = capture
        getattr(case, name)()
        print(json.dumps(flows[-1]), flush=True)
    actual_plans = []
    corpus = read(DEST / 'before/corpus.json')
    for sample, owners in [('TaskManager', 6), ('MonitoringDashboard', 8)]:
        source, target = actual(sample)
        profile, writers, proposal = compile_profile(source, target), plan(source, target), assemble(source, target)
        if not all(item['eligible'] for item in (profile, writers, proposal)) or len(proposal['owners']) != owners:
            raise ValueError('actual_source_bound_plan_not_closed')
        folder = out / 'actual-plans' / sample
        write_once(folder / 'read-profiles.json', profile)
        write_once(folder / 'writer-plan.json', {key: value for key, value in writers.items() if key != 'code'})
        write_once(folder / 'assembly.json', {key: value for key, value in proposal.items() if key != 'code'})
        write_bytes(folder / 'DIAGNOSTIC_ONLY_UNPROVEN.san', proposal['code'].encode())
        row = next(row for row in corpus if row['sample']['id'] == sample)
        for path in [ROOT / 'experiment_runs' / row['batch'] / row['sample']['frozen_vue'],
                     DEST / 'full_known_corpus_gate_v88' / sample / 'candidate.san']:
            evidence[path.relative_to(ROOT).as_posix()] = hashed(path)
        actual_plans.append(dict(sample=sample, automatic_owner_definitions=owners,
            rewritten_source_matched_methods=len(writers['methods']), retained_writer_reviews=writers['reviews'],
            full_component_browser_pass_claimed=False, source_watch_and_hooks_proven=False))
    historical = read(DEST / 'before/summary.json')
    historical_gate = read(DEST / 'full_known_corpus_gate_v88/summary.json')
    summary = dict(status='automatic_read_write_and_native_owner_composition_verified_full_production_integration_pending',
        joint_receipt=result, joint_phase=phase.name, native_controls=flows, actual_source_plans=actual_plans,
        implementation_sha256=core, evidence_sha256=evidence, historical_actual_model_results=historical,
        historical_v88_offline_gate=historical_gate, historical_gate_not_current_core_certification=True,
        production_change='console.warn capture accepts the pinned driver warn event type; no thresholds or migration waivers changed',
        recorder_layout_revision=2, recorder_not_executed_by_joint_tests=True,
        retained_incomplete_review='source_bound_reads_writers_v98_v102_review: Windows MAX_PATH while writing evidence; original partial directory retained',
        model_calls=0, cloud_database_access=False, production_admission=False, new70_started=False, objective_complete=False,
        retained_failed_receipts=['source_owner_profiles_v98_initial', 'profile_owner_runtime_v100_initial',
            'owned_writer_v101_initial', 'owned_writer_v101_all_actual_writes', 'source_bound_owner_v102_initial',
            'source_bound_owner_v102_child_drafts'],
        limitations=[
            'The 64 joint cases are focused capabilities and counterexamples, not a new full70 model run or full production regression.',
            'Actual fourteen owner definitions receive automatic read/write proposals; their original watch and lifecycle failures remain unresolved.',
            'The assembled diagnostic candidates are not imported by production or used to suppress static findings.',
            'Arbitrary external keys, reflective instances, fragments/transitions and unknown callback effects are not certified.',
            'The original historical source/model artifacts are immutable; auxiliary fixtures are diagnostic, not new model outputs.'
        ], pending=[
            'Close default async watch callbacks, transitive effects, native model/props and mounted/resize/disposal composition for actual components.',
            'Regenerate and verify complete artifact reentry, then connect the admitted repair and static checks consistently.',
            'Run complete matching-core production gates and whole frozen corpus, version-match Worker and start the next real full70 batch.'
        ])
    if core != binding() or any(hashed(ROOT / name) != digest for name, digest in evidence.items()):
        raise ValueError('review_inputs_changed')
    if any(hashed(ROOT / name) != digest for name, digest in read(DEST / 'before/input_sha256.json').items()):
        raise ValueError('historical_artifact_changed')
    write_once(out / 'summary.json', summary)
    expressions = [
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/source_bound_v102_review_closed/summary.json").read_bytes())\nrecord["joint_receipt"]',
        'record["actual_source_plans"]', 'record["native_controls"]',
        'record["historical_actual_model_results"]', 'record["limitations"]', 'record["pending"]'
    ]
    cells, scope = [], {}
    for index, code in enumerate(expressions, 1):
        tree = ast.parse(code)
        exec(compile(ast.Module(body=tree.body[:-1], type_ignores=[]), '<review>', 'exec'), scope)
        value = eval(compile(ast.Expression(tree.body[-1].value), '<review>', 'eval'), scope)
        cells.append(dict(cell_type='code', id='v102-source-bound-' + str(index), metadata={}, source=code,
            execution_count=index, outputs=[dict(output_type='execute_result', execution_count=index,
                metadata={}, data={'text/plain': repr(value)})]))
    write_once(out / 'review.ipynb', dict(nbformat=4, nbformat_minor=5,
        metadata={'execution': {'runner': 'local_python_ast_cells', 'executed_cells': len(cells)}}, cells=cells))
    seal(out)
    print(json.dumps(dict(status=summary['status'], tests=64, notebook_cells=len(cells), new70_started=False)), flush=True)


if __name__ == '__main__':
    main()
