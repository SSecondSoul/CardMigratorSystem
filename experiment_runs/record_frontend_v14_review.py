"""Seal production dispatch evidence without presenting a family fix as full success."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    output=DEST/'frontend_v14_production_review_01'
    if output.exists():raise ValueError('immutable_evidence_exists')
    core=binding()
    tests=DEST/'frontend_v14_inline_event_production'
    receipt=read(tests/'result.json')
    if not receipt['successful'] or receipt['tests_run']!=31:raise ValueError('production_dispatch_tests_required')
    if read(tests/'protocol.json')['implementation_sha256']!=core:raise ValueError('test_core_changed')
    files={}
    for rel,sha in read(tests/'SHA256SUMS.json').items():
        if hashed(tests/rel)!=sha:raise ValueError('test_capsule_changed')
        files[(tests/rel).relative_to(ROOT).as_posix()]=sha
    replay=DEST/'frontend_v14_remaining_three'
    if read(replay/'protocol.json')['implementation_sha256']!=core:raise ValueError('replay_core_changed')
    summary=read(replay/'summary.json')
    if summary['records']!=3 or not summary['historical_evidence_unchanged']:raise ValueError('complete_remaining_three_required')
    results=read(replay/'results.json')
    row=next(r for r in results if r['sample_id']=='TaskManager')
    removed={'source_child_factory_not_landed','source_child_watch_not_landed',
             'invalid_san_init_data_store_access','invalid_san_multi_argument_fire','vue_props_option'}
    if removed.intersection(row['codes']):raise ValueError('child_failures_not_closed')
    if row['assessment']['passed'] or 'source_parent_watch_not_landed' not in row['codes']:
        raise ValueError('remaining_real_failures_must_be_retained')
    for path in replay.rglob('*'):
        if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for rel,sha in core.items():files[(SYSTEM/rel).relative_to(ROOT).as_posix()]=sha
    recorder=Path(__file__).resolve()
    files[recorder.relative_to(ROOT).as_posix()]=hashed(recorder)
    record={'status':'production_frontend_families_integrated_remaining_complex_failures_retained',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'thresholds_relaxed':False,'historical_results_overwritten':False,
        'production_test_receipt':receipt,'current_remaining_three_replay':summary,
        'closed_task_child_codes':sorted(removed),
        'remaining_codes':{r['sample_id']:r['codes'] for r in results},
        'previous_complete_baseline':{'phase':'full_known_corpus_gate_v12','records':68,
            'passed':65,'prior_passes_preserved':51,'tests':253,
            'current_version_full_regression':False},
        'scope':'source-owned array prop metadata; redundant native model handlers; exact prop factory startup; native child emit payload and receiver unpacking',
        'remaining_work':['Repair remaining real generated event, lifecycle, collection and binding defects.',
                          'Run current-version full historical replay and full regression before new70.',
                          'Freeze final runtime, match Worker and launch new real-model 70 batch.'],
        'implementation_sha256':core,'source_sha256':files,
        'archive_paths':{name:'inputs/'+str(i).zfill(4)+Path(name).suffix for i,name in enumerate(files)}}
    write_once(output/'summary.json',record)
    for name in files:write_bytes(output/record['archive_paths'][name],(ROOT/name).read_bytes())
    scope={};cells=[]
    for i,source in enumerate([
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/frontend_v14_production_review_01/summary.json").read_bytes())\n'
        'record["production_test_receipt"]',
        'record["closed_task_child_codes"]',
        'record["remaining_codes"]',
        'record["remaining_work"]'],1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'frontend-v14-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(output/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(output)
    print(json.dumps({k:record[k] for k in ('status','new70_started')}))


if __name__=='__main__':main()
