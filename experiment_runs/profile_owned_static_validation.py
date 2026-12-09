"""Time real static helpers without credentials, models or the DB.

Runs the worker directly to diagnose which existing analysis consumes its outer
90-second budget. Does not increase production timeouts or hide failed checks.
"""
import contextlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import time
from analyze_coverage import read,write_once,hashed
from replay_general_repairs_v3 import ROOT,PROJECT,binding
from repair_v7_corpus import DEST


def main():
    output=DEST/(sys.argv[1] if len(sys.argv)>1 else 'owned_static_helper_profile')
    if output.exists():raise ValueError('immutable_phase_exists')
    core=binding()
    row=next(row for row in read(DEST/'before/corpus.json') if row['sample']['id']=='TaskManager')
    source=(ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_bytes().decode('utf8')
    code=(DEST/'packaged_owner_alternative_static_contract/TaskManager/candidate.san').read_bytes().decode('utf8')
    ssm=read(ROOT/row['folder']/'artifacts/ssm.json')['ssm']
    write_once(output/'protocol.json',dict(implementation_sha256=core,model_calls=0,cloud_database_access=False,
        source_sha256=hashed(ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']),
        candidate_sha256=hashed(DEST/'packaged_owner_alternative_static_contract/TaskManager/candidate.san')))
    native=subprocess.run
    timings=[]
    def observed(args,*pos,**kwargs):
        start=time.perf_counter()
        try:return native(args,*pos,**kwargs)
        finally:
            item=dict(helper=Path(args[1]).name if len(args)>1 else Path(args[0]).name,
                      elapsed_seconds=round(time.perf_counter()-start,3))
            timings.append(item)
            print(json.dumps(item),file=terminal,flush=True)
    terminal=sys.stdout
    worker=PROJECT/'src/card_migration_system/adapters/legacy_worker.py'
    original_stdin,original_argv=sys.stdin,sys.argv
    stream=io.TextIOWrapper(io.BytesIO(json.dumps(dict(action='validate',source=source,code=code,ssm=ssm)).encode()))
    captured=io.StringIO()
    start=time.perf_counter()
    subprocess.run=observed
    try:
        sys.stdin=stream;sys.argv=[str(worker),str(PROJECT/'engine')]
        with contextlib.redirect_stdout(captured):runpy.run_path(str(worker),run_name='__main__')
    finally:
        subprocess.run=native;sys.stdin=original_stdin;sys.argv=original_argv
        write_once(output/'timings.json',timings)
    result=json.loads(captured.getvalue())['result']
    write_once(output/'result.json',result)
    write_once(output/'summary.json',dict(elapsed_seconds=round(time.perf_counter()-start,3),
        helper_seconds=sum(p['elapsed_seconds'] for p in timings),validation_passed=result['validation_passed'],
        codes=sorted({p['code'] for p in result['validation_errors']}),implementation_unchanged=core==binding(),
        model_calls=0,cloud_database_access=False))
    print(json.dumps(read(output/'summary.json')),flush=True)


if __name__=='__main__':main()
