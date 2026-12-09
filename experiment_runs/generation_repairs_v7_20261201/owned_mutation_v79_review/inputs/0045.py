"""Freeze typed subscription and automatic mutation-emitter capability evidence."""
import ast
import json
import subprocess
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from replay_general_repairs_v3 import binding
from repair_v7_corpus import DEST
from run_experiment import ROOT,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'owned_mutation_v79_review'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding();tests=read(DEST/'owned_mutation_planner_v79_offset_closed/result.json')
    typed=read(DEST/'committed_dependency_group_v78_initial/result.json')
    if not tests['successful'] or tests['tests_run']!=5 or not typed['successful']:raise ValueError('closed_capability_tests_required')
    files={};plans={}
    for phase in ['owned_mutation_planner_v79_initial','owned_mutation_planner_v79_body_closed',
        'owned_mutation_planner_v79_native_closed','owned_mutation_planner_v79_offset_closed',
        'committed_dependency_group_v78_initial']:
        for path in (DEST/phase).rglob('*'):
            if path.is_file():files[path.relative_to(ROOT).as_posix()]=hashed(path)
    for name in ['experiment_runs/v79_owned_mutation_planner_stage.cjs','experiment_runs/v78_committed_dependency_group_stage.mjs',
        'experiment_runs/v73_owner_notice_routes_stage.cjs','experiment_runs/v71_owned_record_notices_stage.mjs',
        'migration_system/tests/test_owned_mutation_planner_v79.py','migration_system/tests/test_committed_dependency_group_v78.py',
        'experiment_runs/record_owned_mutation_v79_review.py']:
        files[name]=hashed(ROOT/name)
    for sample in ['TaskManager','MonitoringDashboard']:
        row=next(r for r in read(DEST/'before/corpus.json') if r['sample']['id']==sample)
        source_path=ROOT/'experiment_runs'/row['batch']/row['sample']['frozen_vue']
        code_path=DEST/'frontend_v77_remaining_three'/sample/'candidate.san'
        proc=subprocess.run(['node',str(ROOT/'experiment_runs/v79_owned_mutation_planner_stage.cjs')],
            input=json.dumps({'source':source_path.read_text(encoding='utf8'),'code':code_path.read_text(encoding='utf8')}),
            text=True,encoding='utf8',capture_output=True,check=True,timeout=40)
        plan=json.loads(proc.stdout)
        if plan.get('error') or not plan['eligible'] or plan['production_admission']:raise ValueError('source_owned_preview_required')
        write_once(out/sample/'uninstalled-runtime-proposal.json',plan)
        plans[sample]={'source_sha256':hashed(source_path),'target_sha256':hashed(code_path),'methods':plan['methods'],
            'edit_count':len(plan['edits']),'production_admission':False}
    record={'status':'typed_committed_dependencies_and_automatic_owned_mutations_capability_verified_not_production',
        'objective_complete':False,'new70_started':False,'model_calls':0,'cloud_database_access':False,
        'current_production_change_remains':'readonly_map_v77','production_core_unchanged_during_capability_work':True,
        'typed_dependencies':typed,'automatic_mutation_tests':tests,'actual_proposals':plans,
        'evidence_limits':[
            'Only full normalized Source/Target method matches produce mutation-site proposals; component and method names are not built-in branches.',
            'Two-stage binding renaming handles local aliases; assignment values consumed by surrounding expressions, compound updates and unsupported overlapping sites are not rewritten.',
            'Parser ranges must be finite, ordered and within the actual script. An early static-only green did not catch cloneNode dropping ranges; the subsequent real-browser red exposed it. Old receipts remain unchanged; the final five-test receipt includes the native browser control.',
            'Source-intended root push is physically restored from a matching model immutable spread assignment, not declared alias-equivalent without repair.',
            'Native San views respond to automatically selected record writes and owner notice routes in a normal-flow fixture. Runtime registration in that fixture is still explicit.',
            'Source program captures/intrinsics, ordinary graph closure, full Source read derivation, multi-owner hooks, error scheduling and whole-artifact regeneration remain required. No production diagnostic is suppressed by this capability.',
        ],'remaining_work':['Prove and emit complete ordinary owner registration and committed typed Source dependencies.',
            'Compose exact Source deep-watch callbacks, mutation notices, native computed slots and child lifecycle behavior.',
            'Complete matching full production regression/replay, resolve input-policy evidence, freeze matching Worker, then launch next full70.'],
        'implementation_sha256':core,'evidence_sha256':files,
        'archive_index':{str(i).zfill(4)+Path(name).suffix:name for i,name in enumerate(files)}}
    write_once(out/'summary.json',record)
    for archived,name in record['archive_index'].items():write_bytes(out/'inputs'/archived,(ROOT/name).read_bytes())
    sources=['import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/owned_mutation_v79_review/summary.json").read_bytes())\nrecord["automatic_mutation_tests"]',
        'record["typed_dependencies"]','record["actual_proposals"]','record["evidence_limits"]','record["remaining_work"]']
    cells=[];scope={}
    for i,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),scope)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),scope)
        cells.append({'cell_type':'code','id':'owned-v79-'+str(i),'metadata':{},'source':source,'execution_count':i,
            'outputs':[{'output_type':'execute_result','execution_count':i,'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('evidence_changed')
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('historical_inputs_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'tests':5,'typed_tests':2,'notebook_cells':len(cells),'new70_started':False}))


if __name__=='__main__':main()
