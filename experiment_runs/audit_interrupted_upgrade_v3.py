"""Read-only upgrade preconditions; no binding waiver or execution permission.

The actual checkpoint is inspected only in an in-memory clone of the frozen
job's SQLite rows. Neither a graph node nor a model is invoked.
"""
import ast
import base64
from collections import Counter
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace
import time

import run_experiment as runner
from analyze_coverage import read,hashed,write_once
from verify_execution_db_recovery_v3 import DEST,BATCH,KEY,source_binding,PROJECT
from verify_heartbeat_recovery_v1 import seal
from run_worker_diagnostic import diagnostic


def methods(path):
    tree=ast.parse(path.read_text(encoding='utf-8'))
    cls=next(x for x in tree.body if isinstance(x,ast.ClassDef) and x.name=='MigrationService')
    return {x.name:ast.dump(x,include_attributes=False) for x in cls.body if isinstance(x,(ast.FunctionDef,ast.AsyncFunctionDef))}


def checkpoint_snapshot(job):
    from langgraph.checkpoint.sqlite import SqliteSaver
    from card_migration_system.graph.migration import build_migration_graph
    frozen=read(DEST/'before/graph_checkpoints.json')
    connection=sqlite3.connect(':memory:',check_same_thread=False)
    try:
        for name,table in frozen.items():
            if name not in ('checkpoints','writes'):raise ValueError('unexpected_checkpoint_table')
            connection.execute(table['schema'])
            for row in table['rows']:
                values=[base64.b64decode(v['base64'],validate=True) if isinstance(v,dict) and set(v)=={'base64'} else v for v in row]
                connection.execute('INSERT INTO '+name+' VALUES ('+','.join('?' for _ in values)+')',values)
        connection.commit()
        saver=SqliteSaver(connection)
        # Only job metadata is used during graph construction/get_state. This
        # object has no generator, model, DB update or artifact-write methods.
        observer=SimpleNamespace(job=lambda key:job)
        compiled=build_migration_graph(observer,KEY,saver,object())
        state=compiled.get_state({'configurable':{'thread_id':'migration:'+KEY}})
        if state.values.get('migration_id')!=KEY or state.values.get('request_sha256')!=job.request_sha256:
            raise ValueError('checkpoint_request_identity_mismatch')
        def revision(name):
            value=state.values.get(name)
            return {'number':value['number'],'sha256':value['file']['sha256'],
                'path':value['file']['relative_path']} if value else None
        return {'checkpoint_id':state.config['configurable']['checkpoint_id'],
            'next_nodes':list(state.next),'round':state.values.get('round'),
            'current':revision('current'),'candidate':revision('candidate'),
            'pending_tasks':[{'name':t.name,'has_error':bool(t.error)} for t in state.tasks],
            'graph_nodes_executed':0}
    finally:connection.close()


