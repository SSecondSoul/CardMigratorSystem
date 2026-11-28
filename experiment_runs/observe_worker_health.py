"""Read cloud heartbeat identity without the shared business mutation lock."""
import json,time
from sqlalchemy import select
from run_experiment import imports


def main():
    result={'scope':'read_only_worker_health_no_business_lock','cloud_business_writes':False,'model_calls':0}
    engine=None
    try:
        from card_migration_system.persistence.database import engine_for_settings
        from card_migration_system.persistence.worker_health import workers
        load,_,_,binding,_,digest=imports()
        settings=load(config_file='configs/mysql_multi_user.local.toml')
        expected=digest(binding(settings));engine=engine_for_settings(settings)
        with engine.connect() as connection:
            rows=connection.execute(select(workers.c.state,workers.c.last_seen,workers.c.binding_sha256)
                .where(workers.c.last_seen>time.time()-35)).all()
        result.update(database_connected=True,recent_workers=len(rows),
            matching_migration_workers=sum(r.state=='migration_worker' and r.binding_sha256==expected for r in rows),
            expected_binding_sha256=expected)
    except Exception as error:
        # Never print raw DB exception strings, SQL parameters or credentials.
        args=getattr(getattr(error,'orig',None),'args',())
        result.update(database_connected=False,error_type=type(error).__name__,
            driver_code=args[0] if args and isinstance(args[0],int) else None)
    finally:
        if engine is not None:engine.dispose()
    print(json.dumps(result,ensure_ascii=True),flush=True)
    return 0 if result.get('matching_migration_workers') else 2


if __name__=='__main__':raise SystemExit(main())
