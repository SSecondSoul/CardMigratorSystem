"""Offline CSS-ownership experiment; preserves all real model evidence."""
import argparse
import base64
import json
import sys
from pathlib import Path
from replay_general_repairs_v3 import binding,evaluate
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from repair_v7_corpus import DEST,inventory
from analyze_coverage import read,hashed,write_once
from verify_heartbeat_recovery_v1 import seal
from card_migration_system.adapters.browser import BrowserEvaluator
from card_migration_system.adapters.legacy_checks import legacy_stage
from card_migration_system.config import load_settings
from card_migration_system.runtime import profile
from card_migration_system.stages.normalization import normalize_proposal
from card_migration_system.stages.dom_comparison import compare_dom
sys.path.insert(0,str(SYSTEM/'tests'))
from test_scoped_css_ownership_staging_v34 import propose


def main():
    p=argparse.ArgumentParser();p.add_argument('phase');args=p.parse_args()
    if not args.phase.replace('_','').isalnum():raise ValueError('invalid_phase')
    out=DEST/args.phase
    if out.exists():raise ValueError('immutable_phase_exists')
    core=binding();rows,history=inventory()
    if history!=read(DEST/'before/input_sha256.json'):raise ValueError('historical_input_changed')
    extras={name:hashed(ROOT/name) for name in ('experiment_runs/v34_scoped_css_stage.mjs',
        'migration_system/tests/test_scoped_css_ownership_staging_v34.py','experiment_runs/replay_scoped_css_v34.py')}
    write_once(out/'protocol.json',dict(implementation_sha256=core,extra_source_sha256=extras,
        model_calls=0,cloud_database_access=False,scope='offline_generated_css_ownership_not_new_model_batch'))
    for name in extras:write_bytes(out/'extra-sources'/name,(ROOT/name).read_bytes())
    settings=load_settings(project_root=SYSTEM,environ={});runtime=profile(settings);results=[]
    for name in ('TaskManager','MonitoringDashboard','analytics_dashboard'):
        row=next(r for r in rows if r['sample']['id']==name)
        source=(ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']).read_text(encoding='utf8')
        baseline=DEST/'full_known_corpus_gate_v30'/name
        code=(baseline/'candidate.san').read_text(encoding='utf8')
        artifact=ROOT/row['folder']/'artifacts';ssm=read(artifact/'ssm.json')['ssm'];request=read(artifact/'request.json')['request']
        normalized=normalize_proposal(settings,legacy_stage,BrowserEvaluator(settings,runtime),source,code,ssm,
            read(baseline/'result.json')['assessment'],prefer_runtime_recovery=False)
        proposal=propose(source,normalized['code'])
        if not proposal['edits']:raise ValueError('expected_generated_scope_loss_not_detected')
        folder=out/name;candidate=proposal['code'];write_bytes(folder/'candidate.san',candidate.encode())
        write_once(folder/'edits.json',proposal['edits'])
        static=legacy_stage(settings.repository_root,'validate',source=source,code=candidate,ssm=ssm)
        write_once(folder/'static.json',static)
        assessment,raw=evaluate(settings,runtime,source,candidate,ssm,
            {k:request[k] for k in ('props','actions','thresholds')},static)
        if raw.get('status')!='completed':raise ValueError('offline_browser_blocked')
        for side in ('vue','san'):
            write_bytes(folder/(side+'.png'),base64.b64decode(raw[side].pop('png')))
        write_once(folder/'browser.json',raw);write_once(folder/'assessment.json',assessment)
        before=read(baseline/'browser.json')
        result=dict(sample_id=name,scope_edits=len(proposal['edits']),
            baseline_image={k:before['image'][k] for k in ('ssim','different_pixel_ratio')},
            current_image={k:raw['image'][k] for k in ('ssim','different_pixel_ratio')},
            raw_dom=compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])['raw_metric'],
            dimensions=assessment.get('dimensions'),static_codes=sorted({e['code'] for e in static['validation_errors']}),
            target_scope_attributes_not_yet_projected_from_template_ast=True)
        write_once(folder/'result.json',result);results.append(result);print(json.dumps(result),flush=True)
    if core!=binding() or inventory()[1]!=history or any(hashed(ROOT/name)!=sha for name,sha in extras.items()):
        raise ValueError('implementation_or_inputs_changed')
    write_once(out/'summary.json',dict(records=len(results),model_calls=0,cloud_database_access=False,
        historical_evidence_unchanged=True,production_admission=False,results=results))
    seal(out)


if __name__=='__main__':main()
