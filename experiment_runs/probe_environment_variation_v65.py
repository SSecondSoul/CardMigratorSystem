"""Source self-repeat control; never modify production sampling or waive DOM."""
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration_system/tests'))
from test_modular_system import PROJECT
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


def main():
    root=PROJECT.parent/'experiment_runs/generation_repairs_v7_20261201';out=root/'source_environment_v65_probe'
    if out.exists():raise ValueError('immutable_probe_exists')
    core=binding();row=next(r for r in read(root/'before/corpus.json') if r['sample']['id']=='analytics_dashboard')
    source=(PROJECT.parent/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
    code=(root/'frontend_v65_remaining_three/analytics_dashboard/candidate.san').read_text(encoding='utf8')
    source_digest=__import__('hashlib').sha256(source.encode()).hexdigest()
    code_digest=__import__('hashlib').sha256(code.encode()).hexdigest()
    write_once(out/'protocol.json',{'implementation_sha256':core,'source_sha256':source_digest,'code_sha256':code_digest,
        'fixture_injection_sha256':__import__('hashlib').sha256(INJECTION.encode()).hexdigest(),
        'model_calls':0,'cloud_database_access':False,'production_browser_changed':False,
        'controlled_fixture_is_not_a_production_quality_pass':True,'clock_elapsed_behavior_not_tested':True,
        'probe_script_sha256':hashed(Path(__file__).resolve())})
    write_bytes(out/'source.vue',source.encode());write_bytes(out/'candidate.san',code.encode())
    settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings);browser=BrowserEvaluator(settings,runtime)
    runs=[]
    for name,controlled in [('uncontrolled_a',False),('uncontrolled_b',False),('controlled_fixture',True)]:
        left=source.replace('<script>','<script>'+INJECTION,1) if controlled else source
        right=code.replace('<script>','<script>'+INJECTION,1) if controlled else code
        raw=browser.evaluate(left,right,{},[])
        if raw.get('status')!='completed':raise ValueError('probe_capture_incomplete:'+str(raw.get('diagnostic')))
        write_once(out/(name+'.json'),stripped(raw))
        compare=compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])
        record={'case':name,'source_target_raw_dom':compare['raw_metric'],'source_target_differences':compare['raw_differences'][:12],
            'errors':{side:raw[side]['errors'] for side in ('vue','san')}}
        runs.append((raw,record));print(json.dumps({'case':name,'raw_dom':compare['raw_metric'],'errors':record['errors']},ensure_ascii=True),flush=True)
    source_self=compare_dom(runs[0][0]['vue']['snapshots'][0]['dom'],runs[1][0]['vue']['snapshots'][0]['dom'])
    if any(r[0][side]['errors'] for r in runs for side in ('vue','san')):raise ValueError('unexpected_browser_error')
    if source_self['raw_metric']['distance']<=0:raise ValueError('source_variation_not_reproduced')
    if core!=binding():raise ValueError('implementation_changed')
    write_once(out/'summary.json',{'source_self_raw_dom':source_self['raw_metric'],
        'source_self_differences':source_self['raw_differences'][:12],'runs':[r[1] for r in runs],
        'production_environment_changed':False,'original_failure_relabelled_as_pass':False,
        'model_calls':0,'cloud_database_access':False,'new70_started':False})
    seal(out)


if __name__=='__main__':main()
