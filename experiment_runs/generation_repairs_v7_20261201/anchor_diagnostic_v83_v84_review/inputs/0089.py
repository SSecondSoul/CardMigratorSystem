"""Freeze normal-anchor evidence and explicitly unadmitted real-flow probes."""
import ast
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,SYSTEM,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'anchor_diagnostic_v83_v84_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();checks={}
    for phase,count in [('source_render_anchors_v83_owned_closed',6),('diagnostic_owned_group_v84_both_components',5)]:
        receipt=read(DEST/phase/'result.json')
        if not receipt['successful'] or receipt['tests_run']!=count:raise ValueError('closed_receipt_required:'+phase)
        if read(DEST/phase/'protocol.json')['implementation_sha256']!=core:raise ValueError('current_core_required:'+phase)
        checks[phase]=receipt
    evidence={};samples={}
    phases=['source_render_anchors_v83_initial','render_anchor_composition_v83_initial','source_render_anchors_v83_owned_closed',
        'diagnostic_owned_group_v84_initial','diagnostic_owned_group_v84_flows','diagnostic_owned_group_v84_both_components']
    for phase in phases:
        for p in (DEST/phase).rglob('*'):
            if p.is_file():evidence[p.relative_to(ROOT).as_posix()]=hashed(p)
    for name in ['experiment_runs/v83_source_render_anchors_stage.cjs','experiment_runs/v84_diagnostic_owned_group_stage.cjs',
        'experiment_runs/v79_owned_mutation_planner_stage.cjs','experiment_runs/v73_owner_notice_routes_stage.cjs',
        'experiment_runs/v80_source_template_dependencies_stage.cjs','experiment_runs/v80_source_template_profile_runtime_stage.mjs',
        'experiment_runs/v78_committed_dependency_group_stage.mjs','experiment_runs/v71_owned_record_notices_stage.mjs',
        'migration_system/tests/test_source_render_anchors_v83.py','migration_system/tests/test_render_anchor_composition_v83.py',
        'migration_system/tests/test_diagnostic_owned_group_v84.py','experiment_runs/record_anchor_diagnostic_v83_v84.py',
        'experiment_runs/audit_composed_v81.py']:
        evidence[name]=hashed(ROOT/name)
    for sample in ['TaskManager','MonitoringDashboard']:
        row=next(r for r in read(DEST/'before/corpus.json') if r['sample']['id']==sample)
        source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue'];target_path=DEST/'frontend_v77_remaining_three'/sample/'candidate.san'
        source=source_path.read_text(encoding='utf8');code=target_path.read_text(encoding='utf8');payload=json.dumps(dict(source=source,code=code))
        def run(script):return json.loads(subprocess.run(['node',str(ROOT/'experiment_runs'/script)],input=payload,
            capture_output=True,text=True,encoding='utf8',check=True,timeout=70).stdout)
        anchor=run('v83_source_render_anchors_stage.cjs');proposal=run('v84_diagnostic_owned_group_stage.cjs')
        if proposal.get('error') or not proposal['eligible'] or proposal['production_admission'] or proposal['diagnostic_waiver_allowed']:
            raise ValueError('diagnostic_preview_not_correctly_isolated')
        write_once(out/sample/'render-anchors.json',anchor)
        write_bytes(out/sample/'DIAGNOSTIC_ONLY_UNPROVEN.san',proposal.pop('code').encode('utf8'))
        write_once(out/sample/'unproven-assembly.json',proposal)
        samples[sample]={'source_file_sha256':hashed(source_path),'target_parent_file_sha256':hashed(target_path),
            'source_evaluation_input_sha256':sha256(source.encode()).hexdigest(),'target_evaluation_input_sha256':sha256(code.encode()).hexdigest(),
            'original_files_unchanged':True,'newline_normalized_test_inputs_not_byte_identity_claim':True,
            'normal_flow_watch_anchors':anchor['watchers'],'mutation_methods':proposal['mutation_methods'],
            'source_profile_proven_owners':sum(owner['source_profile_proven'] for owner in proposal['owners']),
            'unproven_broad_owners':[owner['path'] for owner in proposal['owners'] if owner['unsafe_broad_dependency_fallback']],
            'production_admission':False,'diagnostic_waiver_allowed':False,
            'candidate_bytes':(out/sample/'DIAGNOSTIC_ONLY_UNPROVEN.san').stat().st_size}
    manifest=read(SYSTEM/'engine/MANIFEST.json')
    if any(hashed(SYSTEM/'engine'/name)!=row['bundled_sha256'] for name,row in manifest['files'].items()):raise ValueError('engine_manifest_mismatch')
    record={'status':'normal_render_anchor_and_real_model_artifact_flows_diagnostic_verified_not_production_admission',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,'checks':checks,'samples':samples,
        'facts':[
            'A whole-body matched transitive Source callback can guarantee replacement of an unconditionally render-read own data root with a fresh object/array on normal completion. This is not an exception-path or computed-cache equivalence proof.',
            'Conditional writes, early returns, hidden branch-only reads, readonly props, state/method name collisions and changed Target method bodies do not supply that anchor.',
            'The native browser composition verifies that a recovered parent statistics render does not release a child whose new array iteration dependency has never been successfully committed.',
            'Generic diagnostic assembly modifies existing model-produced San methods, watcher registration, notices and existing Target condition snapshots. It does not create a Source-derived component/template/style or add a component loading path.',
            'The frozen TaskManager configured flows cover initial rows, completed-state toggle, selecting and commenting, settings default-view selection and new-task description editing/closing. MonitoringDashboard flows cover acknowledging and resolving an alert.',
            'Visible row and detail behavior is checked, not a reflection-based universal identity guarantee. The earlier test name mentioning identity is retained in its old receipt; the final test name and scope explicitly describe view observations.',
        ],
        'strict_limits':[
            'The diagnostic root and some chart owners deliberately use a broad dependency fallback. It is known not to establish exact Source error-recovery behavior; production_admission and diagnostic_waiver_allowed remain false.',
            'Existing child-native watchers/hooks are preserved in the diagnostic without equivalence certification. Complete Source/Target ownership, intrinsic/ordinary state closure, child lifecycle and callback scheduling, exact computed invalidation, and whole-artifact regeneration still gate production.',
            'No production validator finding is suppressed and no original run is relabelled. These examples do not replace full static, structure, visual, failure/recovery and representative-action gates.',
            'Seed/epoch input alignment remains staging-only; native timers and independent elapsed time are retained. The tests use newline-normalized text while preserving original file hashes.',
        ],
        'remaining_work':['Replace the diagnostic broad dependency fallback with complete Source-owned invalidation/commit proofs.',
            'Complete hooks, child watch behavior, mutation/callback ownership and whole-artifact reentry, then admit only the verified production composition.',
            'Finish and audit the current four complete-regression partitions and full68 replay, freeze the matching final Worker, then launch the next real full70 batch.'],
        'implementation_sha256':core,'evidence_sha256':evidence,
        'archive_index':{str(i).zfill(4)+Path(name).suffix:name for i,name in enumerate(evidence)}}
    write_once(out/'summary.json',record)
    for archived,name in record['archive_index'].items():write_bytes(out/'inputs'/archived,(ROOT/name).read_bytes())
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/anchor_diagnostic_v83_v84_review/summary.json").read_bytes())\nrecord["checks"]',
        'record["samples"]','record["facts"]','record["strict_limits"]','record["remaining_work"]']
    cells=[];scope={}
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'anchor-diagnostic-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in evidence.items()):raise ValueError('evidence_changed')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('originals_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'anchor_tests':6,'diagnostic_tests':5,'notebook_cells':len(cells),'new70_started':False}))


if __name__=='__main__':main()
