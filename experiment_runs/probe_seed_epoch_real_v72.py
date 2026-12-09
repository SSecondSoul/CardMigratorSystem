"""Freeze real component input-alignment evidence, not a production pass."""
import base64
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration_system/tests'))
from test_seed_epoch_inputs_v72 import evaluate
from card_migration_system.stages.dom_comparison import compare_dom
from replay_general_repairs_v3 import binding
from analyze_coverage import read,hashed,write_once
from run_experiment import ROOT,write_once as write_bytes
from repair_v7_corpus import DEST
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'seed_epoch_real_components_v72_probe'
    if out.exists():raise ValueError('immutable_probe_exists')
    core=binding();rows=read(DEST/'before/corpus.json');results=[]
    inputs={}
    for sample in ('analytics_dashboard','MonitoringDashboard'):
        row=next(r for r in rows if r['sample']['id']==sample)
        source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']
        target_path=DEST/'frontend_v68_remaining_three'/sample/'candidate.san'
        source=source_path.read_text(encoding='utf8');code=target_path.read_text(encoding='utf8')
        inputs[sample]={'source':hashed(source_path),'target':hashed(target_path)}
    write_once(out/'protocol.json',{'implementation_sha256':core,'inputs':inputs,
        'stage_sha256':hashed(ROOT/'experiment_runs/v72_seed_epoch_inputs_stage.mjs'),
        'probe_sha256':hashed(Path(__file__).resolve()),'test_driver_sha256':hashed(ROOT/'migration_system/tests/test_seed_epoch_inputs_v72.py'),
        'seed':123456789,'epoch_seconds':1700000000,'model_calls':0,'cloud_database_access':False,
        'production_admission':False,'all_raw_differences_retained':True,
        'native_timers_and_interaction_driver_unchanged':True,'source_or_target_rewritten':False})
    for sample in inputs:
        row=next(r for r in rows if r['sample']['id']==sample)
        source=(ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        code=(DEST/'frontend_v68_remaining_three'/sample/'candidate.san').read_text(encoding='utf8')
        raw=evaluate(source,code)
        for side in ('vue','san'):
            write_bytes(out/sample/(side+'.png'),base64.b64decode(raw[side].pop('png')))
        comparison=compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])
        write_once(out/sample/'browser.json',raw)
        write_once(out/sample/'dom-comparison.json',comparison)
        static=read(DEST/'frontend_v68_remaining_three'/sample/'static.json')
        result={'sample':sample,'raw_dom':comparison['raw_metric'],'image':raw['image'],
            'errors':{side:raw[side]['errors'] for side in ('vue','san')},
            'runtime_inputs':{side:raw[side]['runtime_inputs'] for side in ('vue','san')},
            'existing_static_codes':sorted({e['code'] for e in static['validation_errors']}),
            'original_result_relabelled':False,'production_quality_pass_claimed':False}
        results.append(result);print(json.dumps(result,ensure_ascii=True),flush=True)
    if core!=binding():raise ValueError('core_changed_during_probe')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('original_evidence_changed')
    write_once(out/'summary.json',{'results':results,'production_admission':False,'original_results_unchanged':True,
        'model_calls':0,'cloud_database_access':False,'new70_started':False,
        'limits':['One seed/epoch and configured initial observation only; not proof of arbitrary inputs or CPU-time/clock-reflection equivalence.',
                  'Deep-watch/shared-record findings are not waived by aligned screenshot inputs.',
                  'Independent elapsed milliseconds, raw trees, differences and images remain evidence.']})
    seal(out)


if __name__=='__main__':main()
