"""Seal native cache observations, without claiming view/scheduler admission."""
import ast
import json
from pathlib import Path
import sys
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,SYSTEM
from verify_heartbeat_recovery_v1 import seal
sys.path.insert(0,str(SYSTEM/'tests'))
from test_readonly_cache_v91 import compare,read as observe


def main():
    out=DEST/'readonly_cache_v91_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();phase=DEST/'readonly_cache_v91_initial'
    receipt=read(phase/'result.json')
    if read(phase/'protocol.json')['implementation_sha256']!=core or not receipt['successful'] or receipt['tests_run']!=4:
        raise ValueError('matching_current_cache_tests_required')
    row=next(r for r in read(DEST/'before/corpus.json') if r['sample']['id']=='TaskManager')
    source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']
    target_path=DEST/'full_known_corpus_gate_v81/TaskManager/candidate.san'
    source=source_path.read_bytes().decode('utf8');target=target_path.read_bytes().decode('utf8')
    files=[Path(__file__),source_path,target_path,ROOT/'experiment_runs/v91_readonly_cache_stage.mjs',ROOT/'experiment_runs/v91_compare_readonly_cache_stage.mjs']
    files.extend(p for p in phase.rglob('*') if p.is_file())
    evidence={p.relative_to(ROOT).as_posix():hashed(p) for p in files}
    write_once(out/'protocol.json',dict(implementation_sha256=core,evidence_sha256=evidence,
        model_calls=0,cloud_database_access=False,production_admission=False))
    tasks=[{'id':1,'completed':False,'title':'alpha','description':'one','priority':'high','dueDate':'2000-01-01'},
        {'id':2,'completed':True,'title':'beta','description':'two','priority':'low','dueDate':'2099-01-01'}]
    state={'tasks':tasks,'currentFilter':'all','searchKeyword':''}
    actions=[observe('initial'),observe('cached'),{'type':'set','path':['tasks',0,'completed'],'value':True},observe('unread-record-field'),
        {'type':'set','path':['currentFilter'],'value':'completed'},observe('new-filter'),
        {'type':'set','path':['tasks',0,'completed'],'value':False},observe('read-record-field'),
        {'type':'set','path':['searchKeyword'],'value':'beta'},observe('search'),
        {'type':'set','path':['tasks',1,'title'],'value':'gamma'},observe('title-change')]
    result=compare(source,target,state,actions,'filteredTasks')
    if not result['all_equal']:raise ValueError('actual_native_cache_control_failed')
    write_once(out/'state.json',state);write_once(out/'actions.json',actions);write_once(out/'native-comparison.json',result)
    summary=dict(status='native_readonly_cache_controls_complete_production_composition_pending',focused_tests=receipt,
        actual_getter_observations=result,model_calls=0,cloud_database_access=False,production_admission=False,new70_started=False,
        originals_unchanged=True,implementation_sha256=core,evidence_sha256=evidence,
        covered=['Repeated-read identity and callback count; conditional record/iteration subscriptions.',
            'Same-slot splice is not a fake invalidation; direct indexes observe actual shifted/changed slots.',
            'Native getter errors retain previous cache values and update partially collected dependencies.',
            'Actual TaskManager filteredTasks helper graph under filter/search/record changes.'],
        pending=['Cache and committed view reads need actual record/array identities, not merely current logical paths.',
            'San eager computed evaluation and Source-internal method reads must use the same controlled cache.',
            'Task-form shallow watch, parent default async deep watch, chart hooks and full artifact reentry remain.'],
        limitations=['Four targeted tests are additional to the selected v88 full-regression module set.',
            'Native getter/cache observations are not full scheduler/render/lifecycle equivalence or component migration success.',
            'No source compiler, public instance proxy, diagnostic waiver or different component export/loading is introduced.'])
    if core!=binding() or any(hashed(ROOT/name)!=value for name,value in evidence.items()):raise ValueError('implementation_changed')
    if any(hashed(ROOT/name)!=value for name,value in read(DEST/'before/input_sha256.json').items()):raise ValueError('originals_changed')
    write_once(out/'summary.json',summary)
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/readonly_cache_v91_review/summary.json").read_bytes())\nrecord["focused_tests"]',
        'record["covered"]','record["actual_getter_observations"]','record["pending"]','record["limitations"]']
    cells=[];scope={}
    for i,code in enumerate(sources,1):
        tree=ast.parse(code);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append(dict(cell_type='code',id='v91-cache-'+str(i),metadata={},source=code,execution_count=i,
            outputs=[dict(output_type='execute_result',execution_count=i,metadata={},data={'text/plain':repr(value)})]))
    write_once(out/'review.ipynb',dict(nbformat=4,nbformat_minor=5,
        metadata={'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},cells=cells))
    seal(out)
    print(json.dumps({'status':summary['status'],'focused_tests':4,'notebook_cells':len(cells),'new70_started':False}),flush=True)


if __name__=='__main__':main()
