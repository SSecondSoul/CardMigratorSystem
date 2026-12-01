"""Freeze source-vs-frozen-SSM option shadowing evidence across all v5 samples."""
from collections import Counter
import json
from pathlib import Path
import subprocess
from analyze_coverage import RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding
from card_migration_system.adapters.ssm import _environment


def main():
    batch=RUNS/'real_system_experiment70_v5_20261128';out=RUNS/'source_options_v20_audit_20261129'
    if out.exists():
        raise ValueError('immutable_output_required')
    core=binding();requests=[];inputs={}
    for sample in read(batch/'samples.json'):
        source=batch/sample['frozen_vue'];ssm=batch/'samples'/sample['slug']/'artifacts/ssm.json'
        if hashed(source)!=sample['vue_sha256']:
            raise ValueError('frozen_source_changed')
        inputs[source.relative_to(RUNS).as_posix()]=hashed(source)
        inputs[ssm.relative_to(RUNS).as_posix()]=hashed(ssm)
        requests.append({'id':sample['id'],'component':sample['component_name'],'source':source.read_bytes().decode('utf-8'),
            'frozen_methods':[m['name'] for m in read(ssm)['ssm']['script']['options']['methods']]})
    script=Path(__file__).with_suffix('.cjs')
    process=subprocess.run(['node',str(script),str(PROJECT/'engine')],input=json.dumps(requests).encode(),
        capture_output=True,timeout=60,env=_environment(),check=True)
    rows=json.loads(process.stdout)
    if binding()!=core:
        raise ValueError('core_changed_during_source_audit')
    for relative,digest in inputs.items():
        if hashed(RUNS/relative)!=digest:
            raise ValueError('historical_input_changed_during_source_audit')
    report={'scope':'source_AST_option_shadowing_audit_not_new_model_rate','samples':len(rows),
        'duplicate_option_samples':[r['sample_id'] for r in rows if r['duplicate_options']],
        'missing_active_method_samples':[r['sample_id'] for r in rows if r['missing_active_methods']],
        'shadowed_method_samples':[r['sample_id'] for r in rows if r['shadowed_methods_in_frozen_ssm']],
        'duplicate_option_names':dict(Counter(p['name'] for r in rows for p in r['duplicate_options'])),
        'historical_files_unchanged':len(inputs),'real_model_calls':0,'cloud_database_access':False,
        'source_program_executed':False,'production_modified':False}
    write_once(out/'protocol.json',{'implementation_sha256':core,'inputs_sha256':inputs,
        'script_sha256':hashed(Path(__file__)),'node_auditor_sha256':hashed(script),'no_source_execution':True})
    write_once(out/'auditor.cjs',script.read_text(encoding='utf-8'))
    write_once(out/'rows.json',rows);write_once(out/'summary.json',report)
    write_once(out/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(out).as_posix()+'\n' for p in sorted(out.rglob('*')) if p.is_file()))
    print(json.dumps(report,ensure_ascii=True),flush=True)


if __name__=='__main__':
    main()
