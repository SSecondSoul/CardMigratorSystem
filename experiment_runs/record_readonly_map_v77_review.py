"""Auditable production map repair, old red receipts and remaining obligations."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'readonly_map_v77_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();files={}
    focused=read(DEST/'readonly_map_production_v77_initial/result.json')
    replay=read(DEST/'frontend_v77_remaining_three/summary.json')
    geometry=read(DEST/'readonly_map_v77_actual_geometry/summary.json')
    capability=read(DEST/'committed_dependency_group_v78_initial/result.json')
    expectations=read(DEST/'owned_watch_expectations_v70_closed/result.json')
    if not focused['successful'] or focused['tests_run']!=21:raise ValueError('production_tests_required')
    if replay['records']!=3 or not replay['historical_evidence_unchanged']:raise ValueError('complete_three_replay_required')
    if geometry['results']['before']['all_polygon_points_equal'] or not geometry['results']['after']['all_polygon_points_equal']:
        raise ValueError('actual_geometry_controls_required')
    if not capability['successful'] or capability['tests_run']!=2:raise ValueError('committed_subscription_capability_required')
    if not expectations['successful'] or expectations['tests_run']!=50:raise ValueError('corrected_old_expectations_required')
    for name in ('readonly_map_production_v77_initial','frontend_v77_remaining_three','readonly_map_v77_actual_geometry'):
        if read(DEST/name/'protocol.json')['implementation_sha256']!=core:raise ValueError('matching_core_required')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if manifest['external_source_required_at_runtime'] or len(manifest['files'])!=126:raise ValueError('standalone_engine_required')
    if any(hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):raise ValueError('engine_manifest_mismatch')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('historical_inputs_changed')
    phases=['readonly_map_omission_v76_initial','readonly_map_omission_v76_require_closed',
        'readonly_map_omission_v76_browser_actions_closed','readonly_map_omission_v76_dependency_closed',
        'readonly_map_production_v77_initial','frontend_v77_remaining_three','readonly_map_v77_actual_geometry',
        'owned_record_notices_v71_source_shape_closed','failed_array_publication_v75_source_phase_closed',
        'committed_dependency_group_v78_initial','owned_watch_expectations_v70_closed']
    for phase in phases:
        for path in (DEST/phase).rglob('*'):
            if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for name in ['migration_system/engine/MANIFEST.json',
        'migration_system/engine/migration_pipeline/stages/repair.py',
        'migration_system/engine/migration_pipeline/utils/source_existing_computed_semantics.cjs',
        'migration_system/tests/test_readonly_map_omission_v76.py','migration_system/tests/test_readonly_map_production_v77.py',
        'experiment_runs/probe_readonly_map_v77.py','experiment_runs/record_readonly_map_v77_review.py',
        'experiment_runs/v76_readonly_map_omission_stage.cjs',
        'experiment_runs/v78_committed_dependency_group_stage.mjs',
        'migration_system/tests/test_committed_dependency_group_v78.py',
        'experiment_runs/generation_repairs_v7_20261201/full_known_corpus_gate_v68/summary.json',
        'experiment_runs/generation_repairs_v7_20261201/composed_tests_v68/result.json',
        'experiment_runs/generation_repairs_v7_20261201/composed_tests_v68/test.log']:
        files[name]=hashed(ROOT/name)
    record={'status':'production_readonly_map_omission_focused_verified_full_gates_pending',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'production_focused':focused,'three_sample_replay':replay,'aligned_actual_geometry':geometry['results'],
        'committed_dependency_capability_not_production':capability,'corrected_watch_expectations':expectations,
        'historical_full68':read(DEST/'full_known_corpus_gate_v68/summary.json'),
        'retained_full631_red':read(DEST/'composed_tests_v68/result.json'),
        'changes':[
            'Generic paired-owner readonly getter detection for exactly one omitted map(callback); the entire remaining getter must match Source.',
            'Closed Source helper and computed-dependency graph; legacy explicit dependency arguments are substituted by binding, then the entire helper body is compared. Public helpers and existing calls are not rewritten.',
            'The real validator emits a diagnostic and the real repair dispatcher applies the same Source-bound rule even without an invalid helper call diagnostic.',
            'Marked helperless getters are also rechecked for drift; markers do not authorize overwriting divergent bodies.',
            'Unrelated unshadowed native Blob/Notification actions no longer suppress the readonly analysis. Allocations inside the selected getter graph are still rejected.',
        ],
        'limits':[
            'Actual polygon coordinates match after repair, but the aligned seed/epoch browser is a staging input-control probe, not a production quality pass.',
            'All raw DOM differences remain. Different elapsed clock observations can increase raw TED between independent before/after runs; no monotonic TED improvement is claimed.',
            'Three complete replay records still have zero whole-component passes: TaskManager/MonitoringDashboard deep-watch and shared-record gaps remain, Analytics has uncontrolled-input structural failure.',
            'The old full631 run had four obsolete watch assertions; corrected expectation modules passed 50 tests. Neither old red nor focused green is a current full-suite pass.',
            'A new array created during a failed render must not add an iteration subscription until a later successful render. The old v75 counterexample remains red; v78 fixes two explicit typed-dependency capability scenarios, not automatic Source derivation or production admission.',
            'Current composed_tests_v77 and full_known_corpus_gate_v77 were started; their final results must be read separately and cannot be inferred from this review.',
        ],
        'remaining_work':['Complete automatic Source-owned typed committed dependency derivation, shared mutation emission and lifecycle/scheduler composition.',
            'Resolve random/time comparison inputs without hiding raw defects.',
            'Complete current full regression and known-corpus replay, freeze matching final Worker, then launch the next full70 real-model batch.'],
        'implementation_sha256':core,'evidence_sha256':files,
        'archive_index':{str(i).zfill(4)+Path(name).suffix:name for i,name in enumerate(files)}}
    write_once(out/'summary.json',record)
    for archived,name in record['archive_index'].items():write_bytes(out/'inputs'/archived,(ROOT/name).read_bytes())
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/readonly_map_v77_review/summary.json").read_bytes())\nrecord["production_focused"]',
        'record["aligned_actual_geometry"]','record["changes"]','record["three_sample_replay"]',
        'record["retained_full631_red"],record["corrected_watch_expectations"]',
        'record["committed_dependency_capability_not_production"]','record["limits"]','record["remaining_work"]']
    cells=[];scope={}
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'readonly-v77-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'production_tests':21,'capability_tests':2,'notebook_cells':len(cells),'new70_started':False}))


if __name__=='__main__':main()
