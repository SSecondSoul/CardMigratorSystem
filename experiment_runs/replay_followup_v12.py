"""Fresh current browser checks of six effective v11 parents; no model or DB."""
import json
from pathlib import Path
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding,PROJECT
from replay_sequential_v9_verified import replay
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.engine import verify_engine

OUTPUT=RUNS/'composed_v12_followup_replay_20261126'
REFERENCE=RUNS/'composed_v11_followup_verified_replay_20261120'


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_output')
    core=binding();settings=load_settings(project_root=PROJECT,environ={});runtime=profile(settings)
    entries={p:d for d,p in (l.split('  ',1) for l in (REFERENCE/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines())}
    history=read(REFERENCE/'protocol.json')['historical_input_sha256']
    def integrity():
        for root,files in ((REFERENCE,entries),(RUNS,history)):
            for name,digest in files.items():
                if hashed(root/name)!=digest:raise ValueError('frozen_input_changed:'+name)
    integrity()
    prior=read(REFERENCE/'results.json');pairs={p['component']:p for p in read(RUNS/'analysis_v3_vs_first70_20261119/pairs.json')}
    write_once(OUTPUT/'protocol.json',{'scope':'six_frozen_v11_effective_parents_NOT_new_generation_or_full70_passrate',
        'model_calls':0,'cloud_database_access':False,'browser_captures':'fresh_no_reuse','rows':len(prior),
        'max_proposals_per_case':3,'threshold_or_budget_changed':False,'implementation_sha256':core,
        'reference_files_sha256':entries,'historical_input_sha256':history,'engine':verify_engine(settings.repository_root),
        'script_sha256':hashed(Path(__file__)),'replay_helper_sha256':hashed(Path(__import__('replay_sequential_v9_verified').__file__)),
        'helper_metadata_note':'helper fields named v8 refer here to v11 reference; original label retained, explicit reference governs provenance'})
    for name in core:write_once(OUTPUT/'implementation'/name,(PROJECT/name).read_bytes().decode('utf-8'))
    results=[]
    for old in prior:
        r=replay(pairs[old['component']],OUTPUT,REFERENCE,settings,runtime)
        results.append(r);print(json.dumps({'completed':len(results),'component':r['component'],
            'passed':r['effective_passed'],'steps':len(r['steps']),'codes':r['effective_codes']},ensure_ascii=True),flush=True)
    if binding()!=core:raise ValueError('implementation_changed_during_replay')
    integrity();write_once(OUTPUT/'results.json',results)
    write_once(OUTPUT/'summary.json',{'scope':'six_cases_only_no_full70_current_passrate','cases':len(results),
        'effective_passed':sum(r['effective_passed'] for r in results),'model_calls':0,'cloud_database_access':False,
        'newly_passing':[r['component'] for r in results if r['effective_passed'] and not r['v8_effective_passed']],
        'selected_previous_pass_now_failed':[r['component'] for r in results if not r['effective_passed'] and r['v8_effective_passed']],
        'historical_integrity_verified':True})
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))


if __name__=='__main__':main()
