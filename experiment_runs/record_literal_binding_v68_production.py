"""Current production receipt, immutable baseline and explicit remaining gaps."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'literal_binding_v68_production_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();files={}
    tests=DEST/'literal_binding_production_v68_final_closed';replay=DEST/'frontend_v68_remaining_three'
    for folder in (tests,replay):
        if read(folder/'protocol.json')['implementation_sha256']!=core:raise ValueError('matching_current_core_required')
        for p in folder.rglob('*'):
            if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    receipt=read(tests/'result.json');summary=read(replay/'summary.json');rows=read(replay/'results.json')
    if not receipt['successful'] or receipt['tests_run']!=25:raise ValueError('complete_green_production_tests_required')
    if summary['records']!=3 or not summary['historical_evidence_unchanged']:raise ValueError('complete_three_replay_required')
    if any(any(c.startswith(('source_literal_binding','source_literal_component_prop','source_color_style','source_untyped_component_prop')) for c in row['codes']) for row in rows):raise ValueError('new_binding_diagnostics_remain')
    baseline=read(DEST/'full_known_corpus_gate_v65/summary.json')
    if baseline['records']!=68 or baseline['accepted_artifacts_passed']!=65 or baseline['historical_passes_still_passing']!=51:raise ValueError('immutable_complete_v65_baseline_required')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if len(manifest['files'])!=126 or manifest['external_source_required_at_runtime']:raise ValueError('standalone_manifest_required')
    if any(hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):raise ValueError('engine_manifest_mismatch')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('original_evidence_changed')
    for name in ('migration_system/engine/MANIFEST.json','migration_system/engine/migration_pipeline/stages/validate.py',
                 'migration_system/engine/migration_pipeline/stages/repair.py',
                 'migration_system/engine/migration_pipeline/utils/source_literal_binding_semantics.cjs',
                 'migration_system/engine/migration_pipeline/utils/source_literal_binding_semantics.py',
                 'migration_system/tests/test_literal_prop_style_v66.py',
                 'migration_system/tests/test_literal_binding_composition_v68.py',
                 'migration_system/tests/test_literal_binding_production_v68.py',
                 'experiment_runs/record_literal_binding_v68_production.py',
                 'experiment_runs/generation_repairs_v7_20261201/full_known_corpus_gate_v65/summary.json',
                 'experiment_runs/generation_repairs_v7_20261201/full_known_corpus_gate_v65/results.json',
                 'experiment_runs/generation_repairs_v7_20261201/full_known_corpus_gate_v65/protocol.json'):
        files[name]=hashed(ROOT/name)
    historical={}
    for phase in ('literal_binding_production_v68_initial','literal_binding_production_v68_domain_closed'):
        historical[phase]=read(DEST/phase/'result.json')
        for name in ('result.json','protocol.json','test.log'):
            p=DEST/phase/name;files[p.relative_to(ROOT).as_posix()]=hashed(p)
    record={'status':'source_owned_literal_prop_and_finite_color_binding_production_focused_verified',
        'objective_complete':False,'new70_started':False,'current_full_regression_complete':False,'current_full68_complete':False,
        'model_calls':0,'cloud_database_access':False,'historical_evidence_unchanged':True,
        'current_test_receipt':receipt,'current_three_replay':summary,
        'historical_complete_v65_not_current_full68':baseline,'retained_earlier_receipts':historical,
        'production_changes':[
            'The real readonly validator, normalization dispatcher and every model-response postprocessor use one standalone Source-owned literal/color rule before the owned watcher transform.',
            'Preserve numeric/boolean child literal types as native one-way bindings; Source array props remain untyped, rather than accepting a model-invented DataTypes.string constraint.',
            'Color repair requires exact registered owner, element, ancestor/loop scope and operand, plus a Source-internal closed finite hex domain from ordinary JSON arrays and root assignments. Unknown/dynamic colors or raw aliases are not rewritten.',
            'When an existing owned watcher artifact is present, verify it first, repair only its checked projection, then regenerate and verify the whole artifact. Modified runtimes or mismatched Source are not projected.',
            'All 126 engine files match the manifest, no external repository runtime dependency, no whole Source-to-San compiler, proxy or alternate component loading path.',
        ],
        'evidence_limits':[
            'Vue property-wise CSS updates can retain an earlier valid color when a new color is invalid; native San style-text replacement can clear it. The negative browser control preserves this difference, so the rule does not promise arbitrary colors.',
            'A current finite-color proof concerns statically established Source-internal ordinary data. It does not assert arbitrary external prop mutation equivalence or validate unrelated Target business logic.',
            'The multi-owner deep-watch/path group remains staging only; four capability tests are not production admission and do not clear TaskManager/MonitoringDashboard watch or shared-record findings.',
            'The completed v65 replay remains 65/68 with the original 51 passes preserved. It predates this production change and is not relabelled a current full-suite or full68 result.',
        ],
        'remaining_per_sample':{row['sample_id']:{'codes':row['codes'],'static_passed':row['static_passed'],
            'passed':row['assessment']['passed'],'dimensions':row['assessment']['dimensions']} for row in rows},
        'remaining_work':[
            'Complete Source-owned deep-watch scheduling and precisely owned shared-record/typed-array notices, including error/recovery and parent-child observation.',
            'Keep uncontrolled Source random/time variation distinguishable from migration defects, retaining raw DOM/snapshots and failures.',
            'Run matching complete regression and all known artifacts, preserve original 51 passes, freeze the final core and matching Worker, then launch the next full70 real-model batch.',
        ],'implementation_sha256':core,'evidence_sha256':files,
        'archive_index':{str(i).zfill(4)+Path(name).suffix:name for i,name in enumerate(files)}}
    write_once(out/'summary.json',record)
    for archived,name in record['archive_index'].items():write_bytes(out/'inputs'/archived,(ROOT/name).read_bytes())
    code=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/literal_binding_v68_production_review/summary.json").read_bytes())\nrecord["current_test_receipt"]',
        'record["historical_complete_v65_not_current_full68"]','record["production_changes"]','record["evidence_limits"]',
        'record["remaining_per_sample"]','record["retained_earlier_receipts"]','record["remaining_work"]']
    cells=[];scope={}
    for i,source in enumerate(code,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'literal-v68-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'tests':25,'new70_started':False}))


if __name__=='__main__':main()
