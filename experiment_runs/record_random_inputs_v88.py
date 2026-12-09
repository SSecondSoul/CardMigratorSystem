"""Seal the completed RNG repair evidence; never call pending full gates green."""
import ast
import json
from pathlib import Path
from analyze_coverage import read, hashed, write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT, SYSTEM
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'random_inputs_v88_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding()
    tests=read(DEST/'random_inputs_v88_source_closed/result.json')
    if not tests['successful'] or tests['tests_run']!=22:raise ValueError('focused_regression_not_complete')
    for phase in ['random_inputs_v88_source_closed','random_inputs_v88_real_remaining']:
        if read(DEST/phase/'protocol.json')['implementation_sha256']!=core:raise ValueError('core_changed')
    real=read(DEST/'random_inputs_v88_real_remaining/results.json')
    if len(real)!=3 or {r['sample_id'] for r in real if r['assessment']['passed']}!={'analytics_dashboard'}:
        raise ValueError('production_replay_requires_review')
    if not next(r for r in real if r['sample_id']=='analytics_dashboard')['candidate_gate']['accepted_artifact_passed']:
        raise ValueError('actual_candidate_gate_must_accept')
    staged=read(DEST/'random_only_exact_components_v87_probe/summary.json')
    if len(staged['results'])!=6 or sum(r['configured_checks_passed'] for r in staged['results'])!=3:
        raise ValueError('three_fixed_seed_controls_required')
    originals=read(DEST/'before/input_sha256.json')
    if any(hashed(ROOT/name)!=value for name,value in originals.items()):raise ValueError('originals_changed')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if manifest['external_source_required_at_runtime'] or any(hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):
        raise ValueError('standalone_engine_not_verified')
    files={}
    for phase in ['random_inputs_v88_source_closed','random_inputs_v88_real_remaining',
                  'random_only_real_components_v86_probe','random_only_exact_components_v87_probe']:
        for path in (DEST/phase).rglob('*'):
            if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for name in ['experiment_runs/record_random_inputs_v88.py','migration_system/browser/random-inputs.mjs',
        'migration_system/browser/evaluate.mjs','migration_system/src/card_migration_system/adapters/browser.py',
        'migration_system/src/card_migration_system/stages/evaluation.py','migration_system/tests/test_random_inputs_v88.py']:
        files[name]=hashed(ROOT/name)
    summary=dict(status='completed_focused_production_repair_full_regressions_pending',model_calls=0,cloud_database_access=False,
        objective_complete=False,new70_started=False,originals_unchanged=True,implementation_sha256=core,evidence_sha256=files,
        focused_tests=tests,three_seed_staging_results=[{k:r[k] for k in ['sample','seed','dimensions','configured_checks_passed']} for r in staged['results']],
        production_replay={r['sample_id']:{'passed':r['assessment']['passed'],'dimensions':r['assessment']['dimensions'],
            'input_policy':r['assessment']['evaluation_input_policy'],'candidate_gate':r['candidate_gate'],'codes':r['codes']} for r in real},
        policy=['Source-bound seed; candidate bytes cannot select a seed.',
            'Only direct audited Math.random calls use paired input streams after framework startup; unsupported aliases/reflection keep native inputs.',
            'Date, native clocks, timers and all raw trees/images/differences remain; no masked values or lowered thresholds.',
            'Declared initial observation waits at least 1500ms; this is not proof of arbitrary asynchronous completion.',
            'Candidate comparisons bind mode/seed/wait/source; syntax-only parents explicitly have no browser observations to compare.'],
        pending=['composed_v88_part1','composed_v88_part2','remaining full test partitions','full_known_corpus_gate_v88',
                 'TaskManager and MonitoringDashboard exact deep-watch/shared-record closure','version-matched next real full70'],
        limitations=['This is frozen-artifact replay, not new model generation, new independent evaluation or a revised historical success rate.',
            'The earlier v86 text-mode probe normalized newlines and invalidated exact Source-owned CSS witnesses; retain it as diagnostic evidence, not production-quality evidence.',
            'Three analytics seeds pass only configured observations; representative interactions remain not_run.',
            'Do not combine the previous v81 65/68 with this one passing replay to claim current full 66/68 before the full receipt exists.'])
    write_once(out/'summary.json',summary)
    cells=[];scope={}
    expressions=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/random_inputs_v88_review/summary.json").read_bytes())\nrecord["focused_tests"]',
        'record["three_seed_staging_results"]','record["production_replay"]','record["policy"]','record["pending"]','record["limitations"]']
    for index,source in enumerate(expressions,1):
        tree=ast.parse(source)
        exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append(dict(cell_type='code',id='v88-rng-'+str(index),metadata={},source=source,execution_count=index,
            outputs=[dict(output_type='execute_result',execution_count=index,metadata={},data={'text/plain':repr(value)})]))
    write_once(out/'review.ipynb',dict(nbformat=4,nbformat_minor=5,
        metadata={'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},cells=cells))
    if core!=binding() or any(hashed(ROOT/name)!=value for name,value in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps(dict(status=summary['status'],focused_tests=22,notebook_cells=len(cells),production_replay_passed=1,new70_started=False)))


if __name__=='__main__':main()
