"""Native FastAPI routes for the existing real migration application service."""
import time
from fastapi import APIRouter, Depends, Request
from starlette.responses import JSONResponse
from sqlalchemy import select
from ...application.migrations import MigrationService
from ...application.service import fields, ServiceError
from ...runtime import readiness
from ...persistence.database import transaction
from ...persistence.worker_health import WorkerHealth
from ...persistence.runtime_lock import execution_guard
from ...contracts.production_scope import production_scope
from .http import ContractRoute, download, json_body, record_methods


def register_migration_routes(app, base):
    service = MigrationService(base)
    router = APIRouter(route_class=ContractRoute)

    @router.get('/api/v1/system/readiness')
    def system_readiness():
        result = readiness(base.settings)
        with transaction(base.engine) as session:
            workers = session.scalars(select(WorkerHealth).where(
                WorkerHealth.state == 'migration_worker', WorkerHealth.last_seen > time.time() - 30)).all()
        result['worker_online'] = bool(workers)
        result['support_scope'] = production_scope()
        return result

    @router.post('/api/v1/migrations')
    def create_migration(request: Request, payload=Depends(json_body)):
        owner = request.state.account['user']['id'] if base.settings.auth_mode == 'multi_user' else None
        return JSONResponse(service.create(payload, request.headers.get('Idempotency-Key'), owner_id=owner), status_code=202)

    @router.get('/api/v1/migrations')
    def list_migrations(request: Request):
        owner = None
        if base.settings.auth_mode == 'multi_user':
            if request.query_params.get('scope') == 'all':
                if request.state.account['user']['role'] != 'admin':
                    raise ServiceError('admin_required', 403)
            else:
                owner = request.state.account['user']['id']
        return service.list(owner_id=owner)

    @router.get('/api/v1/migrations/{key}/report')
    def migration_report(key: str):
        return service.report(key)

    @router.get('/api/v1/migrations/{key}/artifact')
    def migration_artifact(key: str):
        report = service.report(key)
        artifact = report['final_artifact']
        if not artifact:
            raise ServiceError('migration_artifact_not_available', 404)
        return download(service.read_file(key, artifact['relative_path']), report['request']['filename'].replace('.vue', '.san'))

    @router.get('/api/v1/migrations/{key}/files')
    def migration_file(key: str, request: Request):
        relative = request.query_params.get('path', '')
        return download(service.read_file(key, relative), relative.rsplit('/', 1)[-1])

    @router.post('/api/v1/migrations/{key}/cancel')
    def migration_cancel(key: str, payload=Depends(json_body)):
        fields(payload, ())
        service.cancel(key)
        return service.report(key)

    @router.post('/api/v1/migrations/{key}/resume')
    def migration_resume(key: str, payload=Depends(json_body)):
        fields(payload, ())
        with execution_guard(base.settings.runtime_dir):
            service.guard(key)
            row = service.job(key)
            if row.status not in ('review_required', 'blocked'):
                raise ServiceError('migration_not_resumable')
            if any(call['status'] != 'returned' for call in service.report(key)['calls']):
                raise ServiceError('model_response_unknown_no_automatic_retry')
            from ...application.accounts import check_resume_limit
            from ...persistence.migrations import MigrationJob
            with transaction(base.engine) as session:
                check_resume_limit(session, key)
                current = base.get(session, MigrationJob, key)
                current.status = 'queued'
                current.stop_reason = 'resume_requested'
                current.updated_at = time.time()
        return JSONResponse(service.report(key), status_code=202)

    @router.post('/api/v1/migrations/{key}/feedback')
    def migration_feedback(key: str, payload=Depends(json_body)):
        return JSONResponse(service.feedback(key, payload), status_code=201)

    record_methods(app, router)
    app.include_router(router)
