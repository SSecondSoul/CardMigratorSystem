"""Freeze a staged generic watcher repair and its honest remaining blockers."""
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
    out=DEST/'primitive_watch_v43_staging_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();tests=DEST/'primitive_watch_v43_validator_closed'
    receipt=read(tests/'result.json');protocol=read(tests/'protocol.json')
    if not receipt['successful'] or receipt['tests_run']!=7 or protocol['implementation_sha256']!=core:
        raise ValueError('matching_complete_staging_tests_required')
    prior=DEST/'singleton_key_v41_production_review'
    if read(prior/'summary.json')['implementation_sha256']!=core:
        raise ValueError('frozen_core_reference_changed')
    files={}
    for relative,sha in read(tests/'SHA256SUMS.json').items():
        p=tests/relative
        if hashed(p)!=sha:raise ValueError('test_capsule_changed')
        files[p.relative_to(ROOT).as_posix()]=sha
    sys.path.insert(0,str(SYSTEM/'tests'))
    from test_primitive_watch_registration_staging_v43 import propose
    from card_migration_system.adapters.legacy_checks import legacy_stage
    from card_migration_system.config import load_settings
    row=next(r for r in read(DEST/'before/corpus.json') if r['sample']['id']=='analytics_dashboard')
    source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']
    code_path=DEST/'full_known_corpus_gate_v38/analytics_dashboard/candidate.san'
    ssm_path=ROOT/row['folder']/'artifacts/ssm.json'
    source=source_path.read_text(encoding='utf8');code=code_path.read_text(encoding='utf8')
    proposed=propose(source,code)
    if not proposed['eligible'] or proposed['production_admission']:
        raise ValueError('staged_generic_plan_required')
    settings=load_settings(project_root=SYSTEM,environ={})
    checked=legacy_stage(settings.repository_root,'validate',source=source,code=proposed['code'],ssm=read(ssm_path)['ssm'])
    codes=sorted({e['code'] for e in checked['validation_errors']})
    if set(codes)!={'nested_state_mutation'}:
        raise ValueError('unexpected_fresh_static_result')
    for p in (source_path,code_path,ssm_path,prior/'summary.json',Path(__file__).resolve()):
        files[p.relative_to(ROOT).as_posix()]=hashed(p)
    record={
        'status':'generic_primitive_watch_registration_staged_not_production',
        'production_admitted':False,'objective_complete':False,'new70_started':False,
        'model_calls':0,'cloud_database_access':False,'source_modified':False,
        'historical_results_overwritten':False,'thresholds_and_model_budget_relaxed':False,
        'tests':receipt,'proofs':proposed['proofs'],'fresh_validation_codes':codes,
        'core_archive_reference':prior.relative_to(ROOT).as_posix(),
        'repairs':[
            'An ignored ordinary watch() method is removed only after the complete Source group, callback parameters/body, primitive writers and transitive effect bodies match.',
            'Register before startup, coalesce in enqueue FIFO order, read the latest value, preserve the previous successful value and suppress same-turn primitive bounce.',
            'Retain existing model business methods; cancel pending callbacks on disposal.',
            'Reject changed payloads, missing/changed options, unknown writes, receiver/store escapes, watched-state reentry, namespace shadowing, eval and runtime-instance discovery.'
        ],
        'remaining_work':[
            'This isolated rule is not yet connected to production normalization and validation ownership proofs.',
            'Shared-record/array notifications and deep-watch storage-error/render-abort behavior still require repair; no error-policy waiver was introduced.',
            'Complete current full regression and 68-artifact replay, preserve historical passes, then freeze the final candidate and launch a new real-model 70 batch.'
        ],
        'implementation_sha256':core,'evidence_sha256':files,
    }
    write_once(out/'summary.json',record)
    write_bytes(out/'candidate.san',proposed['code'].encode())
    write_once(out/'fresh-static.json',checked)
    for i,name in enumerate(files):
        write_bytes(out/'inputs'/(str(i).zfill(4)+Path(name).suffix),(ROOT/name).read_bytes())
    scope={};cells=[]
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/primitive_watch_v43_staging_review/summary.json").read_bytes())\nrecord["tests"]',
        'record["repairs"]','record["proofs"]','record["fresh_validation_codes"]','record["remaining_work"]',
    ]
    for i,source_cell in enumerate(sources,1):
        tree=ast.parse(source_cell)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'primitive-watch-v43-'+str(i),'metadata':{},'source':source_cell,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{
        'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'tests':receipt['tests_run'],'fresh_validation_codes':codes,'new70_started':False}))


if __name__=='__main__':main()
