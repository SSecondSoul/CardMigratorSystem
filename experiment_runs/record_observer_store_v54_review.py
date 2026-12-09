"""Seal current offline observer/store evidence, including retained red cases."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'observer_store_v54_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();tests=DEST/'observer_store_v54_closed';replay=DEST/'frontend_v54_remaining_three'
    receipt=read(tests/'result.json');summary=read(replay/'summary.json');rows=read(replay/'results.json')
    if not receipt['successful'] or receipt['tests_run']!=54:raise ValueError('matching_54_tests_required')
    for folder in (tests,replay):
        if read(folder/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_core_changed')
    if summary['records']!=3 or summary['model_calls'] or not summary['historical_evidence_unchanged']:
        raise ValueError('fresh_remaining_three_required')
    if {r['sample_id'] for r in rows}!={'TaskManager','MonitoringDashboard','analytics_dashboard'}:
        raise ValueError('incomplete_owner_coverage')
    analytic=next(r for r in rows if r['sample_id']=='analytics_dashboard')
    if analytic['codes']!=['watch_registration_not_in_lifecycle']:raise ValueError('actual_store_diagnostics_not_closed')
    checked=read(replay/'analytics_dashboard/static.json')
    proofs=[r for r in checked['source_method_contracts'] if r.get('family')=='source_internal_unobserved_store']
    if {(r['field'],r['name']) for r in proofs}!={('dataCache','loadChartData'),('dataCache','manualRefresh'),
        ('dataCache','autoRefresh'),('eventHistory','addEventToHistory')}:raise ValueError('actual_owner_proofs_missing')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if manifest.get('external_source_required_at_runtime') is not False:raise ValueError('standalone_engine_required')
    if any(hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):
        raise ValueError('engine_manifest_mismatch')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):
        raise ValueError('historical_evidence_changed')
    files={}
    for name,sha in read(tests/'SHA256SUMS.json').items():
        p=tests/name
        if hashed(p)!=sha:raise ValueError('test_capsule_changed')
        files[p.relative_to(ROOT).as_posix()]=sha
    for p in replay.rglob('*'):
        if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    for name,sha in core.items():files[(SYSTEM/name).relative_to(ROOT).as_posix()]=sha
    for p in (Path(__file__).resolve(),DEST/'before/input_sha256.json',SYSTEM/'DEVELOPMENT_20261116.md'):
        files[p.relative_to(ROOT).as_posix()]=hashed(p)
    red=[]
    for name in ['deferred_render_v49_owner_red','internal_store_v52_template_red','internal_store_v50_production','internal_store_tree_v54_red','native_primitive_render_v53_capability']:
        folder=DEST/name
        red.append({'phase':name,**read(folder/'result.json')})
        for p in folder.rglob('*'):
            if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    primitive=DEST/'native_primitive_render_v53_closed'
    primitive_receipt=read(primitive/'result.json')
    if not primitive_receipt['successful'] or primitive_receipt['tests_run']!=2 or read(primitive/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_native_primitive_controls_required')
    for p in primitive.rglob('*'):
        if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    record={
        'status':'internal_store_validation_repaired_owner_render_rule_still_staged',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'historical_results_overwritten':False,'thresholds_and_model_budget_relaxed':False,
        'current_full_regression_complete':False,'current_full68_complete':False,
        'focused_tests':receipt,'native_primitive_staged_tests':primitive_receipt,'remaining_three':summary,'engine_file_count':len(manifest['files']),
        'per_sample':{r['sample_id']:{'codes':r['codes'],'dimensions':r['assessment']['dimensions'],
            'accepted_artifact_passed':r['candidate_gate']['accepted_artifact_passed']} for r in rows},
        'production_repair':[
            'Fresh Source and Target ASTs prove the exact exported-parent method and its byte offset/hash.',
            'Only ordinary internal cache/history stores without direct, transitive computed/template or watch consumers qualify.',
            'Root escapes, deeper alias mutations, extra Target consumers, native tampering and template instance reflection remain strict.',
            'Inline children reading the parent through Source instance APIs or template context are not unobserved stores; unrelated same-named child-local state remains independent.',
            'External modules and opaque framework instance discovery require independent observation proof; no exemption is inferred.',
            'No generated business code changes; independent method, watch, compile, structure and visual gates remain enabled.',
        ],
        'staged_not_production':[
            'Native primitive watch registration must precede the render observer. The pinned Vue browser failure case advances the watched value even when the callback error aborts rendering, so same-value recovery must not invoke it again.',
            'Deferred change publication now releases only newly requested owner render jobs, not parked parent jobs after a child-only update.',
            'An unused parent field does not release parked rendering when complete render dependencies are explicitly supplied; automatic dependency proof remains required.',
            'The generic condition grammar parses every actual remaining parent/inline template: 19 owners and 15 conditions; this alone is not full Source equivalence or production integration.',
        ],
        'retained_red_receipts':red,'actual_internal_store_proofs':proofs,
        'remaining_work':[
            'Complete Source-owned watcher scheduling/error-publication and shared record/array notification repairs.',
            'Run current full relevant tests and all 68 known artifacts, preserving all 51 historical passes.',
            'Freeze final implementation, verify matching Worker, and launch the next full70 real-model batch.',
        ],
        'unknown_and_skip_not_retried':['localization_workspace','topology_editor'],
        'implementation_sha256':core,'evidence_sha256':files,
    }
    write_once(out/'summary.json',record)
    for i,name in enumerate(files):write_bytes(out/'inputs'/(str(i).zfill(4)+Path(name).suffix),(ROOT/name).read_bytes())
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/observer_store_v54_review/summary.json").read_bytes())\nrecord["focused_tests"]',
        'record["per_sample"]','record["production_repair"]','record["staged_not_production"]',
        'record["retained_red_receipts"]','record["native_primitive_staged_tests"]','record["remaining_work"]',
    ]
    scope={};cells=[]
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'observer-v54-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{
        'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'focused_tests':receipt['tests_run'],'new70_started':False}))


if __name__=='__main__':main()
