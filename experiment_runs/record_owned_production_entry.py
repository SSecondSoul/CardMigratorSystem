"""Record terminal owner-package evidence, including the failed first wiring."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST,inventory
from run_experiment import ROOT,SYSTEM
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'owned_production_entry_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();evidence={};records={}
    phases=['source_owner_artifact_initial','packaged_source_owner_artifact_initial',
        'owned_artifact_scope_rng_closed','concurrent_native_capture_initial',
        'owned_initialization_projection_closed','owned_validation_plan_this_prop_closed',
        'owned_static_contracts_header_scope_closed','owned_automatic_entry_initial',
        'owned_automatic_entry_production_eval_initial','owned_automatic_entry_emission_closed',
        'owned_automatic_entry_production_eval_emission_closed',
        'owned_native_select_class_order_initial','owned_automatic_complete_regression',
        'owned_automatic_final_full_corpus','owned_existing_transaction_guard_initial',
        'class_merge_ignored_order_initial','owned_transaction_class_composition_closed',
        'owned_automatic_complete_regression_retained_proofs',
        'owned_automatic_final_full_corpus_retained_proofs']
    for phase in phases:
        folder=DEST/phase
        name=('operator_stop.json' if (folder/'operator_stop.json').is_file() else
              'result.json' if (folder/'result.json').is_file() else 'summary.json')
        records[phase]=read(folder/name)
        for path in folder.rglob('*'):
            if path.is_file():evidence[path.relative_to(ROOT).as_posix()]=hashed(path)
    for phase in phases[-2:]:
        if read(DEST/phase/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_core_required')
    if not records[phases[-2]]['successful']:raise ValueError('terminal_green_complete_regression_required')
    replay=records[phases[-1]]
    rows=read(DEST/phases[-1]/'results.json')
    actual=[row for row in rows if row['sample_id'] in ('TaskManager','MonitoringDashboard')]
    if len(actual)!=2 or any(not row['candidate_gate']['accepted_artifact_passed'] for row in actual):
        raise ValueError('actual_automatic_entry_and_candidate_gate_must_pass')
    if (replay['records'],replay['static_passed'],replay['historical_passes_still_passing'])!=(68,68,51):
        raise ValueError('complete_replay_or_old_pass_protection_missing')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if manifest['external_source_required_at_runtime'] or any(hashed(SYSTEM/'engine'/p)!=r['bundled_sha256'] for p,r in manifest['files'].items()):
        raise ValueError('standalone_manifest_invalid')
    if inventory()[1]!=read(DEST/'before/input_sha256.json'):raise ValueError('historical_inputs_changed')
    summary={'status':'complete_regression_and_automatic_entry_verified_not_new70',
        'records':records,'implementation_sha256':core,'evidence_sha256':evidence,
        'standalone_engine_files':len(manifest['files']),'model_calls':0,'cloud_database_access':False,
        'historical_evidence_unchanged':True,'new70_started':False,'objective_complete':False,
        'limits':['Configured browser scope, not arbitrary public APIs.',
            'Earlier failed wiring and original model receipts remain unchanged.',
            'Original batch interaction not_run is not overwritten by these development probes.',
            'Only a newly started real full70 can provide the next generation outcome.',
            'Worker binding and next real batch submission remain required.']}
    write_once(out/'summary.json',summary)
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/owned_production_entry_review/summary.json").read_bytes())\n'
        '{k:{f:v[f] for f in ("tests_run","failures","errors","successful") if f in v} for k,v in record["records"].items() if "tests_run" in v}',
        'record["records"]["owned_automatic_entry_production_eval_initial"]["results"]',
        'record["records"]["owned_automatic_entry_production_eval_emission_closed"]["results"]',
        'record["records"]["owned_automatic_final_full_corpus_retained_proofs"]',
        '{k:record[k] for k in ("standalone_engine_files","model_calls","cloud_database_access","historical_evidence_unchanged")}',
        'record["limits"]']
    cells=[];scope={}
    for index,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'owned-entry-'+str(index),'metadata':{},'source':source,
            'execution_count':index,'outputs':[{'output_type':'execute_result','execution_count':index,'metadata':{},
                'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/p)!=sha for p,sha in evidence.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':summary['status'],'notebook_cells':len(cells),'new70_started':False}))


if __name__=='__main__':main()
