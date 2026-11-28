"""All 70 frozen cases on one current version, not new model generation."""
from collections import Counter
import json
from pathlib import Path
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding,PROJECT
from replay_sequential_v9_verified import replay
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.engine import verify_engine

OUTPUT=RUNS/'composed_v15_full_replay_20261126'
REFERENCES=[RUNS/n for n in ('parent_initialization_v14_replay_20261126',
    'composed_v13_followup_replay_20261126','composed_v9_verified_replay_20261120')]


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_output')
    core=binding();settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings)
    pairs=read(RUNS/'analysis_v3_vs_first70_20261119/pairs.json')
    expected={r['component']:r['current_offline_passed'] for r in read(RUNS/'composed_v9_scope_review_20261120/comparison.json')}
    inputs=read(RUNS/'analysis_v3_vs_first70_20261119/input_sha256.json')
    for folder in REFERENCES:
        for line in (folder/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            digest,name=line.split('  ',1);inputs[str((folder/name).relative_to(RUNS))]=digest
    refs={p['component']:next(root for root in REFERENCES if (root/p['new']['sample_id']/'result.json').is_file()) for p in pairs}
    for name,root in refs.items():
        row=next(p['new'] for p in pairs if p['component']==name)
        expected[name]=read(root/row['sample_id']/'result.json').get('effective_passed',False) if root!=REFERENCES[-1] else expected[name]
    def integrity():
        for name,digest in inputs.items():
            if hashed(RUNS/name)!=digest:raise ValueError('historical_file_changed:'+name)
    integrity()
    write_once(OUTPUT/'protocol.json',{'scope':'full70_frozen_development_replay_NOT_fresh_generation',
        'model_calls':0,'cloud_database_access':False,'browser_captures':'fresh_no_reuse','rows':len(pairs),
        'browser_workers':1,'max_proposals_per_case':3,'threshold_or_budget_changed':False,
        'implementation_sha256':core,'engine':verify_engine(settings.repository_root),
        'reference_by_component':{name:str(root.relative_to(RUNS)) for name,root in refs.items()},
        'recorded_reference_pass_by_component':expected,'reference_passes_sum_is_NOT_current_passrate':True,
        'all_historical_input_sha256':inputs,'script_sha256':hashed(Path(__file__)),
        'replay_helper_sha256':hashed(Path(__import__('replay_sequential_v9_verified').__file__)),
        'helper_metadata_note':'raw v8-named fields refer to the explicitly selected per-component accepted parent'})
    for name in core:write_once(OUTPUT/'implementation'/name,(PROJECT/name).read_bytes().decode('utf-8'))
    results=[]
    for pair in pairs:
        name=pair['component']
        try:
            r=replay(pair,OUTPUT,refs[name],settings,runtime)
        except Exception as error:
            r={'component':name,'sample_id':pair['new']['sample_id'],'status':'replay_error',
                'error':str(error),'effective_passed':False}
            write_once(OUTPUT/r['sample_id']/'error.json',r)
        r['recorded_reference_passed']=expected[name];r['explicit_reference']=str(refs[name].relative_to(RUNS))
        results.append(r)
        # Durable progress never edits prior rows or a historical batch.
        write_once(OUTPUT/'progress'/f'{len(results):03d}.json',r)
        print(json.dumps({'completed':len(results),'component':name,'status':r['status'],
            'passed':r['effective_passed'],'steps':len(r.get('steps',[])),
            'codes':r.get('effective_codes'), 'error':r.get('error')},ensure_ascii=True),flush=True)
    if binding()!=core:raise ValueError('implementation_changed_during_replay')
    integrity();write_once(OUTPUT/'results.json',results)
    summary={'scope':'full70_frozen_development_NOT_fresh_model_rate','cases':len(results),'model_calls':0,
        'cloud_database_access':False,'effective_passed':sum(r['effective_passed'] for r in results),
        'fresh_baseline_passed':sum(bool(r.get('fresh_baseline_passed')) for r in results),
        'recorded_reference_passes':sum(expected.values()),
        'reference_pass_now_failed':[r['component'] for r in results if expected[r['component']] and not r['effective_passed']],
        'newly_passing':[r['component'] for r in results if not expected[r['component']] and r['effective_passed']],
        'statuses':dict(Counter(r['status'] for r in results)),
        'remaining_codes':dict(Counter(c for r in results if not r['effective_passed'] for c in r.get('effective_codes',[]))),
        'historical_files_verified_unchanged':len(inputs),'implementation_unchanged':True,
        'real_model_v3_passes_unchanged':15,'first_mixed70_passes_unchanged':12,
        'unknown_model_outcome_not_retried':True}
    write_once(OUTPUT/'summary.json',summary)
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)


if __name__=='__main__':main()
