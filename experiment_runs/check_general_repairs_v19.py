"""Related v1-v19 protections under one frozen current implementation."""
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
from pathlib import Path
from analyze_coverage import ROOT, RUNS, read, write_once, hashed, inside
from replay_general_repairs_v3 import binding
from check_general_repairs_v18_codec import MODULES as PREVIOUS
import check_general_repairs_v11 as helper

MODULES = (*PREVIOUS, 'test_native_fidelity_v19')
DEST = ROOT / 'migration_system/docs/verification/2026-11-29_full_v19_native'


def main():
    if DEST.exists():
        raise ValueError('immutable_output_required')
    core = binding()
    focused = RUNS / 'native_fidelity_v19_verified_20261129'
    for line in (focused / 'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
        digest, relative = line.split('  ', 1)
        if hashed(inside(focused / relative, focused)) != digest:
            raise ValueError('focused_changed')
    report = read(focused / 'summary.json')
    if not report['successful'] or report['implementation_sha256'] != core:
        raise ValueError('same_core_native_focused_required')
    tests = {n:hashed(ROOT / 'migration_system/tests' / (n + '.py')) for n in MODULES}
    write_once(DEST / 'protocol.json', {'scope':'related_full_suite_not_fresh_model_rate',
        'module_count':len(MODULES), 'implementation_sha256':core,'test_sha256':tests,
        'workers':1,'module_timeout_seconds':480,'model_calls':0,'cloud_database_access':False,
        'focused_manifest_sha256':hashed(focused / 'SHA256SUMS.txt'),
        'native_initial_harness_correction_preserved':True,
        'initialization_v8_test_change':'policy version v8 to v9; behavior assertions unchanged',
        'script_sha256':hashed(Path(__file__)),'helper_sha256':hashed(Path(helper.__file__))})
    for name in core:
        write_once(DEST / 'implementation' / name,(ROOT / 'migration_system' / name).read_bytes().decode('utf-8'))
    for name in MODULES:
        write_once(DEST / 'tests' / (name + '.py'),(ROOT / 'migration_system/tests' / (name + '.py')).read_text(encoding='utf-8'))
    helper.DEST = DEST
    results=[]
    with ThreadPoolExecutor(max_workers=1) as pool:
        for future in as_completed([pool.submit(helper.run,n) for n in MODULES]):
            results.append(future.result())
    if core != binding() or tests != {n:hashed(ROOT / 'migration_system/tests' / (n + '.py')) for n in MODULES}:
        raise ValueError('core_or_tests_changed_during_suite')
    results.sort(key=lambda r:MODULES.index(r['module']))
    summary={'successful':all(r['exit_code']==0 for r in results),'tests_run':sum(r['tests_run'] for r in results),
        'module_results':results,'implementation_sha256':core,'model_calls':0,'cloud_database_access':False}
    write_once(DEST / 'test-results.json',summary)
    write_once(DEST / 'SHA256SUMS.txt',''.join(hashed(p)+'  '+p.relative_to(DEST).as_posix()+'\n' for p in sorted(DEST.rglob('*')) if p.is_file()))
    print(json.dumps({k:v for k,v in summary.items() if k not in ('module_results','implementation_sha256')},ensure_ascii=True),flush=True)
    return 0 if summary['successful'] else 1


if __name__=='__main__':
    raise SystemExit(main())
