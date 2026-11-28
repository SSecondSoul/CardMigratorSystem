"""Read live batch jobs/call states without the business lock or any writes."""
import argparse,json,time
from sqlalchemy import select
from run_experiment import batch_dir,read_json,imports,assert_frozen


def observe(folder):
    result={'batch_id':folder.name,'scope':'read_only_live_observation_not_a_quality_verdict',
        'business_writes':False,'model_calls_triggered_by_observer':0}
    engine=None
    try:
        from card_migration_system.persistence.database import engine_for_settings
        from card_migration_system.persistence.migrations import jobs,calls
        from card_migration_system.persistence.worker_health import workers
        load,_,_,_,_,_=imports();protocol=read_json(folder/'protocol.json')
        settings=load(config_file=protocol['system_config']);expected=assert_frozen(folder,settings)
        checkpoint=read_json(folder/'checkpoint.json')
        ids=[row['migration_id'] for row in checkpoint['jobs'].values() if row.get('migration_id')]
        engine=engine_for_settings(settings)
        with engine.connect() as connection:
            health=connection.execute(select(workers.c.binding_sha256).where(
                workers.c.state=='migration_worker',workers.c.last_seen>time.time()-35)).scalars().all()
            job_rows=connection.execute(select(jobs.c.id,jobs.c.status,jobs.c.stage,jobs.c.stop_reason,jobs.c.updated_at)
                .where(jobs.c.id.in_(ids))).mappings().all() if ids else []
            call_rows=connection.execute(select(calls.c.job_id,calls.c.ordinal,calls.c.status,calls.c.request_sha256,
                calls.c.started_at,calls.c.finished_at).where(calls.c.job_id.in_(ids))
                .order_by(calls.c.started_at)).mappings().all() if ids else []
        result.update(database_connected=True,matching_workers=sum(v==expected for v in health),
            frozen_binding_verified=True,checkpoint_status=checkpoint['status'],
            collected=len(checkpoint['results']),submitted_jobs=len(ids),
            active_sample=checkpoint.get('active_sample'),active_migration_id=checkpoint.get('active_migration_id'),
            jobs=[dict(r) for r in job_rows],calls=[dict(r) for r in call_rows],
            live_started_call_count=sum(r['status']=='started' for r in call_rows),
            returned_call_count=sum(r['status']=='returned' for r in call_rows),
            unknown_call_count=sum(r['status']=='unknown' for r in call_rows))
    except Exception as error:
        args=getattr(getattr(error,'orig',None),'args',())
        result.update(database_connected=False,error_type=type(error).__name__,
            driver_code=args[0] if args and isinstance(args[0],int) else None)
    finally:
        if engine is not None:engine.dispose()
    return result


def main():
    p=argparse.ArgumentParser();p.add_argument('--batch',required=True);a=p.parse_args()
    result=observe(batch_dir(a.batch));print(json.dumps(result,ensure_ascii=True),flush=True)
    return 0 if result.get('database_connected') else 2


if __name__=='__main__':raise SystemExit(main())
