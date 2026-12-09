"""Immutable baseline/proposal observation; never modify production sampling."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration_system/tests'))
from test_modular_system import PROJECT
from test_automatic_primitive_watch_v57 import propose
from test_literal_numeric_range_v60 import propose as range_propose
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.dom_comparison import compare_dom
from replay_general_repairs_v3 import binding
from analyze_coverage import read,hashed,write_once
from run_experiment import write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal

INJECTION='''(()=>{const NativeDate=Date,instant=1700000000000;function FixedDate(...args){if(new.target)return args.length?new NativeDate(...args):new NativeDate(instant);return new NativeDate(instant).toString()}Object.setPrototypeOf(FixedDate,NativeDate);FixedDate.prototype=NativeDate.prototype;FixedDate.now=()=>instant;globalThis.Date=FixedDate;Math.random=()=>0.375})();'''


def stripped(value):
    if isinstance(value,dict):return {k:stripped(v) for k,v in value.items() if k not in ('png','heatmap')}
    if isinstance(value,list):return [stripped(v) for v in value]
    return value


def flat(dom):
    result={}
    def walk(n,path):
        result[path]=n['label']
        for i,child in enumerate(n.get('children',[])):walk(child,path+'.'+str(i))
    walk(dom,'root');return result


def main():
    root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201';out=root/'literal_range_v61_runtime_probe'
    if out.exists():raise ValueError('immutable_probe_exists')
    core=binding();row=next(r for r in read(root/'before/corpus.json') if r['sample']['id']=='analytics_dashboard')
    source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
    code=(root/'frontend_v54_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
    range_plan=range_propose(source,code)
    if not range_plan['edits']:raise ValueError('actual_literal_range_proposal_required')
    ranged=range_plan['code']
    plan=propose(source,ranged)
    if not plan['eligible']:raise ValueError('matching_source_rule_required')
    extras={p.relative_to(PROJECT.parent).as_posix():hashed(p) for p in (PROJECT.parent/'experiment_runs').glob('v[56][0-9]_*.mjs')}
    extras[Path(__file__).resolve().relative_to(PROJECT.parent).as_posix()]=hashed(Path(__file__).resolve())
    write_once(out/'protocol.json',{'implementation_sha256':core,'extra_sources':extras,'model_calls':0,'cloud_database_access':False,
        'fixed_provider_is_fixture_only':True,'production_browser_changed':False,'actions':[
            {'name':'dark-theme','type':'click','selector':'.theme-toggle'},
            {'name':'compact-view','type':'click','selector':'.view-toggle'},
            {'name':'light-theme','type':'click','selector':'.theme-toggle'},
            {'name':'expanded-view','type':'click','selector':'.view-toggle'}]})
    for name,text in [('source.vue',source),('original.san',code),('range-only.san',ranged),('proposal.san',plan['code'])]:write_bytes(out/name,text.encode())
    settings=load_settings(project_root=PROJECT,environ={});browser=BrowserEvaluator(settings,profile(settings));results=[]
    actions=read(out/'protocol.json')['actions']
    for name,fixed,target in [('baseline_fixed',True,code),('range_fixed',True,ranged),('range_and_watch_fixed',True,plan['code'])]:
        a=source.replace('<script>','<script>'+INJECTION,1) if fixed else source
        b=target.replace('<script>','<script>'+INJECTION,1) if fixed else target
        raw=browser.evaluate(a,b,{},actions)
        write_once(out/(name+'.json'),stripped(raw))
        frames=[]
        for left,right in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
            x,y=flat(left['dom']),flat(right['dom'])
            paths=sorted(set(x)|set(y));diff=[{'path':p,'source':x.get(p),'target':y.get(p)} for p in paths if x.get(p)!=y.get(p)]
            frames.append({'name':left['name'],'distance':compare_dom(left['dom'],right['dom'])['raw_metric']['distance'],
                'source_nodes':len(x),'target_nodes':len(y),'first_path_differences':diff[:12]})
        results.append({'case':name,'frames':frames,'errors':{s:raw[s]['errors'] for s in ('vue','san')},
                        'warnings':{s:raw[s]['warnings'][:5] for s in ('vue','san')}})
        print(json.dumps({'case':name,'frames':[{k:v for k,v in r.items() if k!='first_path_differences'} for r in frames]}),flush=True)
    if core!=binding() or any(hashed(PROJECT.parent/p)!=sha for p,sha in extras.items()):raise ValueError('probe_implementation_changed')
    write_once(out/'summary.json',{'results':results,'model_calls':0,'cloud_database_access':False,'production_admission':False})
    seal(out)


if __name__=='__main__':main()
