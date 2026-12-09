"""Seal verified production-family checks separately from unadmitted proposals."""
import ast
import json
from pathlib import Path
from analyze_coverage import read, hashed, write_once
from run_experiment import ROOT, SYSTEM, write_once as write_bytes
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from verify_heartbeat_recovery_v1 import seal


def main():
    output=DEST/'watch_v10_array_v11_review_01'
    if output.exists():raise ValueError('immutable_evidence_exists')
    core=binding()
    phases=[]
    files={}
    for phase in ('record_watch_v10_browser_composition','live_array_v11_strict_static_boundary'):
        folder=DEST/phase
        protocol=read(folder/'protocol.json')
        result=read(folder/'result.json')
        if not result['successful'] or protocol['implementation_sha256']!=core:
            raise ValueError('matching_green_phase_required')
        for module,sha in protocol['test_sha256'].items():
            path=SYSTEM/'tests'/(module+'.py')
            if hashed(path)!=sha:raise ValueError('test_changed')
            files[path.relative_to(ROOT).as_posix()]=sha
        for name,sha in protocol['extra_source_sha256'].items():
            if hashed(ROOT/name)!=sha:raise ValueError('proposal_source_changed')
            files[name]=sha
        phases.append({'phase':phase,'receipt':result,'protocol_sha256':hashed(folder/'protocol.json')})
    replay=DEST/'record_watch_v10_frozen_browser_and_topology'
    summary=read(replay/'summary.json')
    if (summary['records'],summary['configured_checks_passed'],summary['accepted_artifacts_passed'])!=(1,1,1):
        raise ValueError('production_family_browser_gate_required')
    if read(replay/'protocol.json')['implementation_sha256']!=core:raise ValueError('replay_core_changed')
    recorder=Path(__file__).resolve()
    files[recorder.relative_to(ROOT).as_posix()]=hashed(recorder)
    records=read(DEST/'before/corpus.json')
    for name in ('image_crop_controls','milestone_timeline'):
        row=next(r for r in records if r['sample']['id']==name)
        path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']
        files[path.relative_to(ROOT).as_posix()]=hashed(path)
        path=DEST/'full_known_corpus_gate_v9'/name/'candidate.san'
        files[path.relative_to(ROOT).as_posix()]=hashed(path)
    record={'status':'production_watch_family_verified_array_method_proposal_not_admitted',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'historical_results_overwritten':False,'thresholds_relaxed':False,
        'verification_phases':phases,'verified_test_runs':sum(p['receipt']['tests_run'] for p in phases),
        'production_frozen_browser_replay':summary,'production_full_corpus_gate_still_required':True,
        'production_families':['source_internal_ordinary_record_shallow_watch_payload',
            'source_owned_void_text_wrapper_and_order'],
        'development_proposals':['whole_source_array_push_postincrement_and_selected_record_leaf_notification'],
        'live_array_production_admission':False,'production_mutation_diagnostic_retained_for_stage_proposal':True,
        'remaining_work':['Finish v10 full corpus and regression receipts.',
            'Integrate exact source/body/owner/UTF8-span proof before admitting live-array repairs.',
            'Finish all remaining generated-code failure families, freeze runtime and start the next real-model 70 batch.'],
        'implementation_sha256':core,'source_sha256':files}
    write_once(output/'summary.json',record)
    for name in files:write_bytes(output/'inputs'/name,(ROOT/name).read_bytes())
    scope={}
    cells=[]
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/watch_v10_array_v11_review_01/summary.json").read_bytes())\n'
        '{k:record[k] for k in ("status","verified_test_runs","live_array_production_admission","new70_started")}',
        'record["production_frozen_browser_replay"]',
        'record["remaining_work"]']
    for i,source in enumerate(sources,1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'watch-array-review-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(output/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{
        'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(output)
    print(json.dumps({k:record[k] for k in ('status','verified_test_runs','live_array_production_admission','new70_started')}))


if __name__=='__main__':main()
