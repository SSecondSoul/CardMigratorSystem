"""Seal scope/class production evidence without claiming a new model run."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'scope_class_v34_production_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();tests=DEST/'scoped_css_v34_composed_closed';replay=DEST/'frontend_v34_composed_remaining_three'
    receipt=read(tests/'result.json');summary=read(replay/'summary.json');rows=read(replay/'results.json')
    if not receipt['successful'] or not receipt['implementation_unchanged']:raise ValueError('green_composed_tests_required')
    for folder in (tests,replay):
        if read(folder/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_matching_core_required')
    if summary['records']!=3 or {r['sample_id'] for r in rows}!={'TaskManager','MonitoringDashboard','analytics_dashboard'}:
        raise ValueError('remaining_three_incomplete')
    if not summary['historical_evidence_unchanged'] or summary['model_calls']:raise ValueError('historical_invariant_failed')
    files={}
    for relative,sha in read(tests/'SHA256SUMS.json').items():
        path=tests/relative
        if hashed(path)!=sha:raise ValueError('regression_capsule_changed')
        files[path.relative_to(ROOT).as_posix()]=sha
    for name,sha in core.items():files[(SYSTEM/name).relative_to(ROOT).as_posix()]=sha
    for folder in (replay,DEST/'scoped_css_v34_frozen_three',DEST/'async_aggregate_v35_controlled_promises'):
        for path in folder.rglob('*'):
            if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for phase,name in (('progress_10','progress.json'),('full_known_corpus_gate_v30','summary.json'),('composed_tests_v30','result.json')):
        path=DEST/phase/name;files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for name in ('test_scoped_css_ownership_staging_v34','test_finite_class_whitespace_staging_v33'):
        path=SYSTEM/'tests'/(name+'.py');files[path.relative_to(ROOT).as_posix()]=hashed(path)
    recorder=Path(__file__).resolve();files[recorder.relative_to(ROOT).as_posix()]=hashed(recorder)
    metrics={}
    for row in rows:
        name=row['sample_id'];raw=read(replay/name/'browser.json')
        metrics[name]={'dimensions':row['assessment']['dimensions'],'codes':row['codes'],
            'image':{k:raw['image'][k] for k in ('ssim','different_pixel_ratio')},
            'accepted_artifact_passed':row['candidate_gate']['accepted_artifact_passed']}
    record={'status':'generic_scope_and_class_repairs_verified_not_new70','objective_complete':False,
        'model_calls':0,'cloud_database_access':False,'new70_started':False,'historical_results_overwritten':False,
        'current_focused_tests':receipt,'remaining_three_replay':summary,'per_sample':metrics,
        'current_full_regression_complete':False,'current_full68_complete':False,
        'previous_complete_checkpoint':{'phase':'progress_10','tests':377,'known_artifacts':68,'passed':65,'old51_preserved':51,
            'same_as_current_runtime':False},
        'generic_repairs':['Physical finite Source-ordered conditional class strings; exact tokens/conditions/owner, no DOM whitespace waiver.',
            'Physical scoped CSS and Source-owned native/registered-child-root attributes only after complete ordered CSS equivalence.',
            'Fresh complete scope/CSS proof before projecting compiler-only attributes from template AST; wrong CSS/owner/foreign markers invalidate proof.',
            'Unwrap only verified compiler scope before source-bound semantic analysis; compile scope once after composed repairs. Reentry is idempotent.',
            'No source edits, metric threshold changes, new model calls, database changes or historical report replacement.'],
        'newly_diagnosed_remaining_failure':{'family':'lost_async_aggregate_wait','sample':'analytics_dashboard',
            'actual_defect':'Source awaits all loaders; Target zero-delay wrapper starts them but finalizes loading without waiting.',
            'staged_tests':read(DEST/'async_aggregate_v35_controlled_promises/result.json'),
            'production_admission':False,'helper_error_equivalence_claimed':False},
        'remaining_work':['Admit tested generic async-aggregate repair and detection through the real production pipeline.',
            'Close remaining observer, live shared-record/child notification, dynamic-key and keyed-child contracts without blanket waivers.',
            'Run complete current regression and full known corpus, freeze a matching Worker, then start a new full70 real-model batch.'],
        'unknown_and_skip_not_retried':['localization_workspace','topology_editor'],
        'implementation_sha256':core,'evidence_sha256':files}
    write_once(out/'summary.json',record)
    for i,name in enumerate(files):write_bytes(out/'inputs'/(str(i).zfill(4)+Path(name).suffix),(ROOT/name).read_bytes())
    scope={};cells=[]
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/scope_class_v34_production_review/summary.json").read_bytes())\nrecord["current_focused_tests"]',
        'record["per_sample"]','record["generic_repairs"]','record["newly_diagnosed_remaining_failure"]','record["remaining_work"]']
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'scope-class-v34-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{
        'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'focused_tests':receipt['tests_run'],'new70_started':False}))


if __name__=='__main__':main()