def main():
    from sqlalchemy import text,select
    from card_migration_system.persistence.worker_health import workers
    from card_migration_system.persistence.migrations import jobs,calls,files
    from card_migration_system.persistence.schema_v1 import inputs
    from card_migration_system.application.migrations import binding
    from card_migration_system.reporting.identity import digest
    from card_migration_system.runtime import profile
    from card_migration_system.adapters.model import ModelExchange,inspect_response
    output=DEST/'continuation_audit'
    if output.exists():raise ValueError('immutable_audit_already_exists')
    proof=read(DEST/'regression/test-results.json')
    if not proof['successful'] or proof['implementation_sha256']!=source_binding():
        raise ValueError('verified_current_implementation_required')
    for folder in ('before','user_diagnostic','red','regression','cloud','review'):
        root=DEST/folder
        for line in (root/'SHA256SUMS.txt').read_text(encoding='utf-8').splitlines():
            fingerprint,relative=line.split('  ',1)
            if hashed(runner.inside(root/relative,root))!=fingerprint:raise ValueError('frozen_proof_changed')
    for name,fingerprint in read(DEST/'before/batch_files_sha256.json').items():
        if hashed(BATCH/name)!=fingerprint:raise ValueError('interrupted_batch_changed')
    old_methods=methods(DEST/'before/implementation/src/card_migration_system/application/migrations.py')
    new_methods=methods(PROJECT/'src/card_migration_system/application/migrations.py')
    changed_methods=sorted(k for k in old_methods.keys()|new_methods.keys() if old_methods.get(k)!=new_methods.get(k))
    if changed_methods!=['invoke','update']:raise ValueError('unexpected_application_semantics_change')
    load,Service,*_=runner.imports()
    settings=load(config_file=read(BATCH/'protocol.json')['system_config'])
    base=Service(settings)
    try:
        with base.engine.connect() as c:
            online=c.scalar(select(workers.c.id).where(workers.c.state=='migration_worker',workers.c.last_seen>time.time()-35).limit(1))
            if online:raise ValueError('worker_online_audit_not_quiescent')
            row=c.execute(select(jobs.c.id,jobs.c.input_id,jobs.c.status,jobs.c.stage,jobs.c.request,jobs.c.request_sha256,jobs.c.binding,jobs.c.cancel_requested).where(jobs.c.id==KEY)).mappings().one()
            call_rows=c.execute(select(calls.c.ordinal,calls.c.status,calls.c.request_sha256,calls.c.receipt).where(calls.c.job_id==KEY).order_by(calls.c.ordinal)).mappings().all()
            registered=c.execute(select(files).where(files.c.job_id==KEY)).mappings().all()
            source=c.execute(select(inputs).where(inputs.c.id==row['input_id'])).mappings().one()
            total_calls=c.scalar(text('SELECT COUNT(*) FROM migration_model_calls'))
        expected_files=read(DEST/'before/database_metadata.json')['files']
        if sorted((x['relative_path'],x['sha256']) for x in expected_files)!=sorted((x['relative_path'],x['sha256']) for x in registered):
            raise ValueError('registered_artifact_inventory_changed')
        for item in registered:base.storage.read(item['relative_path'],item['sha256'])
        request=row['request']
        if row['cancel_requested'] or row['status']!='running':raise ValueError('job_state_changed_requires_review')
        if request['source_sha256']!=source['sha256'] or digest(request)!=row['request_sha256']:
            raise ValueError('source_or_request_identity_mismatch')
        base.storage.read(source['relative_path'],source['sha256'])
        if request['runtime']!=profile(settings):raise ValueError('runtime_profile_changed')
        old_binding=row['binding'];new_binding=binding(settings)
        if old_binding!=read(BATCH/'protocol.json')['binding']:raise ValueError('original_binding_changed')
        if any(old_binding[k]!=new_binding[k] for k in ('legacy','ssm','protocol')):
            raise ValueError('quality_engine_or_protocol_changed')
        if [(x['ordinal'],x['status'],x['request_sha256']) for x in call_rows]!=[
                (x['ordinal'],x['status'],x['request_sha256']) for x in read(DEST/'before/database_metadata.json')['calls']]:
            raise ValueError('model_ledger_changed')
        reviewed=[]
        for item in call_rows:
            if item['status']!='returned' or not item['receipt']:raise ValueError('unknown_or_started_call_blocks_resume')
            number=item['ordinal'];prefix=f'migrations/{KEY}/calls/{number}/'
            mapping={x['relative_path']:x for x in registered}
            def payload(name):
                ref=mapping[prefix+name]
                return base.storage.read(ref['relative_path'],ref['sha256'])
            receipt=json.loads(payload('receipt.json'));message=json.loads(payload('request.json'))
            if receipt!=item['receipt'] or receipt['request_sha256']!=item['request_sha256'] or digest(message['messages'])!=item['request_sha256']:
                raise ValueError('call_request_or_receipt_identity_mismatch')
            checked=inspect_response(ModelExchange(receipt['http_status'],payload('response.json')),request['runtime']['model']['model'])
            if not receipt['valid'] or not checked['valid'] or checked['usage']!=receipt['usage']:
                raise ValueError('returned_response_or_usage_invalid')
            reviewed.append({'ordinal':number,'status':'returned','usage':receipt['usage'],
                'request_sha256':item['request_sha256'],'response_sha256':mapping[prefix+'response.json']['sha256']})
        snapshot=checkpoint_snapshot(SimpleNamespace(**row))
        local=sqlite3.connect(settings.graph_database.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            latest=local.execute('SELECT checkpoint_id FROM checkpoints WHERE thread_id=? ORDER BY checkpoint_id DESC LIMIT 1',('migration:'+KEY,)).fetchone()
        finally:local.close()
        if latest[0]!=snapshot['checkpoint_id']:raise ValueError('live_checkpoint_changed')
        used=sum(x['usage']['total_tokens'] for x in reviewed)
        remaining=max(0,request['authorization']['max_calls']-len(reviewed))
        if used>=request['authorization']['usage_stop_tokens']:remaining=0
        with base.engine.connect() as c:
            if c.scalar(text('SELECT COUNT(*) FROM migration_model_calls'))!=total_calls:
                raise ValueError('model_ledger_changed_during_audit')
        report={'status':'evidence_preconditions_verified_execution_not_admitted',
            'migration_id':KEY,'source_sha256':source['sha256'],'request_sha256':row['request_sha256'],
            'registered_artifacts_verified':len(registered),'calls':reviewed,'checkpoint':snapshot,
            'application_methods_changed':changed_methods,'old_binding':old_binding,
            'current_binding':new_binding,'old_binding_digest':digest(old_binding),
            'current_binding_digest':digest(new_binding),'same_legacy_ssm_and_runtime':True,
            'known_total_tokens':used,'remaining_calls_with_original_usage_stop':remaining,
            'model_call_authorization':request['authorization'],'model_calls_during_audit':0,
            'database_writes':0,'original_job_recreated':False,'old_protocol_modified':False,
            'cross_version_resume_currently_supported':False,
            'requires_explicit_upgrade_admission_before_execution':True}
        write_once(output/'audit.json',report)
        seal(output)
        print(json.dumps({'status':report['status'],'registered_artifacts_verified':len(registered),
            'returned_calls_verified':len(reviewed),'next_nodes':snapshot['next_nodes'],
            'checkpoint_round':snapshot['round'],'known_total_tokens':used,
            'remaining_calls_under_original_budget':remaining,'model_calls':0,
            'database_writes':0,'cross_version_resume_currently_supported':False}),flush=True)
    finally:base.close()


if __name__=='__main__':
    try:main()
    except Exception as error:
        print(json.dumps({'status':'blocked','diagnostic':diagnostic(error)}),flush=True)
        raise SystemExit(2)
