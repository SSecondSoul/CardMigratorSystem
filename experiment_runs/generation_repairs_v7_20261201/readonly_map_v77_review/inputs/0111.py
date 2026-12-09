"""Freeze actual map repair and aligned raw geometry; never relabel old runs."""
import base64
import json
import subprocess
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration_system/tests'))
from test_seed_epoch_inputs_v72 import evaluate
from card_migration_system.stages.dom_comparison import compare_dom
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def polygons(node):
    found=[node['attributes']['points']] if node.get('tag')=='polygon' and 'points' in node.get('attributes',{}) else []
    return found+[value for child in node.get('children',[]) for value in polygons(child)]


def main():
    out=DEST/'readonly_map_v77_actual_geometry'
    if out.exists():raise ValueError('immutable_probe_exists')
    core=binding()
    row=next(r for r in read(DEST/'before/corpus.json') if r['sample']['id']=='MonitoringDashboard')
    source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']
    target_path=DEST/'frontend_v68_remaining_three/MonitoringDashboard/candidate.san'
    source=source_path.read_text(encoding='utf8');target=target_path.read_text(encoding='utf8')
    engine=SYSTEM/'engine/migration_pipeline/utils/source_existing_computed_semantics.cjs'
    program="const p=JSON.parse(require('fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify(require(process.argv[1]).run(p.source,p.code,p.repair)))"
    def inspect(code,repair):
        proc=subprocess.run(['node','-e',program,str(engine)],input=json.dumps(dict(source=source,code=code,repair=repair)),
            text=True,encoding='utf8',capture_output=True,check=True,timeout=40)
        return json.loads(proc.stdout)
    proposal=inspect(target,True);checked=inspect(proposal['code'],False)
    edits=[e for e in proposal['edits'] if e['rule']=='source_existing_readonly_map_projection_v76']
    if len(edits)!=1 or checked['edits'] or not any(p['name']=='areaPoints' and p['landed'] for p in checked['proofs']):
        raise ValueError('complete_map_repair_postcondition_required')
    write_once(out/'protocol.json',{'implementation_sha256':core,'source_sha256':hashed(source_path),'target_sha256':hashed(target_path),
        'probe_sha256':hashed(Path(__file__)),'input_stage_sha256':hashed(ROOT/'experiment_runs/v72_seed_epoch_inputs_stage.mjs'),
        'input_driver_sha256':hashed(ROOT/'migration_system/tests/test_seed_epoch_inputs_v72.py'),
        'model_calls':0,'cloud_database_access':False,'runtime_input_alignment_staging_only':True,'historical_results_relabelled':False})
    write_bytes(out/'candidate.san',proposal.pop('code').encode('utf8'))
    candidate=(out/'candidate.san').read_text(encoding='utf8')
    checked.pop('code');write_once(out/'proposal.json',proposal);write_once(out/'inspection.json',checked)
    results={}
    for label,code in [('before',target),('after',candidate)]:
        raw=evaluate(source,code)
        for side in ('vue','san'):write_bytes(out/label/(side+'.png'),base64.b64decode(raw[side].pop('png')))
        heatmap=raw['image'].pop('heatmap',None)
        if heatmap:write_bytes(out/label/'heatmap.png',base64.b64decode(heatmap.split(',')[-1]))
        comparison=compare_dom(raw['vue']['snapshots'][0]['dom'],raw['san']['snapshots'][0]['dom'])
        geometry={side:polygons(raw[side]['snapshots'][0]['dom']) for side in ('vue','san')}
        result={'raw_dom':comparison['raw_metric'],'image':raw['image'],
            'polygon_count':{side:len(value) for side,value in geometry.items()},
            'all_polygon_points_equal':geometry['vue']==geometry['san'],
            'errors':{side:raw[side]['errors'] for side in ('vue','san')}}
        write_once(out/label/'browser.json',raw);write_once(out/label/'dom-comparison.json',comparison)
        write_once(out/label/'geometry.json',geometry);results[label]=result
        print(json.dumps({'phase':label,**result},ensure_ascii=True),flush=True)
    if results['before']['all_polygon_points_equal'] or not results['after']['all_polygon_points_equal']:
        raise ValueError('actual_geometry_before_after_control_failed')
    if core!=binding():raise ValueError('implementation_changed')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('originals_changed')
    write_once(out/'summary.json',{'results':results,'core_unchanged':True,'originals_unchanged':True,'new70_started':False,
        'model_calls':0,'cloud_database_access':False,'quality_pass_claimed':False,
        'limits':['Aligned seed/epoch is staging only; native timers and independent elapsed milliseconds remain.',
                  'No waiver of deep-watch, shared-record or unrelated structural findings.']})
    seal(out)


if __name__=='__main__':main()
