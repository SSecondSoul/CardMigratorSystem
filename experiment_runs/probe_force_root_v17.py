"""Trusted fixed fixtures: forced root notification is NOT a universal repair."""
import argparse,json,re
from pathlib import Path
from analyze_coverage import RUNS,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding
from replay_composed_v6 import raw_evidence
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.stages.dom_comparison import compare_dom

SOURCE='''<template><main><button @click="change">change</button><span>{{rows[0].active}}</span><b>{{count}}</b><small>{{notices}}</small></main></template>
<script>export default {data(){return {rows:[{id:1,active:false}],notices:0}},computed:{count(){return this.rows.filter(row=>row.active).length}},
methods:{change(){const row=this.rows.find(row=>row.id===1);row.active=!row.active}}}</script><style></style>'''
TARGET='''<template><main><button on-click="change">change</button><span>{{rows[0].active}}</span><b>{{count}}</b><small>{{notices}}</small></main></template>
<script>const san=require('san');module.exports=san.defineComponent({initData(){return {rows:[{id:1,active:false}],notices:0}},
computed:{count(){return this.data.get('rows').filter(row=>row.active).length}},
change(){const rows=this.data.get('rows');const row=rows.find(row=>row.id===1);row.active=!row.active;this.data.set('rows',rows)}})</script><style></style>'''


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',default='force_root_semantic_probe_v17_verified_20261127');args=parser.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',args.output):raise ValueError('single_safe_output_required')
    output=RUNS/args.output
    if output.exists():raise ValueError('choose_new_immutable_output')
    core=binding();settings=load_settings(project_root=PROJECT,environ={});browser=BrowserEvaluator(settings,profile(settings))
    write_once(output/'protocol.json',{'scope':'trusted_fixture_runtime_diagnostic_NOT_production_repair',
        'implementation_sha256':core,'model_calls':0,'cloud_database_access':False,'script_sha256':hashed(Path(__file__))})
    forced=TARGET.replace("this.data.set('rows',rows)","this.data.set('rows',rows,{force:true})")
    source_watch=SOURCE.replace('methods:{',"watch:{rows(){this.notices++}},methods:{")
    source_deep=SOURCE.replace('methods:{',"watch:{rows:{deep:true,handler(){this.notices++}}},methods:{")
    target_watch=forced.replace('computed:{',"inited(){this.watch('rows',()=>this.data.set('notices',this.data.get('notices')+1))},computed:{")
    results=[]
    for name,source,code,expected in [('same_reference_commit',SOURCE,TARGET,False),
                                    ('force_without_watch',SOURCE,forced,True),
                                    ('force_with_shallow_watch',source_watch,target_watch,True),
                                    ('force_with_deep_watch',source_deep,target_watch,False)]:
        folder=output/name
        raw=browser.evaluate(source,code,{},[{'name':'change','type':'click','selector':'button'}])
        if raw.get('status')!='completed' or raw['vue']['errors'] or raw['san']['errors']:raise ValueError('fixture_browser_error')
        snapshots=[compare_dom(a['dom'],b['dom'],raw['comparison_policy'])['metric']['distance']==0
            for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots'])]
        actual=all(snapshots)
        write_once(folder/'source.vue',source);write_once(folder/'candidate.san',code);raw_evidence(folder,'observed',raw)
        result={'fixture':name,'snapshots_equal':snapshots,'equal':actual,'expected_equal':expected,
            'production_validator_not_waived':True,'not_a_general_mutation_fix':True}
        write_once(folder/'result.json',result);results.append(result)
        print(json.dumps(result,ensure_ascii=True),flush=True)
    if binding()!=core:raise ValueError('implementation_changed')
    write_once(output/'results.json',results)
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    if any(r['equal']!=r['expected_equal'] for r in results):raise ValueError('runtime_probe_disagrees_investigate_before_any_repair')


if __name__=='__main__':main()
