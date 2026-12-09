"""Seal the actual callback repair checks, including rejected earlier attempts."""
import ast
import json
from pathlib import Path
from analyze_coverage import read, write_once, hashed
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST, inventory
from run_experiment import ROOT


def main():
    output = DEST / 'native_callback_and_literal_projection_review'
    if output.exists():
        raise ValueError('immutable_review_exists')
    tests = DEST / 'native_receivers_literal_projection_callback_closed'
    replay = DEST / 'native_receiver_callback_regression_closed'
    regression = read(tests / 'result.json')
    summary = read(replay / 'summary.json')
    core = binding()
    for phase in (tests,replay):
        if read(phase/'protocol.json')['implementation_sha256'] != core:
            raise ValueError('matching_core_required')
    if not regression['successful'] or regression['failures'] or regression['errors']:
        raise ValueError('green_regression_required')
    if summary['records'] != 4 or not summary['historical_evidence_unchanged']:
        raise ValueError('complete_four_record_inspection_required')
    current = read(replay / 'results.json')
    historical = read(DEST/'before/input_sha256.json')
    if inventory()[1] != historical:
        raise ValueError('historical_evidence_changed')
    evidence = {}
    for folder in (tests,replay,DEST/'mounted_capture_v107_closed',
                   DEST/'native_receivers_literal_projection_closed',
                   DEST/'native_receivers_literal_projection_full_corpus',
                   DEST/'owner_assembly_production_inspection_v107_closed'):
        for path in folder.rglob('*'):
            if path.is_file():
                evidence[path.relative_to(ROOT).as_posix()] = hashed(path)
    record = dict(status='native_callback_and_literal_projection_partial_production_verification',
        implementation_sha256=core,regression=regression,
        mounted_capture_guard=read(DEST/'mounted_capture_v107_closed/result.json'),
        actual_replay=summary,actual_details=[dict(sample=r['sample_id'],
            dimensions=r.get('assessment',{}).get('dimensions'),codes=r.get('codes'),
            gate=r.get('candidate_gate')) for r in current],
        retained_red_regression=read(DEST/'native_receivers_literal_projection_closed/result.json'),
        stopped_full_replay=dict(completed=4,total=68,reason='overbroad_method_binding_regression',
            original_passed_artifacts_retained_by_candidate_gate=True,complete=False),
        model_calls=0,cloud_database_access=False,new70_started=False,objective_complete=False,
        remaining=['Whole candidate owner-runtime reentry and validation integration are not admitted.',
            'TaskManager/MonitoringDashboard remaining checks are not waived.',
            'Full matching regression/corpus and Worker version verification remain before new70.'],
        evidence_sha256=evidence)
    write_once(output/'summary.json',record)
    sources=[
        'import json\nfrom pathlib import Path\n'
        'root=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/native_callback_and_literal_projection_review/summary.json").read_bytes())\n'
        'record["regression"]', 'record["mounted_capture_guard"]',
        'record["actual_details"]', 'record["retained_red_regression"]',
        '{k:record[k] for k in ("stopped_full_replay","remaining","model_calls","new70_started","objective_complete")}'
    ]
    cells=[]
    scope={}
    for i,source in enumerate(sources,1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append(dict(cell_type='code',id='native-callback-'+str(i),metadata={},
            source=source,execution_count=i,outputs=[dict(output_type='execute_result',execution_count=i,
                metadata={},data={'text/plain':repr(value)})]))
    write_once(output/'review.ipynb',dict(nbformat=4,nbformat_minor=5,
        metadata={'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},cells=cells))
    if binding()!=core or any(hashed(ROOT/p)!=sha for p,sha in evidence.items()):
        raise ValueError('evidence_changed')
    write_once(output/'SHA256SUMS.json',{p.name:hashed(p) for p in output.iterdir() if p.is_file()})
    print(json.dumps(dict(status=record['status'],tests=regression['tests_run'],
        captures=summary['records'],new70_started=False)))


if __name__=='__main__':
    main()
