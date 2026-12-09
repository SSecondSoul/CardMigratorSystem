"""Freeze exact-identity/cache/native-owner controls without production waiver."""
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
from test_identity_owner_runtime_v96 import IdentityOwnerRuntimeTests
from test_identity_readonly_cache_v95 import actual,read as observe
from test_owner_readonly_plan_v97 import compare,plan,CHART


def main():
    out=DEST/'identity_cache_native_owners_v94_v97_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();phase='owner_readonly_graph_v97_native_accessor_closed';receipt=read(DEST/phase/'result.json')
    protocol=read(DEST/phase/'protocol.json')
    if not receipt['successful'] or receipt['tests_run']!=29 or core!=protocol['implementation_sha256']:
        raise ValueError('complete_same_core_joint_regression_required')
    for name,sha in protocol['extra_source_sha256'].items():
        if hashed(ROOT/name)!=sha:raise ValueError('joint_extra_source_changed')
    for name,sha in protocol['test_sha256'].items():
        if hashed(SYSTEM/'tests'/(name+'.py'))!=sha:raise ValueError('joint_test_source_changed')
    paths=[Path(__file__),*(p for p in (DEST/phase).rglob('*') if p.is_file())]
    for name in protocol['extra_source_sha256']:paths.append(ROOT/name)
    evidence={p.relative_to(ROOT).as_posix():hashed(p) for p in paths}
    write_once(out/'protocol.json',dict(implementation_sha256=core,evidence_sha256=evidence,
        model_calls=0,cloud_database_access=False,production_admission=False))
    flows=[]
    names=['test_parent_watch_failure_does_not_render_live_condition_or_child_reset',
        'test_parent_record_replacement_and_nested_mutation_have_distinct_shallow_watch_behavior',
        'test_shared_array_notice_is_not_reapplied_through_native_prop_binding',
        'test_nested_computed_values_are_lazy_and_preserve_child_shallow_prop_identity']
    for name in names:
        case=IdentityOwnerRuntimeTests(name);original=case.check
        def capture(source,target,actions,errors=0):
            raw=original(source,target,actions,errors)
            folder=out/'native-owners'/name
            write_bytes(folder/'SOURCE_DIAGNOSTIC.vue',source.encode())
            write_bytes(folder/'TARGET_DIAGNOSTIC_ONLY.san',target.encode())
            write_once(folder/'actions.json',actions)
            for side in ('vue','san'):write_bytes(folder/(side+'.png'),base64.b64decode(raw[side].pop('png')))
            heatmap=raw['image'].pop('heatmap',None)
            if heatmap:write_bytes(folder/'heatmap.png',base64.b64decode(heatmap.split(',')[-1]))
            write_once(folder/'browser.json',raw)
            flows.append({'case':name,'snapshots':len(raw['vue']['snapshots']),'raw_dom_distances_all_zero':True,
                'intentional_source_watch_errors':errors,'full_component_migration_pass_claimed':False})
            return raw
        case.check=capture
        getattr(case,name)()
        print(json.dumps(flows[-1]),flush=True)
    source,target=actual('MonitoringDashboard');getter_cases=[]
    for route,getters,state,actions in [(['real-time-chart'],CHART,
        {'data':[{'value':10},{'value':30}],'height':120,'color':'#333333','loading':False,'width':800},
        [observe('initial-line','linePoints'),observe('initial-area','areaPoints'),
            {'type':'set','path':['data',0],'key':'value','value':120},observe('value-line','linePoints'),observe('value-area','areaPoints'),
            {'type':'set','key':'width','value':640},observe('resize-line','linePoints'),observe('resize-area','areaPoints'),
            {'type':'set','key':'color','value':'#abcdef'},observe('color','gradientId')]),
        (['request-chart'],['barWidth','maxCount','statusTypes'],{'data':[{'count':50},{'count':80}],'height':100},
            [observe('count','maxCount'),observe('width','barWidth'),observe('static-list','statusTypes'),
             {'type':'splice','path':['data'],'index':2,'count':0,'values':[{'count':150}]},
             observe('new-count','maxCount'),observe('new-width','barWidth'),observe('same-static-list','statusTypes')])]:
        folder=out/'actual-getters'/route[0]
        for name in getters:
            compiled=plan(source,target,name,route)
            if not compiled['eligible']:raise ValueError('actual_registered_owner_proof_missing')
            write_once(folder/'plans'/(name+'.json'),compiled)
        result=compare(source,target,state,getters,route,actions)
        if not result['all_equal'] or not result['native_options_getter_oracle']:raise ValueError('actual_getter_native_mismatch')
        write_once(folder/'native-observations.json',result)
        write_once(folder/'inputs.json',dict(state=state,actions=actions,route=route))
        getter_cases.append({'route':route,'getters':getters,'observations':len(result['rows']),'all_native_results_counts_and_identity_equal':True})
    for sample in ('TaskManager','MonitoringDashboard'):
        row=next(row for row in read(DEST/'before/corpus.json') if row['sample']['id']==sample)
        for path in [ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue'],DEST/'full_known_corpus_gate_v88'/sample/'candidate.san']:
            evidence[path.relative_to(ROOT).as_posix()]=hashed(path)
    historical={'production_version':'v88','offline_passed':66,'offline_usable':68,
        'new70_started':False,'whole_component_failures_retained':['TaskManager','MonitoringDashboard']}
    summary=dict(status='identity_cache_and_native_owner_capabilities_verified_full_artifact_pending',
        joint_test_receipt=receipt,joint_phase=phase,source_native_owner_controls=flows,actual_getter_controls=getter_cases,
        historical_status_unchanged=historical,implementation_sha256=core,evidence_sha256=evidence,
        model_calls=0,cloud_database_access=False,production_admission=False,new70_started=False,objective_complete=False,
        limitations=['Native owners are assembled from explicit trusted fixture specs; Source-bound whole-component emission is not yet implemented.',
            'The native Options getter oracle deliberately excludes original Source hooks/render; it proves getter/cache observations only.',
            'Identity/cache closure excludes reflective keys, accessors, custom prototypes and arbitrary public-instance APIs.',
            'Source fault controls intentionally retain one baseline error. Matching recovery is not a configured migration pass.',
            'The 29 current joint cases are additional focused checks, not a replacement or rewording of the 666-case v88 audit.'],
        retained_failed_attempts=['identity_readonly_graph_v95_initial','identity_readonly_graph_v95_bootstrap_fixed',
            'owner_readonly_graph_v97_initial','owner_readonly_graph_v97_verified','identity_sparse_notice_v97_red',
            'identity_shallow_adoption_v97_red','identity_native_accessor_v97_red'],
        pending=['Close all Source template helper/read mappings and all source-owned state mutations for registered owners.',
            'Prove mounted/resize/prop/model composition and whole San artifact regeneration and reentry.',
            'Integrate only after those proofs, repeat production whole-corpus and matching-core gates, freeze/version-match Worker and start next real70.'])
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in evidence.items()):raise ValueError('evidence_changed')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('historical_original_changed')
    write_once(out/'summary.json',summary)
    expressions=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/identity_cache_native_owners_v94_v97_review/summary.json").read_bytes())\nrecord["joint_test_receipt"]',
        'record["source_native_owner_controls"]','record["actual_getter_controls"]',
        'record["historical_status_unchanged"]','record["limitations"]','record["pending"]']
    cells=[];scope={}
    for index,code in enumerate(expressions,1):
        tree=ast.parse(code);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append(dict(cell_type='code',id='v97-identity-'+str(index),metadata={},source=code,execution_count=index,
            outputs=[dict(output_type='execute_result',execution_count=index,metadata={},data={'text/plain':repr(value)})]))
    write_once(out/'review.ipynb',dict(nbformat=4,nbformat_minor=5,metadata={'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},cells=cells))
    seal(out)
    print(json.dumps({'status':summary['status'],'focused_tests':29,'notebook_cells':len(cells),'new70_started':False}),flush=True)


if __name__=='__main__':main()
