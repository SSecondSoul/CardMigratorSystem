"""Aggregate disjoint full regressions only after exact current-core coverage."""
import argparse
import json
import re
import sys
import unittest
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,SYSTEM
from verify_heartbeat_recovery_v1 import seal


def flatten(suite):
    for test in suite:
        if isinstance(test,unittest.TestSuite):yield from flatten(test)
        else:yield test.id()


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--seal',action='store_true');args=parser.parse_args()
    phases=['composed_v88_part'+str(i) for i in range(1,5)]
    missing=[p for p in phases if not (DEST/p/'result.json').is_file()]
    if missing:
        print(json.dumps({'status':'pending_terminal_receipts','missing_phases':missing,'new70_started':False}));return
    core=binding();expected=set(read(DEST/'composed_tests_v77/protocol.json')['test_sha256'])|{'test_map_contract_fingerprint_v81','test_random_inputs_v88','test_readonly_dependency_trace_v89','test_readonly_dependency_oracle_v89','test_semantic_notice_transport_v90'}
    union=set();records=[];evidence={};sys.path.insert(0,str(SYSTEM/'tests'))
    for phase in phases:
        folder=DEST/phase;protocol=read(folder/'protocol.json');receipt=read(folder/'result.json');modules=set(protocol['test_sha256'])
        if union&modules:raise ValueError('overlapping_test_modules')
        union|=modules
        if protocol['implementation_sha256']!=core:raise ValueError('production_core_changed_since_partition')
        if not receipt['successful'] or receipt['failures'] or receipt['errors']:raise ValueError('non_green_partition:'+phase)
        for name,sha in protocol['test_sha256'].items():
            if hashed(SYSTEM/'tests'/(name+'.py'))!=sha:raise ValueError('test_changed_since_partition:'+name)
        for name,sha in protocol['extra_source_sha256'].items():
            if hashed(ROOT/name)!=sha:raise ValueError('extra_source_changed_since_partition:'+name)
        ids=[]
        for module in sorted(modules):ids.extend(flatten(unittest.defaultTestLoader.loadTestsFromName(module)))
        if len(ids)!=len(set(ids)) or len(ids)!=receipt['tests_run']:raise ValueError('loaded_case_count_mismatch:'+phase)
        log=(folder/'test.log').read_text(encoding='utf8')
        passed=re.findall(r'^\S+ \(([^)]+)\) \.\.\. ok$',log,re.M)
        if len(passed)!=len(ids) or set(passed)!=set(ids):raise ValueError('exact_executed_case_coverage_or_skip_mismatch:'+phase)
        for path in folder.rglob('*'):
            if path.is_file():evidence[path.relative_to(ROOT).as_posix()]=hashed(path)
        records.append({'phase':phase,'modules':len(modules),'tests_run':len(ids),'failures':0,'errors':0,'case_ids':sorted(ids)})
    if union!=expected:raise ValueError('incomplete_full_module_partition')
    summary={'status':'complete_matching_partitioned_regression_passed','partitioned_execution_not_single_uninterrupted_run':True,
        'modules':len(union),'tests_run':sum(r['tests_run'] for r in records),'partitions':records,
        'implementation_sha256':core,'evidence_sha256':evidence,'model_calls':0,'cloud_database_access':False,
        'new70_started':False,'objective_complete':False,'full_known68_replay_separately_required':True}
    if args.seal:
        out=DEST/'composed_v88_full_audit'
        if out.exists():raise ValueError('immutable_audit_exists')
        if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('originals_changed')
        write_once(out/'summary.json',summary);write_once(out/'auditor_sha256.json',{'path':Path(__file__).relative_to(ROOT).as_posix(),'sha256':hashed(Path(__file__))})
        seal(out)
    print(json.dumps({k:v for k,v in summary.items() if k not in ['partitions','implementation_sha256','evidence_sha256']}))


if __name__=='__main__':main()
