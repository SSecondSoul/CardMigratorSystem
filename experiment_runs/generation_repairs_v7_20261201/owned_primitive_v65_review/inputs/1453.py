"""Seal production watcher evidence and retain the incomparable raw DOM result."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'owned_primitive_v65_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();tests=DEST/'owned_primitive_v65_production_closed';replay=DEST/'frontend_v65_closed_remaining_three'
    receipt=read(tests/'result.json');summary=read(replay/'summary.json');rows=read(replay/'results.json')
    if not receipt['successful'] or receipt['tests_run']!=36:raise ValueError('current_36_controls_required')
    for folder in (tests,replay,DEST/'source_environment_v65_probe'):
        if read(folder/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_core_changed')
    if summary['records']!=3 or not summary['historical_evidence_unchanged']:raise ValueError('remaining_three_required')
    analytic=next(r for r in rows if r['sample_id']=='analytics_dashboard')
    if analytic['codes'] or analytic['assessment']['dimensions']['static']!='pass':raise ValueError('static_closure_missing')
    if analytic['assessment']['passed']:raise ValueError('uncontrolled_dom_must_not_be_waived')
    static=read(replay/'analytics_dashboard/static.json')
    stores=[p for p in static['source_method_contracts'] if p.get('family')=='source_internal_unobserved_store']
    if {(p['field'],p['name']) for p in stores}!={('dataCache','loadChartData'),('dataCache','manualRefresh'),
        ('dataCache','autoRefresh'),('eventHistory','addEventToHistory')}:raise ValueError('fresh_store_rebinding_missing')
    if not all(p['owned_runtime_projection_proven'] for p in stores):raise ValueError('whole_artifact_projection_required')
    environment=read(DEST/'source_environment_v65_probe/summary.json')
    if environment['source_self_raw_dom']['distance']<=0 or environment['runs'][-1]['source_target_raw_dom']['distance']!=0:
        raise ValueError('source_self_and_controlled_fixture_required')
    if environment['production_environment_changed'] or environment['original_failure_relabelled_as_pass']:
        raise ValueError('production_comparison_must_remain_strict')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if manifest.get('external_source_required_at_runtime') is not False or any(
        hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):
        raise ValueError('standalone_engine_manifest_mismatch')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):
        raise ValueError('historical_inputs_changed')
    folders=[tests,replay,DEST/'source_environment_v65_probe',DEST/'full_known_corpus_gate_v62',
        DEST/'composed_tests_v62',DEST/'primitive_owner_scope_v63_initial',DEST/'primitive_owner_scope_v63_closed',
        DEST/'owned_primitive_v64_initial',DEST/'owned_primitive_v64_set_closed',DEST/'owned_primitive_v64_native_closed',
        DEST/'owned_primitive_v64_guard_closed',DEST/'owned_primitive_v65_production_initial']
    files={}
    for folder in folders:
        for p in folder.rglob('*'):
            if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    for name,sha in core.items():files[(SYSTEM/name).relative_to(ROOT).as_posix()]=sha
    for p in (Path(__file__).resolve(),DEST/'before/input_sha256.json'):
        files[p.relative_to(ROOT).as_posix()]=hashed(p)
    record={
        'status':'native_primitive_watcher_production_static_closure_verified',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'thresholds_or_model_budget_relaxed':False,'historical_results_overwritten':False,
        'focused_tests':receipt,'engine_files':len(manifest['files']),
        'production_changes':[
            'One Source-matched ignored primitive watcher group is relocated to real native registration; callbacks and business writer bodies remain unchanged.',
            'Boolean/string domains, ordinary JSON state, closed callbacks/captures, actual registered owners, exact Source/Target render roots and total primitive committed conditions are required.',
            'Native registration precedes the observer; enqueue FIFO, latest value, value advancement before callback errors, render-abort recovery and disposal are tested.',
            'Only proved relevant SET records are retained/coalesced. Native array checkbox models, typed splice streams, child observers, unknown lifecycle effects and native tampering require other proofs.',
            'No data-store API override, public-instance proxy, Vue runtime, new component export/loading path, Source-to-San whole-component compiler or extra user input is introduced.',
            'Fresh whole-artifact regeneration is required before inspecting a projection. Independent internal-store proofs are rebound to actual method body hashes, byte offsets and artifact digest.',
            'Copied modules live inside the standalone engine; generated SFCs still require only San.',
        ],
        'current_remaining_three':{r['sample_id']:{'codes':r['codes'],'dimensions':r['assessment']['dimensions'],
            'accepted_artifact_passed':r['candidate_gate']['accepted_artifact_passed']} for r in rows},
        'actual_fresh_store_proofs':stores,'environment_control':environment,
        'environment_interpretation':[
            'The identical unchanged Vue Source produces differing activity text/timestamps across independent pages; these differences are not attributable solely to migration.',
            'With harness-only equal Date/Math inputs, this candidate and Source have raw DOM distance zero. This is a controlled fixture, not a production quality pass or elapsed-clock equivalence proof.',
            'The real uncontrolled structure failure and all raw observations remain recorded. No text/timestamp filtering, threshold relaxation or production clock change is applied.',
        ],
        'historical_v62_full68':read(DEST/'full_known_corpus_gate_v62/summary.json'),
        'historical_v62_full_tests':read(DEST/'composed_tests_v62/result.json'),
        'v62_full_test_failures':'Two obsolete v14 policy assertions; fixed and rerun in primitive_owner_scope_v63_closed. The original failing full receipt remains unchanged, not relabelled green.',
        'current_full_regression_complete':False,'current_full68_complete':False,
        'running_current_full68_phase':'full_known_corpus_gate_v65',
        'remaining_work':[
            'Complete deep/shared-record watcher observation and identity-preserving parent/child notification for TaskManager and MonitoringDashboard.',
            'Separate uncontrolled Source input variation from genuine generated defects without masking raw differences; production controlled-input support remains unimplemented.',
            'Finish known inline style/literal prop issues and matching full regressions, preserving all 51 historical passes.',
            'Freeze final implementation and matching Worker, then launch the next full70 real-model batch.',
        ],
        'implementation_sha256':core,'evidence_sha256':files,
    }
    write_once(out/'summary.json',record)
    for i,name in enumerate(files):write_bytes(out/'inputs'/(str(i).zfill(4)+Path(name).suffix),(ROOT/name).read_bytes())
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/owned_primitive_v65_review/summary.json").read_bytes())\nrecord["focused_tests"]',
        'record["production_changes"]','record["current_remaining_three"]','record["actual_fresh_store_proofs"]',
        'record["environment_control"]','record["environment_interpretation"]','record["remaining_work"]',
    ]
    scope={};cells=[]
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'owned-watch-v65-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{
        'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'focused_tests':36,'static_passed_actual':True,'new70_started':False}))


if __name__=='__main__':main()
