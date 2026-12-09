"""Seal generic async detection/dispatch/repair evidence, not fresh generation."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'sequential_async_v44_production_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();tests=DEST/'sequential_async_v44_production';replay=DEST/'frontend_v44_remaining_three'
    receipt=read(tests/'result.json');summary=read(replay/'summary.json');rows=read(replay/'results.json')
    if not receipt['successful'] or receipt['tests_run']!=28:raise ValueError('matching_async_regression_required')
    for folder in (tests,replay):
        if read(folder/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_core_changed')
    if summary['records']!=3 or {r['sample_id'] for r in rows}!={'TaskManager','MonitoringDashboard','analytics_dashboard'}:
        raise ValueError('complete_remaining_three_required')
    if not summary['historical_evidence_unchanged'] or summary['model_calls']:raise ValueError('historical_invariant_failed')
    files={}
    for relative,sha in read(tests/'SHA256SUMS.json').items():
        p=tests/relative
        if hashed(p)!=sha:raise ValueError('test_capsule_changed')
        files[p.relative_to(ROOT).as_posix()]=sha
    for folder in (replay,):
        for p in folder.rglob('*'):
            if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    for name,sha in core.items():files[(SYSTEM/name).relative_to(ROOT).as_posix()]=sha
    recorder=Path(__file__).resolve();files[recorder.relative_to(ROOT).as_posix()]=hashed(recorder)
    metrics={r['sample_id']:{'dimensions':r['assessment']['dimensions'],'codes':r['codes'],
        'ui_restoration':r['assessment'].get('ui_restoration'),'ssim':r['assessment'].get('ssim'),
        'different_pixel_ratio':r['assessment'].get('different_pixel_ratio'),
        'accepted_artifact_passed':r['candidate_gate']['accepted_artifact_passed']} for r in rows}
    code=(replay/'analytics_dashboard/candidate.san').read_text(encoding='utf8')
    names=['initializeDashboard','loadChartData','loadInsights','loadActivities','manualRefresh','autoRefresh']
    if not all('async '+name in code for name in names):raise ValueError('actual_async_methods_not_landed')
    record={'status':'generic_sequential_async_control_flow_repaired_not_new70','objective_complete':False,
        'model_calls':0,'cloud_database_access':False,'historical_results_overwritten':False,'new70_started':False,
        'thresholds_and_model_budget_relaxed':False,'focused_tests':receipt,'remaining_three':summary,'per_sample':metrics,
        'actual_source_matched_methods':names,'current_full_regression_complete':False,'current_full68_complete':False,
        'repairs':['Detect lost sequential awaits as a distinct cause; restore each matching existing Target call in original order, preserving the complete prefix, catch/finally, return and rejection behavior.',
            'Detect exact matched zero-delay wrappers that dropped Source await Promise.all, then restore the existing Target caller control flow.',
            'Restore a Source-awaited timer before the matching Target continuation, including declared delay, early return, final return and thrown rejection.',
            'New diagnostics are explicitly dispatched by the real repair entry; a direct helper passing alone is not production reachability.',
            'An unsupported method cannot cancel another independent method proof; accessors, escaped resolution and changed bodies remain unsupported.',
            'Generation and repair share v14 async and scoped-style constraints; no component-name branch or whole-component compiler.'],
        'remaining_work':['Close remaining watcher, shared-record notification, dynamic-key and keyed-child failures.',
            'Complete current full regression and all 68 known artifacts, preserving 51 historical passes.',
            'Freeze final code, verify matching Worker, launch a new full70 real-model batch.'],
        'unknown_and_skip_not_retried':['localization_workspace','topology_editor'],
        'implementation_sha256':core,'evidence_sha256':files}
    write_once(out/'summary.json',record)
    for i,name in enumerate(files):write_bytes(out/'inputs'/(str(i).zfill(4)+Path(name).suffix),(ROOT/name).read_bytes())
    scope={};cells=[]
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/sequential_async_v44_production_review/summary.json").read_bytes())\nrecord["focused_tests"]',
        'record["actual_source_matched_methods"]','record["per_sample"]','record["repairs"]','record["remaining_work"]']
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'async-v44-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{
        'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'focused_tests':receipt['tests_run'],'new70_started':False}))


if __name__=='__main__':main()
