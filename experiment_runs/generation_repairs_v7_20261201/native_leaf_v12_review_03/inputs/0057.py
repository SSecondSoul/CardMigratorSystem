"""Archive native notification evidence without treating UI snapshots as identity proof."""
import ast
import json
from pathlib import Path

from analyze_coverage import read, hashed, write_once
from run_experiment import ROOT, SYSTEM, write_once as write_bytes
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from verify_heartbeat_recovery_v1 import seal


def main():
    output=DEST/'native_leaf_v12_review_03'
    if output.exists():raise ValueError('immutable_evidence_exists')
    core=binding()
    phases=[]
    archived={}
    for phase,expected in [('native_leaf_v12_production_closure',28),
                           ('form_props_v12_source_boundary_recheck',11),
                           ('redundant_models_v12_reference_guard_after',7),
                           ('child_factory_v13_exact_startup_and_boundaries',5)]:
        folder=DEST/phase
        protocol=read(folder/'protocol.json')
        receipt=read(folder/'result.json')
        if not receipt['successful'] or receipt['tests_run']!=expected:
            raise ValueError('green_complete_test_receipt_required')
        if protocol['implementation_sha256']!=core:
            raise ValueError('core_binding_mismatch')
        for rel,sha in read(folder/'SHA256SUMS.json').items():
            if hashed(folder/rel)!=sha:raise ValueError('test_capsule_changed')
            archived[(folder/rel).relative_to(ROOT).as_posix()]=sha
        for name,sha in protocol['test_sha256'].items():
            if hashed(folder/'tests'/(name+'.py'))!=sha:raise ValueError('test_snapshot_changed')
        for name,sha in protocol.get('extra_source_sha256',{}).items():
            if hashed(folder/'extra-sources'/name)!=sha:raise ValueError('extra_snapshot_changed')
        phases.append({'phase':phase,'receipt':receipt,'protocol_sha256':hashed(folder/'protocol.json')})
    replay=DEST/'native_leaf_v12_frozen_browser'
    replay_summary=read(replay/'summary.json')
    if (replay_summary['records'],replay_summary['configured_checks_passed'],
        replay_summary['accepted_artifacts_passed'])!=(2,2,2):
        raise ValueError('two_frozen_browser_passes_required')
    if read(replay/'protocol.json')['implementation_sha256']!=core:
        raise ValueError('replay_core_binding_mismatch')
    for p in replay.rglob('*'):
        if p.is_file():archived[p.relative_to(ROOT).as_posix()]=hashed(p)
    # Public declarations and implementation jointly establish notification-only
    # behavior. The browser tests separately check physical root/record identity.
    for name in ('engine/node_modules/san/types/index.d.ts',
                 'engine/node_modules/san/src/runtime/data.js',
                 'engine/node_modules/san/src/runtime/data-change-type.js',
                 'engine/migration_pipeline/utils/source_live_array_method_semantics.cjs'):
        p=SYSTEM/name
        archived[p.relative_to(ROOT).as_posix()]=hashed(p)
    recorder=Path(__file__).resolve()
    archived[recorder.relative_to(ROOT).as_posix()]=hashed(recorder)
    record={
        'status':'native_leaf_identity_verified_frontend_proposals_not_admitted',
        'objective_complete':False,'new70_started':False,'model_calls':0,
        'cloud_database_access':False,'historical_results_overwritten':False,
        'thresholds_relaxed':False,'implementation_sha256':core,
        'verification_phases':phases,'test_runs':sum(x['receipt']['tests_run'] for x in phases),
        'production_browser_replay':replay_summary,
        'production_fix':'Exact source record write followed by public San Data.fire SET; no immutable deep set.',
        'v11_limitation':'Passing UI snapshots did not establish physical array/record identity; deep data.set clones paths. Retained historical receipts are not identity evidence.',
        'identity_evidence':'Negative old deep-set probe plus positive public-fire/manual-accessor probes and production dispatch checks.',
        'staged_only':['array-form source prop metadata mapped to native any',
                       'source-absent redundant native model callbacks with reference guards',
                       'exact source child prop factory moved out of initData then existing watcher repair composed'],
        'frontend_production_admission':False,
        'stage_receipt_scope':'Archived snapshots only; later development edits do not inherit these receipts.',
        'remaining_work':['Finish matching full v12 replay and regression receipts.',
                          'Integrate verified frontend proposals and test real production dispatch.',
                          'Complete remaining generated-code families, freeze runtime and start next real-model 70 batch.'],
        'prior_capture_attempt':'native_leaf_v12_review_01: incomplete, Windows path length error; not verification evidence',
        'source_sha256':archived,
        'archive_paths':{name:'inputs/'+str(i).zfill(4)+Path(name).suffix for i,name in enumerate(archived)}}
    write_once(output/'summary.json',record)
    for name in archived:write_bytes(output/record['archive_paths'][name],(ROOT/name).read_bytes())
    scope={}
    cells=[]
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/native_leaf_v12_review_03/summary.json").read_bytes())\n'
        '{k:record[k] for k in ("status","test_runs","frontend_production_admission","new70_started")}',
        '{k:record[k] for k in ("production_fix","v11_limitation","identity_evidence")}',
        'record["production_browser_replay"]',
        'record["remaining_work"]']
    for i,source in enumerate(sources,1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'native-leaf-v12-'+str(i),'metadata':{},
            'source':source,'execution_count':i,'outputs':[{'output_type':'execute_result',
            'execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(output/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/name)!=sha for name,sha in archived.items()):
        raise ValueError('evidence_changed_during_capture')
    seal(output)
    print(json.dumps({k:record[k] for k in ('status','test_runs','new70_started')}))


if __name__=='__main__':main()
