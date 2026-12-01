"""Same-core full v5 parent replay with honest v5 labels, no model or DB."""
from concurrent.futures import ThreadPoolExecutor,as_completed
from collections import Counter
import json
from pathlib import Path
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding
import replay_v4_parents_v17 as helper
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile

BATCH=RUNS/'real_system_experiment70_v5_20261128'
DEST=RUNS/'v5_parents_v20_final_full_replay_20261129'


def main():
    if DEST.exists():raise ValueError('immutable_output_required')
    core=binding();settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings)
    samples=read(BATCH/'samples.json');inputs={p.relative_to(RUNS).as_posix():hashed(p) for p in sorted(BATCH.rglob('*')) if p.is_file() and p.name!='.execution.lock'}
    helper.BATCH=BATCH
    write_once(DEST/'protocol.json',{'scope':'offline_frozen_v5_parents_not_fresh_generation_rate',
        'batch':BATCH.name,'samples':len(samples),'browser_workers':1,'implementation_sha256':core,
        'inputs_sha256':inputs,'model_calls':0,'cloud_database_access':False,'unknown_model_calls_retried':False,
        'historical_result_replaced':False,'threshold_or_budget_changed':False,'max_rule_proposals':3,
        'script_sha256':hashed(Path(__file__)),'helper_sha256':hashed(Path(helper.__file__)),'browser':runtime['browser']})
    for name in core:write_once(DEST/'implementation'/name,(PROJECT/name).read_bytes().decode('utf-8'))
    rows=[]
    with ThreadPoolExecutor(max_workers=1) as pool:
        futures={pool.submit(helper.replay,s,DEST,settings,runtime):s for s in samples}
        for future in as_completed(futures):
            sample=futures[future]
            try:row=future.result()
            except Exception as exc:
                row={'sample_id':sample['id'],'component':sample['component_name'],'status':'replay_error','effective_passed':False,'error':str(exc)}
                write_once(DEST/sample['slug']/'error.json',row)
            rows.append(row);write_once(DEST/'progress'/f'{len(rows):03d}.json',row)
            print(json.dumps({'completed':len(rows),'sample':row['sample_id'],'passed':row['effective_passed'],'status':row['status']},ensure_ascii=True),flush=True)
    if core!=binding() or any(hashed(RUNS/name)!=digest for name,digest in inputs.items()):raise ValueError('core_or_historical_input_changed')
    rows.sort(key=lambda r:r['sample_id']);original=read(BATCH/'summary.json')
    summary={'scope':'offline_frozen_v5_parents_not_fresh_generation_rate','samples':len(rows),
        'effective_passed':sum(r['effective_passed'] for r in rows),'fresh_baseline_passed':sum(r.get('fresh_baseline_passed',False) for r in rows),
        'historical_pass_now_failed':[r['sample_id'] for r in rows if r.get('historical_passed') and not r['effective_passed']],
        'newly_passed':[r['sample_id'] for r in rows if not r.get('historical_passed') and r['effective_passed']],
        'status_counts':dict(Counter(r['status'] for r in rows)),'historical_files_unchanged':len(inputs),
        'original_real_v5_passed_unchanged':original['passed'],'model_calls':0,'cloud_database_access':False}
    write_once(DEST/'results.json',rows);write_once(DEST/'summary.json',summary)
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)
    return 0 if len(rows)==70 and all(r['status']=='replayed' for r in rows) and not summary['historical_pass_now_failed'] else 1


if __name__=='__main__':raise SystemExit(main())
