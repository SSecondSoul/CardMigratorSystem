"""Retain raw native-action differences; never normalize away mismatches."""
import json
import sys
from pathlib import Path
from analyze_coverage import read,write_once
from replay_general_repairs_v3 import PROJECT,ROOT,binding
from repair_v7_corpus import DEST,inventory
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.stages.dom_comparison import compare_dom


def main():
    phase=sys.argv[1]
    if not phase.replace('_','').isalnum():raise ValueError('invalid_phase')
    output=DEST/phase
    if output.exists():raise ValueError('immutable_phase_exists')
    core=binding();historical=inventory()[1]
    write_once(output/'protocol.json',{'implementation_sha256':core,'model_calls':0,'cloud_database_access':False})
    row=next(row for row in read(DEST/'before/corpus.json') if row['sample']['id']=='MonitoringDashboard')
    source=(ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_bytes().decode('utf8')
    target=(DEST/'full_known_corpus_gate_v88/MonitoringDashboard/candidate.san').read_bytes().decode('utf8')
    settings=load_settings(project_root=PROJECT,environ={});browser=BrowserEvaluator(settings,profile(settings))
    candidate=browser.normalize_owned(source,target)
    if not candidate['changed']:raise ValueError('proposal_required')
    write_once(output/'candidate.san',candidate['code'])
    actions=[{'name':'acknowledge-first-alert','type':'click','selector':'.alert-list .alert-btn:not(.resolve)'},
        {'name':'resolve-first-alert','type':'click','selector':'.alert-list .alert-btn.resolve'}]
    raw=browser.evaluate(source,candidate['code'],{},actions)
    for side in ('vue','san'):raw[side].pop('png',None)
    write_once(output/'browser.json',raw)
    results=[]
    for a,b in zip(raw['vue']['snapshots'],raw['san']['snapshots']):
        comparison=compare_dom(a['dom'],b['dom'])
        results.append({'name':a['name'],**comparison})
    if core!=binding() or historical!=inventory()[1]:raise ValueError('core_or_evidence_changed')
    write_once(output/'summary.json',{'results':results,'errors':{s:raw[s]['errors'] for s in ('vue','san')},
        'warnings':{s:raw[s]['warnings'] for s in ('vue','san')},'model_calls':0,'cloud_database_access':False})
    print(json.dumps({'results':results,'errors':{s:raw[s]['errors'] for s in ('vue','san')}}))


if __name__=='__main__':main()
