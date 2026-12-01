"""Check all 70 frozen sources under the v19 and v20 AST parser programs."""
import json
from pathlib import Path
import subprocess
from analyze_coverage import ROOT,RUNS,read,write_once,hashed
from replay_general_repairs_v3 import PROJECT,binding
from card_migration_system.adapters.ssm import _environment


def main():
    out=RUNS/'source_parser_v20_differential_20261129'
    if out.exists():
        raise ValueError('immutable_output_required')
    baseline=PROJECT/'docs/verification/2026-11-29_full_v19_coordinated'
    old=baseline/'implementation/engine/SSM/extractors/parse_sfc.cjs'
    new=PROJECT/'engine/SSM/extractors/parse_sfc.cjs'
    if not read(baseline/'test-results.json')['successful'] or hashed(old)!=read(baseline/'protocol.json')['implementation_sha256']['engine/SSM/extractors/parse_sfc.cjs']:
        raise ValueError('verified_v19_parser_baseline_required')
    core=binding();batch=RUNS/'real_system_experiment70_v5_20261128';requests=[];inputs={}
    for sample in read(batch/'samples.json'):
        source=batch/sample['frozen_vue']
        if hashed(source)!=sample['vue_sha256']:
            raise ValueError('frozen_source_changed')
        inputs[source.relative_to(RUNS).as_posix()]=hashed(source)
        requests.append({'id':sample['id'],'filename':Path(sample['frozen_vue']).name,
            'source_sha256':sample['vue_sha256'],'source':source.read_bytes().decode('utf-8')})
    script=Path(__file__).with_suffix('.cjs')
    process=subprocess.run(['node',str(script),str(PROJECT/'engine'),str(old),str(new)],
        input=json.dumps(requests).encode(),capture_output=True,check=True,timeout=120,env=_environment())
    result=json.loads(process.stdout)
    if binding()!=core or any(hashed(RUNS/p)!=v for p,v in inputs.items()):
        raise ValueError('core_or_historical_sources_changed_during_comparison')
    changed=[r['sample_id'] for r in result['rows'] if r['changed']]
    report={'scope':'trusted_parser_differential_not_runtime_or_model_rate','sources':len(result['rows']),
        'changed_sources':changed,'unchanged_sources':sum(not r['changed'] for r in result['rows']),
        'all_original_source_blocks_preserved':all(r['source_blocks_identical'] for r in result['rows']),
        'no_uploaded_source_executed':True,'real_model_calls':0,'cloud_database_access':False,
        'expected_changed_source_only':changed==['TodoList']}
    write_once(out/'protocol.json',{'implementation_sha256':core,'inputs_sha256':inputs,'old_parser_sha256':hashed(old),
        'new_parser_sha256':hashed(new),'script_sha256':hashed(Path(__file__)),'node_runner_sha256':hashed(script),
        'same_installed_parser_dependencies':True,'uploaded_scripts_passed_as_stdin_data_not_VM_program':True})
    write_once(out/'before-parser.cjs',old.read_bytes().decode('utf-8'))
    write_once(out/'after-parser.cjs',new.read_bytes().decode('utf-8'))
    write_once(out/'runner.cjs',script.read_text(encoding='utf-8'))
    write_once(out/'rows.json',result['rows']);write_once(out/'changed-details.json',result['details']);write_once(out/'summary.json',report)
    write_once(out/'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(out).as_posix()+'\n' for p in sorted(out.rglob('*')) if p.is_file()))
    print(json.dumps(report,ensure_ascii=True),flush=True)
    return 0 if report['expected_changed_source_only'] and report['all_original_source_blocks_preserved'] else 1


if __name__=='__main__':
    raise SystemExit(main())
