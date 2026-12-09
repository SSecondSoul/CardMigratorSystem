"""Seal verified development proposals; never declare production admission."""
import ast
import argparse
import json

from analyze_coverage import read, write_once, hashed
from verify_heartbeat_recovery_v1 import seal
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT, SYSTEM, write_once as write_bytes


PHASES=(
    'void_sibling_order_frozen_proof_v9',
    'native_keyed_existing_serializer_composition_v9',
    'missing_computed_provenance_and_drift_v9',
)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--phase',default='staged_v9_review_03')
    args=parser.parse_args()
    if not args.phase.replace('_','').isalnum():raise ValueError('invalid_phase')
    output=DEST/args.phase
    if output.exists():raise ValueError('immutable_evidence_exists')
    core=binding()
    phases=[]
    files={}
    for phase in PHASES:
        folder=DEST/phase
        protocol=read(folder/'protocol.json')
        result=read(folder/'result.json')
        if not result['successful'] or protocol['implementation_sha256']!=core:
            raise ValueError('matching_green_stage_required')
        for name,sha in protocol['test_sha256'].items():
            path=SYSTEM/'tests'/(name+'.py')
            if hashed(path)!=sha:raise ValueError('stage_test_changed')
            files[path.relative_to(ROOT).as_posix()]=sha
        for name,sha in protocol['extra_source_sha256'].items():
            if hashed(ROOT/name)!=sha:raise ValueError('stage_source_changed')
            files[name]=sha
        phases.append({'phase':phase,'result':result,'protocol_sha256':hashed(folder/'protocol.json')})
    records=read(DEST/'before/corpus.json')
    inputs=['experiment_runs/generation_repairs_v7_20261201/before/corpus.json']
    for name in ('gradebook_matrix','TaskManager','analytics_dashboard'):
        row=next(r for r in records if r['sample']['id']==name)
        inputs.append(str(('experiment_runs/'+row['batch']+'/'+row['sample']['frozen_vue'])).replace('\\','/'))
        phase='table_row_loop_owner_replay_v8' if name=='gradebook_matrix' else 'full_known_corpus_gate_v7'
        inputs.append((DEST/phase/name/'candidate.san').relative_to(ROOT).as_posix())
    files.update({name:hashed(ROOT/name) for name in inputs})
    summary={'status':'verified_development_proposals_not_yet_production_integrated',
        'objective_complete':False,'production_admission':False,'model_calls':0,'cloud_database_access':False,
        'new70_started':False,'historical_results_overwritten':False,
        'comparison_thresholds_or_raw_attribute_policy_relaxed':False,
        'verification_phases':phases,'verified_test_runs':sum(p['result']['tests_run'] for p in phases),
        'proposals':['one_void_element_source_owned_text_order',
            'ordinary_keyed_native_value_and_finite_helper_empty_class_reflection',
            'missing_readonly_getter_with_lexical_closed_helpers_and_fresh_local_Date_mutation'],
        'limits':['not_whole_component_rule_generation','not_arbitrary_external_API_or_custom_runtime_coercion_equivalence',
            'other_remaining_component_failures_are_not_waived','full_production_candidate_gates_required_after_integration',
            'managed_getter_source_proof_loss_requires_production_candidate_guard'],
        'source_sha256':files,'implementation_sha256':core}
    write_once(output/'summary.json',summary)
    for name in files:write_bytes(output/'inputs'/name,(ROOT/name).read_bytes())
    scope={}
    cells=[]
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        f'summary=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/{args.phase}/summary.json").read_bytes())\n'
        '{k:summary[k] for k in ("status","production_admission","new70_started","verified_test_runs")}',
        '[(p["phase"],p["result"]["tests_run"],p["result"]["successful"]) for p in summary["verification_phases"]]',
        'summary["limits"]',
    ]
    for i,source in enumerate(sources,1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<staged-review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<staged-review>','eval'),scope)
        cells.append({'cell_type':'code','id':'staged-v9-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(output/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{
        'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/name)!=sha for name,sha in files.items()):
        raise ValueError('evidence_changed_during_capture')
    seal(output)
    print(json.dumps({k:summary[k] for k in ('status','verified_test_runs','production_admission','model_calls','new70_started')}))


if __name__=='__main__':main()
