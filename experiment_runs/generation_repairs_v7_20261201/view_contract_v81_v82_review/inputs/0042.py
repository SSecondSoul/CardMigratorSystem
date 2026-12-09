"""Record a preserved-contract correction and automatic view-plan capabilities."""
import ast
import json
import re
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'view_contract_v81_v82_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();checks={}
    for phase,count in [('readonly_map_contract_v81_closed',24),('map_contract_fingerprint_v81_closed',3),
        ('source_template_dependencies_v80_initial',6),('owned_view_plan_v82_initial',2)]:
        value=read(DEST/phase/'result.json')
        if not value['successful'] or value['tests_run']!=count:raise ValueError('closed_test_receipt_required:'+phase)
        checks[phase]=value
    for phase in ['readonly_map_contract_v81_closed','map_contract_fingerprint_v81_closed','owned_view_plan_v82_initial']:
        if read(DEST/phase/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_production_core_required')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if manifest['external_source_required_at_runtime'] or len(manifest['files'])!=126:raise ValueError('standalone_manifest_required')
    if any(hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):raise ValueError('engine_manifest_mismatch')
    interrupted=DEST/'composed_tests_v77';log=(interrupted/'test.log').read_text(encoding='utf8')
    if (interrupted/'result.json').exists():raise ValueError('interrupted_receipt_state_changed_review_required')
    old={'terminal_receipt_present':False,'logged_ok':len(re.findall(r' \.\.\. ok$',log,re.M)),
        'logged_failures':re.findall(r'^(.*) \.\.\. FAIL$',log,re.M),
        'last_log_line':log.splitlines()[-1],'overall_pass_claimed':False,
        'process_missing_observed_before_current_edits':True,
        'reason':'No terminal result; do not infer complete success from the partial log. Full suite reruns are separately versioned.'}
    files={}
    for phase in checks:
        for path in (DEST/phase).rglob('*'):
            if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for name in ['experiment_runs/record_view_contract_v81_v82_review.py',
        'experiment_runs/v80_source_template_dependencies_stage.cjs','experiment_runs/v80_source_template_profile_runtime_stage.mjs',
        'experiment_runs/v82_owned_view_plan_stage.cjs','experiment_runs/v78_committed_dependency_group_stage.mjs',
        'migration_system/tests/test_map_contract_fingerprint_v81.py','migration_system/tests/test_source_template_dependencies_v80.py',
        'migration_system/tests/test_owned_view_plan_v82.py','migration_system/tests/test_readonly_map_production_v77.py',
        'migration_system/engine/migration_pipeline/utils/source_existing_computed_semantics.cjs',
        'migration_system/engine/migration_pipeline/stages/validate.py','migration_system/engine/migration_pipeline/stages/repair.py',
        'migration_system/engine/MANIFEST.json','migration_system/src/card_migration_system/stages/evaluation.py',
        'experiment_runs/generation_repairs_v7_20261201/composed_tests_v77/protocol.json',
        'experiment_runs/generation_repairs_v7_20261201/composed_tests_v77/test.log',
        'experiment_runs/generation_repairs_v7_20261201/full_known_corpus_gate_v77/summary.json']:
        files[name]=hashed(ROOT/name)
    record={'status':'distinct_map_contract_production_verified_automatic_view_plans_staging_verified',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'checks':checks,'interrupted_full_v77':old,'historical_full68_v77':read(DEST/'full_known_corpus_gate_v77/summary.json'),
        'correction':[
            'The v77 full-test log exposed that allowing lifted dependency arguments had broadened the old v16 getter protection. This was a real compatibility-of-proof issue, not simply an obsolete assertion.',
            'The original v16 helper-signature protection remains strict; its previously failing negative is green again without weakening that test.',
            'Map omission repair now emits the distinct source_owned_map_projection_getter_v81 witness, with an exact fingerprint of existing Target helper bindings/bodies. It does not satisfy an old v16 witness.',
            'Validator reporting, helper protection and candidate acceptance preserve the distinct witness. Changed fingerprints, changed owner or substituting contracts reject the candidate.',
            'A marker alone never authorizes changed helper computations. Even alpha-equivalent helper relabeling under an old fingerprint is reported as drift, not silently overwritten.',
        ],
        'view_plan_capabilities':[
            'Source templates automatically produce conditional, ordinary member, array iteration and array length read plans. Event bodies are not invoked; input-only formatters contribute only scalar argument dependencies.',
            'Five actual TaskManager children and five MonitoringDashboard children are analyzed without component-name branches or manual field lists. Computed dependencies, unsafe control callbacks and unsupported array copies explicitly remain unproven.',
            'The profile evaluator is only a dependency-plan evaluator, not a Source renderer, full component converter, Vue runtime, instance proxy or new component loading path.',
            'Existing Target condition snapshot compilation is paired with the automatic Source plan. Real error/recovery browser controls show that raw native IfNode conditions incorrectly release parked branches under ghost notices; committed snapshots preserve the Source behavior.',
            'Runtime hooks in capability fixtures remain explicit. Complete automatic lifecycle installation, Source/Target template equivalence, ordinary state and intrinsic closure, computed invalidation and whole-artifact reentry are not yet proved.',
        ],
        'pending_validation':['composed_v81_part1','composed_v81_part2','composed_v81_part3','full_known_corpus_gate_v81'],
        'remaining_work':['Complete the final full module partition, validate all partitions against one core and unchanged tests, then aggregate exact test coverage.',
            'Complete shared-record mutation, computed dependency invalidation and Source deep-watch/lifecycle composition before production diagnostic suppression.',
            'Resolve random/time comparison policy without hiding raw differences; freeze matching final Worker and launch next full70 real-model batch.'],
        'implementation_sha256':core,'evidence_sha256':files,
        'archive_index':{str(i).zfill(4)+Path(name).suffix:name for i,name in enumerate(files)}}
    write_once(out/'summary.json',record)
    for archived,name in record['archive_index'].items():write_bytes(out/'inputs'/archived,(ROOT/name).read_bytes())
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/view_contract_v81_v82_review/summary.json").read_bytes())\nrecord["checks"]',
        'record["correction"]','record["interrupted_full_v77"]','record["historical_full68_v77"]',
        'record["view_plan_capabilities"]','record["remaining_work"]']
    cells=[];scope={}
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'view-v81-v82-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('originals_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'current_production_tests':24,'fingerprint_tests':3,
        'source_profile_tests':6,'view_tests':2,'notebook_cells':len(cells),'new70_started':False}))


if __name__=='__main__':main()
