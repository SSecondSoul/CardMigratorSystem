"""Freeze key-lifetime repair evidence without claiming fresh model results."""
import ast
import json
from pathlib import Path
from analyze_coverage import read, hashed, write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT, SYSTEM, write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'singleton_key_v41_production_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding()
    tests=DEST/'singleton_key_v41_production_closed'
    replay=DEST/'frontend_v41_remaining_three'
    receipt=read(tests/'result.json');summary=read(replay/'summary.json')
    rows=read(replay/'results.json')
    if not receipt['successful'] or receipt['tests_run']<25:
        raise ValueError('matching_key_regression_required')
    for folder in (tests,replay):
        if read(folder/'protocol.json')['implementation_sha256']!=core:
            raise ValueError('current_core_changed')
    if summary['records']!=3 or {r['sample_id'] for r in rows}!={'TaskManager','MonitoringDashboard','analytics_dashboard'}:
        raise ValueError('complete_remaining_three_required')
    if not summary['historical_evidence_unchanged'] or summary['model_calls']:
        raise ValueError('historical_invariant_failed')
    task=next(r for r in rows if r['sample_id']=='TaskManager')
    if 'invalid_component_prop_two_way_binding' in task['codes']:
        raise ValueError('actual_key_binding_not_repaired')
    if not {'nested_state_mutation','source_parent_watch_not_landed','source_parent_watch_exception_policy_unproven'}<=set(task['codes']):
        raise ValueError('unrelated_blockers_must_remain')
    files={}
    for relative,sha in read(tests/'SHA256SUMS.json').items():
        p=tests/relative
        if hashed(p)!=sha:raise ValueError('test_capsule_changed')
        files[p.relative_to(ROOT).as_posix()]=sha
    for p in replay.rglob('*'):
        if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    for name,sha in core.items():files[(SYSTEM/name).relative_to(ROOT).as_posix()]=sha
    recorder=Path(__file__).resolve();files[recorder.relative_to(ROOT).as_posix()]=hashed(recorder)
    record={
        'status':'single_stateful_child_key_lifetime_repaired_not_new70',
        'objective_complete':False,'new70_started':False,'model_calls':0,
        'cloud_database_access':False,'historical_results_overwritten':False,
        'thresholds_and_model_budget_relaxed':False,'focused_tests':receipt,
        'remaining_three':summary,
        'per_sample':{r['sample_id']:{'dimensions':r['assessment']['dimensions'],
            'codes':r['codes'],'accepted_artifact_passed':r['candidate_gate']['accepted_artifact_passed']}
            for r in rows},
        'repairs':[
            'Match one Source-owned registered keyed child and preserve existing model-generated business methods.',
            'Emit a private one-element San keyed loop: distinct typed keys recreate the child; same-key prop updates and same-turn key bounce retain local state.',
            'Only prepare/project a compiler artifact after complete Source ownership and regenerated script/template comparison; changed helpers and leaked bindings remain visible.',
            'Semantic analysis unwraps proved compiler artifacts and final emission restores them, preserving directives, existing computed whitespace and byte-stable repeated normalization.'
        ],
        'scope_limits':[
            'No multi-row keyed-list reconciliation or arbitrary public API equivalence is claimed.',
            'NaN key render epochs remain unsupported and explicitly reported by the emitted helper.',
            'Watch/storage-exception and shared-record mutation failures are not waived by the key fix.'
        ],
        'remaining_work':[
            'Close the remaining source watcher, shared-record notification and storage-error scheduling families.',
            'Run current complete regression and all 68 known artifacts while preserving all 51 historical passes.',
            'Freeze the final implementation, verify a matching Worker and launch the next full 70 real-model batch.'
        ],
        'current_full_regression_complete':False,'current_full68_complete':False,
        'unknown_and_skip_not_retried':['localization_workspace','topology_editor'],
        'implementation_sha256':core,'evidence_sha256':files,
    }
    write_once(out/'summary.json',record)
    for i,name in enumerate(files):
        write_bytes(out/'inputs'/(str(i).zfill(4)+Path(name).suffix),(ROOT/name).read_bytes())
    scope={};cells=[]
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/singleton_key_v41_production_review/summary.json").read_bytes())\nrecord["focused_tests"]',
        'record["repairs"]','record["per_sample"]','record["scope_limits"]','record["remaining_work"]',
    ]
    for i,source in enumerate(sources,1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'key-v41-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{
        'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):
        raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'focused_tests':receipt['tests_run'],'new70_started':False}))


if __name__=='__main__':main()
