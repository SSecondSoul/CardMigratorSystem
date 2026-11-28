"""Parser-only coverage audit of 70 frozen accepted parents, NOT a pass rate."""
import json
from pathlib import Path
from hashlib import sha256
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import binding,PROJECT
from card_migration_system.adapters.syntax import target_syntax
from card_migration_system.config import load_settings

OUTPUT=RUNS/'normalization_70_v13_audit_20261126'
LATEST=RUNS/'composed_v13_followup_replay_20261126'
BASE=RUNS/'composed_v9_verified_replay_20261120'


def main():
    if OUTPUT.exists():raise ValueError('choose_new_immutable_audit')
    core=binding();settings=load_settings(project_root=PROJECT,environ={});results=[];inputs={}
    rows=[p['new'] for p in read(RUNS/'analysis_v3_vs_first70_20261119/pairs.json')]
    write_once(OUTPUT/'protocol.json',{'scope':'syntax_only_70_frozen_parents_NOT_browser_evaluation_or_fresh_generation',
        'model_calls':0,'cloud_database_access':False,'implementation_sha256':core,'script_sha256':hashed(Path(__file__)),
        'parents':'six_latest_v13_effective_else_v9_main_effective_hash_verified_never_rejected',
        'rows':len(rows),'whole70_passrate':'not_measured'})
    for row in rows:
        folder=(LATEST if (LATEST/row['sample_id']/'result.json').is_file() else BASE)/row['sample_id']
        previous=read(folder/'result.json');r={'component':row['component'],'sample_id':row['sample_id'],'parent_directory':str(folder.relative_to(RUNS))}
        if not previous.get('effective_sha256'):
            r['status']='no_complete_accepted_code_unknown_model_outcome_not_retried';results.append(r);continue
        parent=folder/'effective.san'
        if hashed(parent)!=previous['effective_sha256']:raise ValueError('effective_parent_hash_mismatch')
        source=next((RUNS/row['batch']/'inputs'/(RUNS/row['report']).parent.name).glob('*.vue'))
        if hashed(source)!=row['source_sha256']:raise ValueError('source_hash_mismatch')
        inputs[str(source.relative_to(RUNS))]=hashed(source);inputs[str(parent.relative_to(RUNS))]=hashed(parent)
        code=parent.read_bytes().decode('utf-8');result=target_syntax(settings,source.read_bytes().decode('utf-8'),code,normalize=True)
        r.update(status='syntax_assessed_only',parent_sha256=hashed(parent),syntax_before=result['before']['status'],
            syntax_after=result['after']['status'],changes=result['changes'],candidate_sha256=sha256(result['code'].encode()).hexdigest(),
            changed=result['code']!=code,browser_quality='not_run')
        if r['changed']:write_once(OUTPUT/row['sample_id']/'proposal.san',result['code'])
        write_once(OUTPUT/row['sample_id']/'result.json',r);results.append(r)
    if binding()!=core:raise ValueError('implementation_changed_during_audit')
    for name,digest in inputs.items():
        if hashed(RUNS/name)!=digest:raise ValueError('historical_input_changed')
    summary={'scope':'syntax_only_NOT_migration_pass_rate','cases':len(results),'assessed':sum(r['status']=='syntax_assessed_only' for r in results),
        'changed_components':[r['component'] for r in results if r.get('changed')],
        'remaining_syntax_failures':[r['component'] for r in results if r.get('syntax_after')=='fail'],
        'model_calls':0,'cloud_database_access':False,'browser_quality':'not_run','historical_inputs_unchanged':True}
    write_once(OUTPUT/'inputs_sha256.json',inputs);write_once(OUTPUT/'results.json',results);write_once(OUTPUT/'summary.json',summary)
    write_once(OUTPUT/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(OUTPUT).as_posix()+'\n' for p in sorted(OUTPUT.rglob('*')) if p.is_file()))
    print(json.dumps(summary,ensure_ascii=True),flush=True)


if __name__=='__main__':main()
