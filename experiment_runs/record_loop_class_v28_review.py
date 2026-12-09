"""Seal actual production dispatch/replay evidence; never infer fresh model success."""
import argparse
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--tests',default='stateless_loop_and_class_v26_v28_production')
    parser.add_argument('--replay',default='frontend_v28_remaining_three')
    parser.add_argument('--output',default='loop_class_v28_production_review')
    args=parser.parse_args()
    for value in vars(args).values():
        if not value.replace('_','').isalnum():raise ValueError('invalid_phase')
    output=DEST/args.output
    if output.exists():raise ValueError('immutable_evidence_exists')
    core=binding()
    tests,replay=DEST/args.tests,DEST/args.replay
    receipt=read(tests/'result.json')
    if not receipt['successful'] or receipt['tests_run']<27:raise ValueError('matching_focused_production_regression_required')
    if read(tests/'protocol.json')['implementation_sha256']!=core:raise ValueError('test_core_changed')
    if read(replay/'protocol.json')['implementation_sha256']!=core:raise ValueError('replay_core_changed')
    summary=read(replay/'summary.json')
    results=read(replay/'results.json')
    expected={'MonitoringDashboard','TaskManager','analytics_dashboard'}
    if summary['records']!=3 or {r['sample_id'] for r in results}!=expected:
        raise ValueError('complete_remaining_three_required')
    if not summary['historical_evidence_unchanged'] or summary['model_calls']:
        raise ValueError('historical_evidence_or_model_call_invariant')
    previous={r['sample_id']:r for r in read(DEST/'frontend_v24_remaining_three/results.json')}
    changes={r['sample_id']:{
        'removed_codes':sorted(set(previous[r['sample_id']]['codes'])-set(r['codes'])),
        'remaining_codes':r['codes'],'passed':r['assessment']['passed'],
        'accepted_artifact_passed':r['candidate_gate']['accepted_artifact_passed']}
        for r in results}
    files={}
    for relative,sha in read(tests/'SHA256SUMS.json').items():
        path=tests/relative
        if hashed(path)!=sha:raise ValueError('test_capsule_changed')
        files[path.relative_to(ROOT).as_posix()]=sha
    for path in replay.rglob('*'):
        if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for relative,sha in core.items():files[(SYSTEM/relative).relative_to(ROOT).as_posix()]=sha
    for phase in ('full_known_corpus_gate_v14','progress_09','frontend_v18_v19_v20_dispatch_closed','transaction_owner_gate_v24_closed'):
        for name in ('summary.json','progress.json','result.json','protocol.json','SHA256SUMS.json','SHA256SUMS.txt'):
            path=DEST/phase/name
            if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    recorder=Path(__file__).resolve()
    files[recorder.relative_to(ROOT).as_posix()]=hashed(recorder)
    record={'status':'generic_production_repairs_checked_not_new_model_batch',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'historical_results_overwritten':False,'thresholds_or_model_budget_relaxed':False,
        'production_test_receipt':receipt,'nested_node_controls':0,'current_full_regression_complete':False,
        'remaining_three_replay':summary,'per_sample':changes,
        'scope':['Source-owned SVG native events with lexical loop operands and literal state resets.',
                 'Registered inline readonly method graphs with all reactive dependencies passed explicitly; public methods unchanged.',
                 'Source-owned method option lift excluding only invented exact recursive native emit forwarding shells.',
                 'Full source class condition/token/field proof before lowering script-only data-store calls; independent branches retained.',
                 'Registered child inert plain-object placeholders receive only the existing Source one-time shallow prop copy; no unknown hooks, watchers or computed.',
                 'Corrupt repeated-Date startup prefix replaced only with an already-existing exact Source wrapper alias; helpers physically unchanged and not certified by the hook proof.',
                 'Binding-aware complete Source projection before synthesizing a missing array alias; final independent closed two-splice copy/commit proof remains mandatory.',
                 'Detached transaction mutation diagnosis uses exact exported-parent body offset and hash; identical child bytes cannot borrow its proof.',
                 'Source-owned misplaced loops may move to a registered child only under stateless, closed readonly, no-hook, no-ref, no-intrinsic-DOM-state obligations; native trackby is not claimed as complete component identity.',
                 'Restore a lost class getter only after complete ordered finite Source/Target getter equality and token-universe proof; positive/negative/zero/NaN remain separate observations.'],
        'last_complete_historical_corpus_replay':{
            'phase':'full_known_corpus_gate_v14','records':68,'passed':65,
            'old_passes_preserved':51,'current_version_full_corpus_replay':False},
        'remaining_work':['Repair remaining real generated-code failure families without weakening quality checks.',
            'Run the expanded full current regression suite and current full 68-artifact corpus; preserve all 51 historical passes.',
            'Freeze final runtime, verify matching Worker, then launch a new real-model 70-source batch.'],
        'unknown_and_operator_skip_not_retried':['localization_workspace','topology_editor'],
        'implementation_sha256':core,'source_sha256':files,
        'archive_paths':{name:'inputs/'+str(i).zfill(4)+Path(name).suffix for i,name in enumerate(files)}}
    write_once(output/'summary.json',record)
    for name in files:write_bytes(output/record['archive_paths'][name],(ROOT/name).read_bytes())
    scope={};cells=[]
    for i,source in enumerate([
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        f'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/{args.output}/summary.json").read_bytes())\n'
        'record["production_test_receipt"]',
        'record["per_sample"]','record["scope"]','record["remaining_work"]'],1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'loop-class-v28-'+str(i),'metadata':{},'source':source,
            'execution_count':i,'outputs':[{'output_type':'execute_result','execution_count':i,
                'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(output/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if binding()!=core or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(output)
    print(json.dumps({k:record[k] for k in ('status','new70_started','model_calls')}))


if __name__=='__main__':main()




