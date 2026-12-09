"""Seal a newly detected real generation defect, not just currently red metrics."""
import ast
import json
import sys
from pathlib import Path
from analyze_coverage import read, hashed, write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT, SYSTEM, write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'sequential_async_v44_staging_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();tests=DEST/'sequential_async_v44_closed'
    receipt=read(tests/'result.json')
    if not receipt['successful'] or receipt['tests_run']!=7 or read(tests/'protocol.json')['implementation_sha256']!=core:
        raise ValueError('matching_complete_async_tests_required')
    files={}
    for relative,sha in read(tests/'SHA256SUMS.json').items():
        p=tests/relative
        if hashed(p)!=sha:raise ValueError('test_capsule_changed')
        files[p.relative_to(ROOT).as_posix()]=sha
    sys.path.insert(0,str(SYSTEM/'tests'))
    from test_sequential_async_staging_v44 import propose
    from card_migration_system.adapters.legacy_checks import legacy_stage
    from card_migration_system.config import load_settings
    row=next(r for r in read(DEST/'before/corpus.json') if r['sample']['id']=='analytics_dashboard')
    source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']
    code_path=DEST/'full_known_corpus_gate_v38/analytics_dashboard/candidate.san'
    ssm_path=ROOT/row['folder']/'artifacts/ssm.json'
    source=source_path.read_text(encoding='utf8');code=code_path.read_text(encoding='utf8')
    proposed=propose(source,code)
    if [p['method'] for p in proposed['proofs']]!=['autoRefresh'] or proposed['proofs'][0]['wait_count']!=3:
        raise ValueError('real_sequential_caller_not_restored')
    settings=load_settings(project_root=SYSTEM,environ={});ssm=read(ssm_path)['ssm']
    before=legacy_stage(settings.repository_root,'validate',source=source,code=code,ssm=ssm)
    after=legacy_stage(settings.repository_root,'validate',source=source,code=proposed['code'],ssm=ssm)
    codes=lambda checked:sorted({e['code'] for e in checked['validation_errors']})
    for p in (source_path,code_path,ssm_path,Path(__file__).resolve()):files[p.relative_to(ROOT).as_posix()]=hashed(p)
    record={
        'status':'generic_sequential_await_repair_staged_not_production','production_admitted':False,
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'source_modified':False,'historical_results_overwritten':False,'thresholds_and_model_budget_relaxed':False,
        'tests':receipt,'proofs':proposed['proofs'],'before_codes':codes(before),'after_codes':codes(after),
        'detector_gap':'Existing static/initial-render checks did not detect this lost sequential wait; normal initial screenshots do not exercise the timed refresh branch.',
        'repairs':[
            'Distinguish sequential await calls from Promise.all concurrency; wrap each matching existing Target call at its original position.',
            'Remove only the complete matched zero-delay Promise wrapper and its synthetic final resolve, retaining actual Source prefix, catch/finally, return and rejection behavior.',
            'Also recognize an already-async caller that lost awaits, but reject changed order, effects, timer delays, duplicate resolution and shadowed native dependencies.',
            'Controlled real browser promises prove that the second operation waits for the first; rejection reaches catch and finally without starting the later operation.'
        ],
        'remaining_work':[
            'Integrate the new diagnostic, real repair dispatcher and independent revalidation after the currently frozen complete regression finishes.',
            'Complete root/shared-record mutation notification and remaining watcher/storage-error behavior without suppressing their failures.',
            'Freeze final code, verify complete regression and historical passes, then launch the next full70 real-model batch.'
        ],
        'implementation_sha256':core,'evidence_sha256':files,
    }
    write_once(out/'summary.json',record)
    write_bytes(out/'candidate.san',proposed['code'].encode())
    write_once(out/'before-static.json',before);write_once(out/'after-static.json',after)
    for i,name in enumerate(files):write_bytes(out/'inputs'/(str(i).zfill(4)+Path(name).suffix),(ROOT/name).read_bytes())
    scope={};cells=[]
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/sequential_async_v44_staging_review/summary.json").read_bytes())\nrecord["tests"]',
        'record["repairs"]','record["proofs"]','record["detector_gap"]','record["remaining_work"]',
    ]
    for i,source_cell in enumerate(sources,1):
        tree=ast.parse(source_cell)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'sequential-v44-'+str(i),'metadata':{},'source':source_cell,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{
        'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'tests':receipt['tests_run'],'wait_count':3,'new70_started':False}))


if __name__=='__main__':main()
