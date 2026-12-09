"""Freeze native-read and transport counterexamples; no production admission."""
import ast
import base64
import json
from pathlib import Path
import sys
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal
sys.path.insert(0,str(SYSTEM/'tests'))
from test_readonly_dependency_oracle_v89 import compare
from test_readonly_dependency_trace_v89 import plan
from test_semantic_notice_transport_v90 import fixture
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


def main():
    out=DEST/'readonly_and_semantic_dependencies_v89_v90_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();phases=['readonly_dependency_trace_v89_initial','readonly_dependency_oracle_v89_initial','semantic_notice_transport_v90_initial']
    tests={}
    for phase in phases:
        protocol=read(DEST/phase/'protocol.json');result=read(DEST/phase/'result.json')
        if protocol['implementation_sha256']!=core or not result['successful']:raise ValueError('matching_complete_tests_required')
        tests[phase]=result
    if sum(r['tests_run'] for r in tests.values())!=13:raise ValueError('test_scope_changed')
    row=next(r for r in read(DEST/'before/corpus.json') if r['sample']['id']=='TaskManager')
    source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']
    target_path=DEST/'full_known_corpus_gate_v81/TaskManager/candidate.san'
    source=source_path.read_bytes().decode('utf8');target=target_path.read_bytes().decode('utf8')
    files=[Path(__file__),source_path,target_path]
    for pattern in ['v89_*stage.cjs','v89_*stage.mjs','v90_*stage.mjs']:
        files.extend((ROOT/'experiment_runs').glob(pattern))
    for phase in phases:
        files.extend(p for p in (DEST/phase).rglob('*') if p.is_file())
    evidence={p.relative_to(ROOT).as_posix():hashed(p) for p in files}
    write_once(out/'protocol.json',dict(implementation_sha256=core,evidence_sha256=evidence,
        source_sha256=hashed(source_path),target_sha256=hashed(target_path),
        model_calls=0,cloud_database_access=False,production_admission=False,source_bytes_preserved=True))
    compiled=plan(source,target,'filteredTasks')
    if not compiled['eligible']:raise ValueError('actual_landed_source_getter_required')
    write_once(out/'readonly/plan.json',compiled)
    tasks=[{'id':1,'completed':False,'title':'alpha','description':'one','priority':'high','dueDate':'2000-01-01'},
        {'id':2,'completed':True,'title':'beta','description':'two','priority':'low','dueDate':'2099-01-01'}]
    reads=[]
    for index,(filter_value,search) in enumerate([('all',''),('completed',''),('all','alpha'),('active','')]):
        state={'tasks':tasks,'currentFilter':filter_value,'searchKeyword':search}
        result=compare(source,target,state,'filteredTasks')
        if not result['tokens_equal'] or not result['values_equal']:raise ValueError('native_vue_dependency_mismatch')
        write_once(out/'readonly'/str(index)/'state.json',state)
        write_once(out/'readonly'/str(index)/'native-comparison.json',result)
        reads.append({'filter':filter_value,'search':search,'native_tokens_equal':True,'native_values_equal':True,
            'dependency_count':len(result['source_tokens'])})
        print(json.dumps({'readonly_case':index,'native_tokens_equal':True}),flush=True)
    settings=load_settings(project_root=SYSTEM,environ={});browser=BrowserEvaluator(settings,profile(settings))
    actions=[{'name':'watch-fails','type':'click','selector':'.append'},
        {'name':'append-same-array','type':'click','selector':'.append'},
        {'name':'replace-array','type':'click','selector':'.reset'},
        {'name':'append-observed-array','type':'click','selector':'.append'}]
    flows=[]
    for name,preset,fixed in [('before_native_transport',False,False),('after_new_array',False,True),('after_observed_array',True,True)]:
        src,code=fixture(preset,fixed);folder=out/'transport'/name
        write_bytes(folder/'SOURCE_DIAGNOSTIC.vue',src.encode())
        write_bytes(folder/'TARGET_DIAGNOSTIC_ONLY.san',code.encode())
        raw=browser.evaluate(src,code,{},actions)
        for side in ('vue','san'):
            if len(raw[side]['errors'])!=1:raise ValueError('expected_one_injected_watch_error_per_side')
            write_bytes(folder/(side+'.png'),base64.b64decode(raw[side].pop('png')))
        heatmap=raw['image'].pop('heatmap',None)
        if heatmap:write_bytes(folder/'heatmap.png',base64.b64decode(heatmap.split(',')[-1]))
        comparisons=[{'name':a['name'],**compare_dom(a['dom'],b['dom'])} for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots'])]
        distances=[r['raw_metric']['distance'] for r in comparisons]
        if fixed and any(distances) or not fixed and not distances[2]:raise ValueError('transport_before_after_control_failed')
        write_once(folder/'browser.json',raw);write_once(folder/'dom-comparisons.json',comparisons)
        flows.append({'name':name,'raw_distances':distances,'expected_watch_errors':1,
            'source_baseline_was_intentionally_faulted':True,'production_quality_pass_claimed':False})
        print(json.dumps({'transport_case':name,'raw_distances':distances}),flush=True)
    if core!=binding() or any(hashed(ROOT/name)!=digest for name,digest in evidence.items()):raise ValueError('implementation_changed')
    if any(hashed(ROOT/name)!=digest for name,digest in read(DEST/'before/input_sha256.json').items()):raise ValueError('originals_changed')
    summary=dict(status='completed_dependency_capabilities_not_production_admission',tests=tests,readonly_native_controls=reads,
        semantic_transport_controls=flows,production_admission=False,diagnostic_waivers=False,new70_started=False,
        model_calls=0,cloud_database_access=False,originals_unchanged=True,implementation_sha256=core,evidence_sha256=evidence,
        limitations=['Readonly normal-evaluation dependencies match native Vue for these scenes; computed cache invalidation/failed evaluation equivalence is not yet proven.',
            'The transport fixture intentionally throws one Source/Target watch error. Matched recovery does not mean a production migration passed.',
            'No Source component compiler, public instance proxy, target loading/export change or production diagnostic suppression is introduced.'],
        pending=['Complete computed cache invalidation with actual owner notices, Source callback and child lifecycle composition.',
            'Derive and reverify a complete production artifact before admitting deep-watch/shared-record repairs.',
            'Finish v88 full gates, then freeze and version-match the next real full70.'])
    write_once(out/'summary.json',summary)
    expressions=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/readonly_and_semantic_dependencies_v89_v90_review/summary.json").read_bytes())\nrecord["tests"]',
        'record["readonly_native_controls"]','record["semantic_transport_controls"]','record["limitations"]','record["pending"]']
    cells=[];scope={}
    for index,src in enumerate(expressions,1):
        tree=ast.parse(src);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append(dict(cell_type='code',id='v90-deps-'+str(index),metadata={},source=src,execution_count=index,
            outputs=[dict(output_type='execute_result',execution_count=index,metadata={},data={'text/plain':repr(value)})]))
    write_once(out/'review.ipynb',dict(nbformat=4,nbformat_minor=5,
        metadata={'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},cells=cells))
    seal(out)
    print(json.dumps({'status':summary['status'],'focused_tests':13,'notebook_cells':len(cells),'new70_started':False}),flush=True)


if __name__=='__main__':main()
