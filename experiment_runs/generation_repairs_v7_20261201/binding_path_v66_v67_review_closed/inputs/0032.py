"""Seal staging evidence; explicitly do not claim production admission."""
import ast
import json
from pathlib import Path
from analyze_coverage import read,hashed,write_once
from repair_v7_corpus import DEST
from replay_general_repairs_v3 import binding
from run_experiment import ROOT,write_once as write_bytes
from verify_heartbeat_recovery_v1 import seal


def main():
    out=DEST/'binding_path_v66_v67_review_closed'
    if out.exists():raise ValueError('immutable_review_exists')
    core=binding()
    phases={'literal_binding_tests':'literal_prop_style_v66_observable_closed',
            'path_publication_tests':'path_owned_group_v67_computed_closed'}
    expected={'literal_binding_tests':8,'path_publication_tests':4}
    receipts={};files={}
    for label,phase in phases.items():
        folder=DEST/phase;protocol=read(folder/'protocol.json');receipt=read(folder/'result.json')
        if protocol['implementation_sha256']!=core:raise ValueError('core_changed')
        if not receipt['successful'] or receipt['tests_run']!=expected[label]:raise ValueError('complete_green_focused_evidence_required')
        receipts[label]=receipt
        for p in folder.rglob('*'):
            if p.is_file():files[p.relative_to(ROOT).as_posix()]=hashed(p)
    red={}
    for phase in ('literal_prop_style_v66_initial','literal_prop_style_v66_closed',
                  'literal_prop_style_v66_source_untyped_closed','literal_prop_style_v66_runtime_closed',
                  'path_owned_group_v67_initial'):
        folder=DEST/phase;red[phase]=read(folder/'result.json')
        for name in ('protocol.json','result.json','test.log'):
            p=folder/name;files[p.relative_to(ROOT).as_posix()]=hashed(p)
    for name in ('experiment_runs/v66_literal_prop_style_stage.cjs',
                 'experiment_runs/v67_path_owned_group_stage.mjs',
                 'experiment_runs/inspect_remaining_watch_owners_v66.cjs',
                 'migration_system/tests/test_literal_prop_style_v66.py',
                 'migration_system/tests/test_path_owned_group_v67.py'):
        files[name]=hashed(ROOT/name)
    files[Path(__file__).resolve().relative_to(ROOT).as_posix()]=hashed(Path(__file__).resolve())
    if any(hashed(ROOT/name)!=sha for name,sha in read(DEST/'before/input_sha256.json').items()):raise ValueError('original_evidence_changed')
    record={'status':'source_binding_and_path_publication_capabilities_verified_not_production_admitted',
        'objective_complete':False,'production_admission':False,'new70_started':False,
        'model_calls':0,'cloud_database_access':False,'original_evidence_unchanged':True,
        'current_focused_receipts':receipts,'retained_red_receipts':red,
        'findings':[
            'A Source numeric or boolean literal passed to a registered child must remain a typed one-way San expression, not an HTML-style string.',
            'Array-form Vue props are untyped; an invented restrictive Target DataTypes declaration cannot justify coercion. The staged rule restores DataTypes.any only for that Source declaration.',
            'One malformed color-style concatenation can be repaired only with exact Source owner, element, loop/condition context, property and operand evidence. Other styles and units are not guessed.',
            'Native San data-type enforcement makes the original string numeric prop an actual render failure in the control fixture. A separate type-correct control retains the malformed CSS defect.',
            'A failed watch must advance oldValue before the callback. A later unrelated descendant mutation must not publish an earlier parked child update.',
            'Path subscriptions must retain Target native computed-slot notifications in addition to Source inputs. Omitting the normalized slot produced the retained red control.',
        ],
        'verification':[
            'Literal binding tests cover real DOM/types, both initial and changed RGB colors, Source/Target declaration mismatch, native DOM exclusions, owner/alias/context drift, negative zero, re-entry, and actual frozen generated component bindings.',
            'Path-group tests use pinned Vue as oracle for storage failure, recovery, child-only changes and callback oldValue. An intentionally overbroad path matcher really releases the wrong parked DOM.',
            'No template/DOM differences are ignored, no quality thresholds relaxed, no full Source-to-San compiler, proxy or alternative loading format introduced.',
        ],
        'remaining_work':[
            'Keep production core fixed until full_known_corpus_gate_v65 terminates and its binding audit completes.',
            'Integrate the Source-owned literal/inline-style rule before the whole-artifact primitive-watch transform, then verify its readonly validator and real normalization dispatcher.',
            'Derive and verify complete Source/Target path ownership, typed shared-record notifications, callback/lifecycle ordering and whole-artifact provenance before admitting the multi-owner watch runtime.',
            'Resolve remaining real component failures, run matching full regression and known-corpus checks, freeze the final version and matching Worker, then launch the next full70 real-model batch.',
        ],'implementation_sha256':core,'evidence_sha256':files,
        'retained_incomplete_archive':'binding_path_v66_v67_review (Windows path length; not a completed/sealed review)',
        'archive_index':{str(i).zfill(4)+Path(name).suffix:name for i,name in enumerate(files)}}
    write_once(out/'summary.json',record)
    for archived,name in record['archive_index'].items():write_bytes(out/'inputs'/archived,(ROOT/name).read_bytes())
    cells=[];namespace={}
    sources=[
        'import json\nfrom pathlib import Path\nroot=next(p for p in [Path.cwd(),*Path.cwd().parents] if (p/"experiment_runs").is_dir())\n'
        'record=json.loads((root/"experiment_runs/generation_repairs_v7_20261201/binding_path_v66_v67_review_closed/summary.json").read_bytes())\nrecord["current_focused_receipts"]',
        'record["findings"]','record["verification"]','record["retained_red_receipts"]','record["remaining_work"]']
    for index,source in enumerate(sources,1):
        tree=ast.parse(source);exec(compile(ast.Module(body=tree.body[:-1],type_ignores=[]),'<review>','exec'),namespace)
        value=eval(compile(ast.Expression(tree.body[-1].value),'<review>','eval'),namespace)
        cells.append({'cell_type':'code','id':'binding-path-'+str(index),'metadata':{},'source':source,
            'execution_count':index,'outputs':[{'output_type':'execute_result','execution_count':index,
            'metadata':{},'data':{'text/plain':repr(value)}}]})
    write_once(out/'review.ipynb',{'nbformat':4,'nbformat_minor':5,
        'metadata':{'execution':{'runner':'local_python_ast_cells','executed_cells':len(cells)}},'cells':cells})
    if core!=binding() or any(hashed(ROOT/name)!=sha for name,sha in files.items()):raise ValueError('frozen_evidence_changed')
    seal(out)
    print(json.dumps({'status':record['status'],'focused_tests':12,'production_admission':False,'new70_started':False}))


if __name__=='__main__':main()
