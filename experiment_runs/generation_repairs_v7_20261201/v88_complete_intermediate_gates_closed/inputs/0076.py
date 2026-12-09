"""Current complete intermediate production gates; not the next full70 result."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'v88_complete_intermediate_gates_closed'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();audit=read(DEST/'composed_v88_full_audit/summary.json');replay=read(DEST/'full_known_corpus_gate_v88/summary.json')
    protocol=read(DEST/'full_known_corpus_gate_v88/protocol.json')
    if audit['implementation_sha256']!=core or protocol['implementation_sha256']!=core:raise ValueError('matching_current_core_required')
    if audit['status']!='complete_matching_partitioned_regression_passed' or audit['tests_run']!=666 or audit['modules']!=116:
        raise ValueError('complete_regression_coverage_required')
    if (replay['records'],replay['syntax_passed'],replay['static_passed'],replay['accepted_artifacts_passed'],
        replay['historical_passes_still_passing'])!=(68,68,66,66,51):raise ValueError('unexpected_complete_replay_review_required')
    rows=read(DEST/'full_known_corpus_gate_v88/results.json');remaining=[row for row in rows if not row['assessment']['passed']]
    if {r['sample_id'] for r in remaining}!={'TaskManager','MonitoringDashboard'}:raise ValueError('residual_set_changed')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if manifest['external_source_required_at_runtime'] or len(manifest['files'])!=126:raise ValueError('standalone_engine_required')
    if any(hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):raise ValueError('engine_manifest_mismatch')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('historical_inputs_changed')
    files={}
    for folder in ['composed_v88_full_audit','full_known_corpus_gate_v88','random_inputs_v88_review','readonly_and_semantic_dependencies_v89_v90_review','readonly_cache_v91_review']:
        for path in (DEST/folder).rglob('*'):
            if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for name in ['experiment_runs/record_v88_complete_gates.py','experiment_runs/audit_composed_v88.py',
        'migration_system/engine/MANIFEST.json','migration_system/engine/migration_pipeline/utils/source_existing_computed_semantics.cjs',
        'migration_system/engine/migration_pipeline/stages/validate.py','migration_system/engine/migration_pipeline/stages/repair.py',
        'migration_system/src/card_migration_system/stages/evaluation.py','migration_system/browser/random-inputs.mjs','migration_system/browser/evaluate.mjs','migration_system/src/card_migration_system/adapters/browser.py']:
        files[name]=hashed(ROOT/name)
    for phase in ['composed_v88_part1','composed_v88_part2','composed_v88_part3','composed_v88_part4']:
        for name in ['protocol.json','result.json','test.log','SHA256SUMS.json']:
            path=DEST/phase/name;files[path.relative_to(ROOT).as_posix()]=hashed(path)
    compact=[name for name in files if name.endswith(('summary.json','result.json','protocol.json','.py','.cjs'))
        and '/inputs/' not in name and '/extra-sources/' not in name and '/tests/' not in name]
    summary={'status':'complete_current_v88_intermediate_regression_verified_residual_work_required',
        'objective_complete':False,'final_candidate_for_next70':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'full_regression':{k:audit[k] for k in ['status','modules','tests_run','partitioned_execution_not_single_uninterrupted_run']},
        'full_known_corpus':replay,'original_mixed_model_coverage':read(DEST/'before/summary.json'),
        'remaining':{r['sample_id']:{'codes':r['codes'],'dimensions':r['assessment']['dimensions'],
            'passed':r['assessment']['passed'],'candidate_gate':r['candidate_gate']} for r in remaining},
        'limits':['All 68 records are offline replays of known frozen model artifacts, not 68 new model generations or an independent holdout success rate.',
            'The mixed real-model coverage remains 51 original passes, 17 known nonpasses, one unknown response and one operator skip; no old result is rewritten.',
            'The current 666-case audit covers the explicitly selected 116 migration-related modules in four matching-core runs, not every test in the entire repository or a single uninterrupted process.',
            'Diagnostic v84 UI-flow checks are staging-only and do not clear the two components\' watch/shared-record diagnostics. Their broad dependency fallback is explicitly unproved.',
            'Paired RNG with native Date/timers is a bounded production input policy in v88. Unsupported namespaces keep native RNG. All raw DOM/image differences and failed dimensions remain.'],
        'remaining_work':['Replace broad group dependencies with exact Source-owned commit/invalidation proofs; complete Source callbacks, child lifecycles and ordinary state/intrinsic closure.',
            'Implement and reverify the complete self-owned production artifact before suppressing any corresponding diagnostics.',
            'Resolve evaluation input alignment without disguising real differences, repeat matching final gates after production changes, freeze/version-match the Worker, then launch next full70.'],
        'engine_files':126,'external_engine_source_required':False,'implementation_sha256':core,'evidence_sha256':files,
        'archive_index':{str(i).zfill(4)+Path(name).suffix:name for i,name in enumerate(compact)},
        'superseded_review':{'path':'v81_complete_intermediate_gates_closed','original_retained':True,
            'reason':'The previous v81 complete intermediate review remains unchanged; this is the current v88 same-core full review, not a rewrite of historical outcomes.'}}
    write_once(out/'summary.json',summary)
    # Archive only the compact gate/core inputs; large replay payloads retain
    # their immutable paths and complete hashes in evidence_sha256.
    for archived,name in summary['archive_index'].items():write_bytes(out/'inputs'/archived,(ROOT/name).read_bytes())
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/v88_complete_intermediate_gates_closed/summary.json").read_bytes())\nrecord["full_regression"]',
        'record["full_known_corpus"]','record["original_mixed_model_coverage"]','record["remaining"]','record["limits"]','record["remaining_work"]']
    cells=[];scope={}
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'v88-full-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    if any(hashed(out/'inputs'/archived)!=files[name] for archived,name in summary['archive_index'].items()):raise ValueError('compact_archive_index_mismatch')
    seal(out)
    print(json.dumps({'status':summary['status'],'tests':666,'known_artifacts_passed':66,'known_artifacts':68,
        'original_passes_preserved':51,'notebook_cells':len(cells),'new70_started':False}))


if __name__=='__main__':main()
