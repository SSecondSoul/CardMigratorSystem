"""Archive staged direction/getter evidence separately from the live v14 gate."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    output=DEST/'frontend_v15_v16_staged_review_01'
    if output.exists():raise ValueError('immutable_evidence_exists')
    core=binding();phases=[];files={}
    for phase in ('component_props_v15_direction_staging','computed_helpers_v16_ordinary_data_boundaries'):
        folder=DEST/phase;protocol=read(folder/'protocol.json');receipt=read(folder/'result.json')
        if not receipt['successful'] or receipt['tests_run']!=5:raise ValueError('green_stage_receipt_required')
        if protocol['implementation_sha256']!=core:raise ValueError('stage_core_binding_changed')
        for name,sha in read(folder/'SHA256SUMS.json').items():
            if hashed(folder/name)!=sha:raise ValueError('stage_snapshot_changed')
            files[(folder/name).relative_to(ROOT).as_posix()]=sha
        for name,sha in protocol['extra_source_sha256'].items():
            if hashed(ROOT/name)!=sha:raise ValueError('stage_source_changed')
        phases.append({'phase':phase,'receipt':receipt,'protocol_sha256':hashed(folder/'protocol.json')})
    recorder=Path(__file__).resolve();files[recorder.relative_to(ROOT).as_posix()]=hashed(recorder)
    record={'status':'staged_frontend_families_verified_not_production_admitted',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'historical_results_overwritten':False,'thresholds_relaxed':False,
        'production_admission':False,'test_runs':10,'verification_phases':phases,
        'families':{
            'registered_prop_direction':{'scope':'Source-declared props, registered owners, exact operand and ancestor loop/condition match',
                'browser_test':'Parent record-array replacement updates loop children',
                'frozen_test':'12 known incorrect prop directions repaired; unproven VNode key retained',
                'not_authorized':['VNode key recreation','component v-model','.sync','undeclared attrs']},
            'existing_readonly_computed_helpers':{'scope':'Complete source/target getter/helper bodies match; pure closed helper graph over ordinary internal data',
                'browser_test':'Changed array length and value scale keep computed coordinates matched',
                'frozen_test':'linePoints and areaPoints source graphs matched without named-component rule',
                'public_methods_changed':False,'data_or_template_generated':False,
                'not_authorized':['Unknown effects/captures','recursive helpers','custom map/getters/proxies','arbitrary external API equivalence']}},
        'production_baseline':'frontend_v14_production_review_01',
        'current_full_gate':'full_known_corpus_gate_v14',
        'current_full_tests':'composed_tests_v14',
        'full_gate_terminal_receipts_required':True,
        'remaining_work':['Finish matching current-version full replay/regression receipts.',
                          'Add persistent getter proof/drift guard and real production dispatch before admission.',
                          'Address remaining generated lifecycle, watcher, binding and collection issues.',
                          'Freeze final runtime, match Worker and launch next real-model 70 batch.'],
        'implementation_sha256':core,'source_sha256':files,
        'archive_paths':{name:'inputs/'+str(i).zfill(4)+Path(name).suffix for i,name in enumerate(files)}}
    write_once(output/'summary.json',record)
    for name in files:write_bytes(output/record['archive_paths'][name],(ROOT/name).read_bytes())
    scope={};cells=[]
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/frontend_v15_v16_staged_review_01/summary.json").read_bytes())\n'
        '{k:record[k] for k in ("status","production_admission","test_runs","new70_started")}',
        'record["families"]','record["remaining_work"]']
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'staged-v15-v16-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(output/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(output)
    print(json.dumps({k:record[k] for k in ('status','test_runs','production_admission','new70_started')}))


if __name__=='__main__':main()
