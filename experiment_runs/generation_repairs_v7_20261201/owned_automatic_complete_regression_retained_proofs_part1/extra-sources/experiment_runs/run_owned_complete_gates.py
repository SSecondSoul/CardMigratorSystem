"""Run the complete recorded generation-repair regression on one frozen core.

No database/model access. The module union is fixed before execution, not
selected after observing outcomes. Every executed case must have a terminal
passing line; no skips, duplicates or partial receipts are accepted.
"""
import argparse
import json
import re
import subprocess
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor,as_completed
from pathlib import Path
from analyze_coverage import hashed, read, write_once
from repair_v7_corpus import DEST, inventory
from replay_general_repairs_v3 import binding
from run_experiment import ROOT, SYSTEM
from verify_heartbeat_recovery_v1 import seal


def flatten(suite):
    for value in suite:
        if isinstance(value,unittest.TestSuite):yield from flatten(value)
        else:yield value.id()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('phase');args=parser.parse_args()
    if not args.phase.replace('_','').isalnum():raise ValueError('invalid_phase')
    out=DEST/args.phase
    if out.exists():raise ValueError('immutable_phase_exists')
    modules=set();extra=set()
    for path in sorted(DEST.glob('*/protocol.json')):
        protocol=read(path)
        modules.update(protocol.get('test_sha256',{}))
        extra.update(protocol.get('extra_source_sha256',{}))
    modules=sorted(modules)
    sys.path.insert(0,str(SYSTEM/'tests'))
    ids=list(flatten(unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(m) for m in modules)))
    if len(ids)!=len(set(ids)) or any('_FailedTest' in name for name in ids):
        raise ValueError('duplicate_or_unavailable_test_case')
    core=binding();historical=inventory()[1]
    extra.update(p.relative_to(ROOT).as_posix() for p in (ROOT/'experiment_runs').glob('v*stage.*') if p.is_file())
    extra.add(Path(__file__).relative_to(ROOT).as_posix())
    extras={name:hashed(ROOT/name) for name in sorted(extra)}
    partitions=[modules[index::4] for index in range(4)]
    write_once(out/'protocol.json',{'implementation_sha256':core,'modules':modules,
        'case_ids':ids,'partitions':partitions,'extra_source_sha256':extras,
        'partition_workers':2,'fail_fast':False,
        'historical_sha256':historical,'model_calls':0,'cloud_database_access':False})
    results=[]
    def execute(index,selected):
        phase=args.phase+'_part'+str(index)
        command=[sys.executable,str(ROOT/'experiment_runs/capture_generation_v7_tests.py'),phase,*selected]
        for name in extras:command.extend(['--extra-source',name])
        process=subprocess.run(command,cwd=ROOT)
        receipt=read(DEST/phase/'result.json')
        print(json.dumps({'phase':phase,**receipt}),flush=True)
        return {'phase':phase,'process_returncode':process.returncode,**receipt}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in as_completed([pool.submit(execute,index,selected) for index,selected in enumerate(partitions,1)]):
            results.append(future.result())
    results.sort(key=lambda row:row['phase'])
    if any(row['process_returncode'] or not row['successful'] for row in results):
        write_once(out/'result.json',{'successful':False,'partitions':results,
            'all_partitions_terminal':True,'new70_started':False})
        seal(out);return 1
    completed=[]
    for row,selected in zip(results,partitions):
        log=(DEST/row['phase']/'test.log').read_text(encoding='utf8')
        actual=re.findall(r'^\S+ \(([^)]+)\) \.\.\. ok$',log,re.M)
        expected=list(flatten(unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(m) for m in selected)))
        if len(actual)!=row['tests_run'] or set(actual)!=set(expected):raise ValueError('exact_execution_coverage_missing')
        completed.extend(actual)
    if len(completed)!=len(ids) or set(completed)!=set(ids):raise ValueError('incomplete_case_union')
    if core!=binding() or inventory()[1]!=historical or any(hashed(ROOT/p)!=sha for p,sha in extras.items()):
        raise ValueError('core_or_evidence_changed')
    write_once(out/'result.json',{'successful':True,'modules':len(modules),'tests_run':len(ids),
        'partitions':results,'model_calls':0,'cloud_database_access':False,
        'historical_evidence_unchanged':True,'new70_started':False})
    seal(out)
    print(json.dumps({'successful':True,'modules':len(modules),'tests_run':len(ids),'new70_started':False}),flush=True)
    return 0


if __name__=='__main__':sys.exit(main())
