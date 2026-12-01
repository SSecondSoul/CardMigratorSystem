"""Prove the remaining old artifact's exact transaction with the staged analyzer."""
import json,subprocess
from pathlib import Path
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding

STAGE=RUNS/'staging_v20_guard_20261130'
CHECK=RUNS/'staged_array_guard_v20_20261130'
DEST=RUNS/'staged_historical_guard_v20_20261130'


def main():
    if DEST.exists():raise ValueError('immutable_output_required')
    core=binding();verified=read(CHECK/'summary.json')
    if not verified['successful'] or verified['shipping_implementation_sha256']!=core:
        raise ValueError('same_shipping_staged_compatibility_required')
    stage_hash={p.name:hashed(p) for p in STAGE.iterdir() if p.is_file()}
    if stage_hash!=verified['staged_sha256']:raise ValueError('staged_bytes_changed')
    batch=RUNS/'real_system_experiment70_v1_20261118';sample=next(s for s in read(batch/'samples.json') if s['id']=='milestone_timeline')
    source_path=batch/sample['frozen_vue'];replay=RUNS/'historical_controls_v20_final_20261129'/batch.name/sample['slug']
    parents=[replay/'parent.san',replay/'effective.san'];inputs={p.relative_to(RUNS).as_posix():hashed(p) for p in [source_path,*parents]}
    write_once(DEST/'protocol.json',{'scope':'staged_exact_historical_static_proof_not_full_quality_or_model_result',
        'shipping_implementation_sha256':core,'staged_sha256':stage_hash,'input_sha256':inputs,
        'staged_compatibility_manifest_sha256':hashed(CHECK/'SHA256SUMS.txt'),
        'script_sha256':hashed(Path(__file__)),'real_model_calls':0,'cloud_database_access':False})
    rows=[]
    for parent in parents:
        code=parent.read_bytes().decode('utf-8')
        process=subprocess.run(['node',str(STAGE/'cli.cjs'),str(STAGE/'source_array_transaction_semantics.cjs'),
            str(PROJECT/'engine/migration_pipeline/utils/source_array_transaction_semantics.cjs')],
            input=json.dumps({'vue':source_path.read_bytes().decode('utf-8'),'code':code,'repair':True}),
            text=True,encoding='utf-8',capture_output=True,check=True,timeout=30)
        result=json.loads(process.stdout)
        write_once(DEST/(parent.stem+'-proof.json'),result)
        row={'parent':parent.name,'findings':result.get('findings'),'changes':result.get('changes'),
            'bytes_unchanged':result.get('code')==code,'single_use_borrowed_proof':any(p.get('single_use_borrowed_alias') for p in result.get('proofs',[])),
            'error':result.get('error')}
        rows.append(row)
    if binding()!=core or any(hashed(RUNS/p)!=digest for p,digest in inputs.items()):raise ValueError('shipping_or_old_inputs_changed')
    success=all(not r['error'] and not r['findings'] and not r['changes'] and r['bytes_unchanged'] and r['single_use_borrowed_proof'] for r in rows)
    write_once(DEST/'summary.json',{'successful':success,'scope':'staged_static_proof_not_production_quality','rows':rows,
        'historical_inputs_unchanged':True,'real_model_calls':0,'cloud_database_access':False})
    write_once(DEST/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({'successful':success,'rows':rows,'real_model_calls':0},ensure_ascii=True),flush=True)
    return 0 if success else 1


if __name__=='__main__':raise SystemExit(main())
