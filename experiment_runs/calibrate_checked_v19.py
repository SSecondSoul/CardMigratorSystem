"""Observe native checked/defaultChecked behavior; no production edit or waiver."""
from hashlib import sha256
import json
from pathlib import Path
import sys
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.structure import tree_distance,tree_differences
from card_migration_system.stages.dom_comparison import compare_control_state


def main():
    output=RUNS/'native_checked_calibration_v19_20261129'
    if output.exists():
        raise ValueError('immutable_output_required')
    settings=load_settings(project_root=PROJECT,environ={})
    core=binding()
    values=[True,False,None,0,1,'','false',[],[1]]
    state='{rows:'+json.dumps([{'id':str(i),'value':v} for i,v in enumerate(values)])+'}'
    vue='<template><form><label v-for="row in rows" :key="row.id"><input type="checkbox" :checked="row.value"/>{{row.id}}</label><button type="reset">reset</button><button type="button" @click="rotate">rotate</button></form></template><script>export default {data(){return '+state+'},methods:{rotate(){this.rows=this.rows.map(row=>({id:row.id,value:!row.value}))}}}</script>'
    template='<template><form><label s-for="row in rows trackby row.id"><input type="checkbox" checked="{{row.value}}" ALIAS/>{{row.id}}</label><button type="reset">reset</button><button type="button" on-click="rotate">rotate</button></form></template>'
    script='<script>const san=require("san");module.exports=san.defineComponent({initData(){return '+state+'},rotate(){this.data.set("rows",this.data.get("rows").map(row=>({id:row.id,value:!row.value})))}})</script>'
    actions=[{'name':'native-toggle','type':'click','selector':'input'},
        {'name':'reset','type':'click','selector':'button[type=reset]'},
        {'name':'state-change','type':'click','selector':'button[type=button]'},
        {'name':'reset-again','type':'click','selector':'button[type=reset]'}]
    write_once(output/'protocol.json',{'scope':'checked_runtime_calibration_not_production_rule',
        'implementation_sha256':core,'values':values,'script_sha256':hashed(Path(__file__)),
        'no_model_calls':True,'no_cloud_database':True,'source_sha256':sha256(vue.encode()).hexdigest()})
    write_once(output/'source.vue',vue)
    rows=[]
    for name,alias,checked in [('original','','row.value'),
            ('default-bool',"defaultChecked=\"{{row.value === '' || !!row.value}}\"","row.value === '' || !!row.value"),
            ('uppercase',"CHECKED=\"{{row.value === '' || row.value ? '' : null}}\"","row.value === '' || !!row.value")]:
        code=template.replace('ALIAS',alias).replace('checked="{{row.value}}"','checked="{{'+checked+'}}"')+script
        raw=BrowserEvaluator(settings,profile(settings)).evaluate(vue,code,{},actions)
        write_once(output/name/'candidate.san',code)
        write_once(output/name/'browser.json',raw)
        snapshots=[]
        for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            snapshots.append({'name':a['name'],'dom':tree_distance(a['dom'],b['dom']),
                'dom_differences':tree_differences(a['dom'],b['dom']),
                'control_state':compare_control_state(a['styles'],b['styles'])})
        result={'variant':name,'source_errors':raw['vue']['errors'],'target_errors':raw['san']['errors'],
            'snapshots':snapshots,'passed_observations':not raw['vue']['errors'] and not raw['san']['errors'] and all(x['dom']['distance']==0 and x['control_state']['equal'] for x in snapshots)}
        rows.append(result);write_once(output/name/'result.json',result)
        print(json.dumps({'variant':name,'passed_observations':result['passed_observations'],
            'dom_distances':[r['dom']['distance'] for r in snapshots],
            'live_equal':[r['control_state']['equal'] for r in snapshots]},ensure_ascii=True),flush=True)
    if binding()!=core:
        raise ValueError('core_changed_during_calibration')
    write_once(output/'summary.json',{'variants':rows,'production_rules_added':False,'implementation_sha256':core})
    write_once(output/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(output).as_posix()+'\n' for p in sorted(output.rglob('*')) if p.is_file()))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
