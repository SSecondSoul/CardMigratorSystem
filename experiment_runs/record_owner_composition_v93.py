"""Seal actual owner-order and readonly-method evidence; no production waiver."""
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
from test_ordered_owner_jobs_v92 import fixture
from test_readonly_render_method_v93 import compare,inspect
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom


def main():
    out=DEST/'owner_order_and_render_methods_v92_v93_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();phases=['ordered_owner_jobs_v92_initial','readonly_render_method_v93_initial'];tests={}
    for phase in phases:
        receipt=read(DEST/phase/'result.json')
        if read(DEST/phase/'protocol.json')['implementation_sha256']!=core or not receipt['successful']:
            raise ValueError('same_core_complete_tests_required')
        tests[phase]=receipt
    paths=[Path(__file__)]
    for phase in phases:paths.extend(p for p in (DEST/phase).rglob('*') if p.is_file())
    for pattern in ['v92_*stage.mjs','v93_*stage.cjs','v93_*stage.mjs']:paths.extend((ROOT/'experiment_runs').glob(pattern))
    hashes={p.relative_to(ROOT).as_posix():hashed(p) for p in paths}
    write_once(out/'protocol.json',dict(implementation_sha256=core,evidence_sha256=hashes,
        model_calls=0,cloud_database_access=False,production_admission=False))
    settings=load_settings(project_root=SYSTEM,environ={});browser=BrowserEvaluator(settings,profile(settings));flows=[]
    actions=[{'name':'child-error-after-parent-render','type':'click','selector':'.step'},
        {'name':'later-turn-recovers-child','type':'click','selector':'.step'}]
    for label,fixed,double in [('before_watch_first',False,False),('after_owner_priority',True,False),('after_coalesced',True,True)]:
        source,target=fixture(fixed,double);folder=out/'owner-order'/label
        write_bytes(folder/'SOURCE_DIAGNOSTIC.vue',source.encode());write_bytes(folder/'TARGET_DIAGNOSTIC_ONLY.san',target.encode())
        raw=browser.evaluate(source,target,{},actions)
        for side in ('vue','san'):
            if len(raw[side]['errors'])!=1:raise ValueError('one_injected_watch_fault_required')
            write_bytes(folder/(side+'.png'),base64.b64decode(raw[side].pop('png')))
        heatmap=raw['image'].pop('heatmap',None)
        if heatmap:write_bytes(folder/'heatmap.png',base64.b64decode(heatmap.split(',')[-1]))
        comparisons=[{'name':a['name'],**compare_dom(a['dom'],b['dom'])} for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots'])]
        distances=[r['raw_metric']['distance'] for r in comparisons]
        if fixed and any(distances) or not fixed and not distances[1]:raise ValueError('owner_priority_control_failed')
        write_once(folder/'browser.json',raw);write_once(folder/'comparisons.json',comparisons)
        flows.append({'case':label,'raw_distances':distances,'source_intentionally_faulted':True,'migration_pass_claimed':False})
        print(json.dumps(flows[-1]),flush=True)
    row=next(r for r in read(DEST/'before/corpus.json') if r['sample']['id']=='TaskManager')
    source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue'];target_path=DEST/'full_known_corpus_gate_v81/TaskManager/candidate.san'
    source=source_path.read_bytes().decode('utf8');target=target_path.read_bytes().decode('utf8')
    compiled=inspect(source,target,'getTaskCount')
    if not compiled['eligible']:raise ValueError('existing_readonly_graph_required')
    write_once(out/'readonly-method/plan.json',compiled)
    state={'tasks':[{'id':1,'completed':False,'priority':'high','dueDate':'2000-01-01'},
        {'id':2,'completed':True,'priority':'low','dueDate':'2099-01-01'}]}
    observations=[]
    for value in ('all','active','completed','overdue','urgent'):
        result=compare(source,target,state,[value],'getTaskCount')
        if not result['tokens_equal'] or not result['values_equal']:raise ValueError('native_method_reads_mismatch')
        write_once(out/'readonly-method'/value/'native-comparison.json',result)
        observations.append({'argument':value,'native_tokens_equal':True,'native_values_equal':True})
    hashes.update({p.relative_to(ROOT).as_posix():hashed(p) for p in [source_path,target_path]})
    summary=dict(status='owner_order_and_readonly_methods_verified_production_composition_pending',tests=tests,
        native_owner_order_controls=flows,native_render_method_controls=observations,
        implementation_sha256=core,evidence_sha256=hashes,production_admission=False,new70_started=False,
        model_calls=0,cloud_database_access=False,originals_unchanged=True,
        limitations=['Native San compatibility uses per-instance internal data-changer/update APIs; full lifecycle, computed and artifact proofs remain.',
            'The readonly callback compiler reuses the existing trusted graph implementation via a staged export. It does not execute user Source in Node or generate a component.',
            'Watch-fault controls intentionally fail Source baseline; equal recovery is not a migration pass.',
            'Seven cases are additional to the selected 666-case v88 regression, not a rewrite of that audit.'],
        pending=['Connect actual record/array identity subscriptions, Source cache and native owner scheduling.',
            'Close scoped Source read-method/template mappings, native prop updates, hooks and whole-artifact regeneration.',
            'Do not suppress TaskManager/MonitoringDashboard failures or submit the next full70 before production gates.'])
    if core!=binding() or any(hashed(ROOT/name)!=value for name,value in hashes.items()):raise ValueError('evidence_changed')
    if any(hashed(ROOT/name)!=value for name,value in read(DEST/'before/input_sha256.json').items()):raise ValueError('originals_changed')
    write_once(out/'summary.json',summary)
    expressions=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/owner_order_and_render_methods_v92_v93_review/summary.json").read_bytes())\nrecord["tests"]',
        'record["native_owner_order_controls"]','record["native_render_method_controls"]','record["limitations"]','record["pending"]']
    cells=[];scope={}
    for i,code in enumerate(expressions,1):
        tree=ast.parse(code);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append(dict(cell_type='code',id='v93-owners-'+str(i),metadata={},source=code,execution_count=i,
            outputs=[dict(output_type='execute_result',execution_count=i,metadata={},data={'text/plain':repr(value)})]))
    write_once(out/'review.ipynb',dict(nbformat=4,nbformat_minor=5,metadata={'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},cells=cells))
    seal(out)
    print(json.dumps({'status':summary['status'],'focused_tests':7,'notebook_cells':len(cells),'new70_started':False}),flush=True)


if __name__=='__main__':main()
