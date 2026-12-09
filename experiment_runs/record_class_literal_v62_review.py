"""Seal Source-owned class repairs without turning partial evidence into a pass."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'literal_class_v62_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding()
    phases={'class_tests':'ignored_class_v62_source_array_closed',
            'watch_staging_tests':'primitive_watch_v62_owner_scope_closed',
            'remaining_three':'frontend_v62_remaining_three'}
    receipts={}
    files={}
    for label,name in phases.items():
        folder=DEST/name
        if read(folder/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_core_changed')
        if label.endswith('tests'):
            receipts[label]=read(folder/'result.json')
            if not receipts[label]['successful']:raise ValueError('green_current_focused_tests_required')
        else:receipts[label]=read(folder/'summary.json')
        for p in folder.rglob('*'):
            if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    if receipts['class_tests']['tests_run']!=30 or receipts['watch_staging_tests']['tests_run']!=14:
        raise ValueError('complete_expected_focused_tests_required')
    rows=read(DEST/phases['remaining_three']/'results.json')
    if {r['sample_id'] for r in rows}!={'TaskManager','MonitoringDashboard','analytics_dashboard'}:
        raise ValueError('complete_remaining_three_required')
    if not receipts['remaining_three']['historical_evidence_unchanged'] or receipts['remaining_three']['records']!=3:
        raise ValueError('immutable_original_inputs_required')
    if any('source_class_binding' in c or 'source_literal_numeric_range' in c for r in rows for c in r['codes']):
        raise ValueError('class_or_range_closure_not_landed')
    if next(r for r in rows if r['sample_id']=='analytics_dashboard')['codes']!=['watch_registration_not_in_lifecycle']:
        raise ValueError('watch_failure_must_remain_reported')
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if manifest.get('external_source_required_at_runtime') is not False:raise ValueError('standalone_engine_required')
    if any(hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):
        raise ValueError('engine_manifest_mismatch')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):
        raise ValueError('historical_evidence_changed')
    retained={}
    for name in ('ignored_class_v62_initial','ignored_class_v62_closed','composed_tests_v54',
                 'primitive_watch_artifact_v58_closed','primitive_watch_v62_actual_scope_closed'):
        retained[name]=read(DEST/name/'result.json')
        for p in (DEST/name).rglob('*'):
            if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    historical_literal=read(DEST/'literal_numeric_range_v60_production_closed/result.json')
    if not historical_literal['successful'] or historical_literal['tests_run']!=33:raise ValueError('v60_receipt_missing')
    for p in (DEST/'literal_numeric_range_v60_production_closed').rglob('*'):
        if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    for name,sha in core.items():files[(SYSTEM/name).relative_to(ROOT).as_posix()]=sha
    for p in (Path(__file__).resolve(),DEST/'before/input_sha256.json'):
        files[p.relative_to(ROOT).as_posix()]=hashed(p)
    record={
        'status':'source_owned_ignored_class_and_literal_range_repairs_current_focused_verified',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'thresholds_or_model_budget_relaxed':False,'historical_results_overwritten':False,
        'engine_file_count':len(manifest['files']),'current_full_regression_complete':False,
        'current_full68_complete':False,'current_receipts':receipts,
        'historical_v60_literal_range_receipt_not_current_full_regression':historical_literal,
        'production_changes':[
            'Vue literal numeric loops become a physical San 1..N iterable only for paired registered owners and matching element/scope/key proof.',
            'Ignored s-class becomes a real Source-owned class binding; finite conditions retain independent branches and zero-value behavior.',
            'Dynamic class arrays use Source-equivalent recursive string/array/object normalization with explicit reactive operands; no Array.join shortcut or hidden data-store reads.',
            'Source array-contained literal classes and separate static class attributes are both retained; duplicate ignored directives do not duplicate real classes.',
            'Fresh Source/owner/element/helper-body/operand proof is required on re-entry. Altered helpers, changed Source, unknown calls, changed scopes/tokens or native shadowing remain diagnostic.',
            'The existing production validator, normalization dispatcher and shared generation/repair prompts are updated; no component-name branches or full Source-to-San compiler.',
        ],
        'evidence_limits':[
            'The watcher staging test now waits for the actual 800ms Source startup before clicking and asserts all five real theme/view states. Production browser sampling is unchanged.',
            'The same watcher test explicitly retains raw whole-DOM mismatches from independent child range/class/style defects; it no longer misattributes them to the root watcher capability.',
            'The watcher queue/artifact remains staged, not admitted into production by these focused tests.',
            'Class fixture controls prove nested array/object values and reactive root changes against actual browser DOM; the actual frozen child classes have before/after controls.',
        ],
        'retained_red_receipts':retained,
        'remaining_per_sample':{r['sample_id']:{'codes':r['codes'],'dimensions':r['assessment']['dimensions'],
            'accepted_artifact_passed':r['candidate_gate']['accepted_artifact_passed']} for r in rows},
        'remaining_work':[
            'Complete Source-owned default-watch scheduling and failure/recovery publication, plus shared record/array notification rules.',
            'Repair remaining malformed inline style representation using independent Source/owner/value proofs, not aggregate visual-score waivers.',
            'Run current full regression and all 68 known artifacts, keeping all 51 historical passes and immutable original results.',
            'Freeze the final implementation, verify a matching Worker, then launch the next full70 real-model batch.',
        ],
        'implementation_sha256':core,'evidence_sha256':files,
    }
    write_once(out/'summary.json',record)
    for i,name in enumerate(files):write_bytes(out/'inputs'/(str(i).zfill(4)+Path(name).suffix),(ROOT/name).read_bytes())
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/literal_class_v62_review/summary.json").read_bytes())\nrecord["current_receipts"]',
        'record["production_changes"]','record["evidence_limits"]','record["retained_red_receipts"]',
        'record["historical_v60_literal_range_receipt_not_current_full_regression"]',
        'record["remaining_per_sample"]','record["remaining_work"]',
    ]
    scope={};cells=[]
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'class-v62-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,'metadata':{'execution':{
        'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'focused_tests':30,'staged_tests':14,'new70_started':False}))


if __name__=='__main__':main()
