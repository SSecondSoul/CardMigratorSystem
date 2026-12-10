"""Native ASGI API; URL, JSON and authorization contracts remain unchanged."""
from contextlib import asynccontextmanager
from hmac import compare_digest
from urllib.parse import urlsplit
from uuid import uuid4
from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse, Response
from ...application.service import Service, ServiceError, fields
from .browser_session import BrowserSessions
from .http import ContractRoute, download, error_response, json_body, record_methods, static_file


def create_app(settings, *, write_token):
    if settings.public_origin and settings.auth_mode != 'multi_user':
        raise ValueError('Public origin requires multi_user authentication')
    if type(write_token) is not str or len(write_token) < 24:
        raise ValueError('write_token_must_be_at_least_24_characters')
    service = Service(settings)

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            await run_in_threadpool(service.close)

    app = FastAPI(title='CardMigrator API', lifespan=lifespan, docs_url=None,
                  redoc_url=None, openapi_url=None, redirect_slashes=False)
    app.state.migration_service = service
    app.state.allowed_port = settings.port
    app.state.methods_by_path = {}
    app.router.route_class = ContractRoute
    browser_sessions = BrowserSessions(public_https=bool(settings.public_origin))
    from .accounts import install_accounts
    accounts = install_accounts(app, service, browser_sessions)

    def boundary(request):
        host = request.headers.get('host', '')
        expected = urlsplit(settings.public_origin).netloc if settings.public_origin else None
        allowed = host == expected if expected else host in (
            f'127.0.0.1:{app.state.allowed_port}', f'[::1]:{app.state.allowed_port}')
        if not allowed:
            raise ServiceError('host_not_allowed', 403)
        origin = request.headers.get('origin')
        if origin is not None and origin != (settings.public_origin or str(request.base_url).rstrip('/')):
            raise ServiceError('origin_not_allowed', 403)
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if request.headers.get('sec-fetch-site') not in (None, 'same-origin'):
                raise ServiceError('origin_not_allowed', 403)
            if settings.auth_mode != 'multi_user':
                supplied = request.headers.get('x-cardmig-token')
                if supplied is not None:
                    if not compare_digest(supplied.encode(), write_token.encode()):
                        raise ServiceError('write_token_required', 403)
                elif request.headers.get('x-cardmig-csrf') is not None:
                    browser_sessions.authorize(request)
                else:
                    raise ServiceError('write_token_required', 403)
        accounts.authenticate(request)

    @app.middleware('http')
    async def request_boundary(request, call_next):
        request.state.request_id = uuid4().hex
        try:
            await run_in_threadpool(boundary, request)
            length = request.headers.get('content-length')
            if length is not None:
                if not length.isascii() or not length.isdecimal():
                    raise HTTPException(400)
                if int(length) > 300000:
                    raise HTTPException(413)
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 300000:
                    raise HTTPException(413)
            request._body = bytes(body)
            response = await call_next(request)
            if request.method == 'HEAD':
                response.body_iterator = _empty_body()
            await run_in_threadpool(accounts.audit, request, response.status_code)
        except Exception as error:
            response = error_response(request, error)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        return response

    for error_type in (ServiceError, HTTPException, RequestValidationError, Exception):
        app.add_exception_handler(error_type, error_response)

    @app.get('/health/live')
    def live():
        return dict(status='live', mode='development_stub', production_ready=False)

    @app.get('/api/v1/browser-session')
    def browser_session(request: Request):
        return accounts.session_response(request)

    @app.get('/health/ready')
    def ready():
        result, status = service.readiness()
        return JSONResponse(result, status_code=status)

    @app.get('/api/v1/configurations')
    def configurations():
        return dict(mode='development_stub', production_ready=False,
                    profiles=['success', 'repairable', 'regression', 'always_fail'],
                    max_repair_rounds=3, actual_model_calls=0)

    @app.get('/api/v1/generations/{generation_id}/report')
    def generation_report(generation_id: str):
        from ...application.generations import GenerationService
        return GenerationService(service).report(generation_id)

    @app.get('/api/v1/generations/{generation_id}/artifact')
    def generation_artifact(generation_id: str):
        from ...application.generations import GenerationService
        return download(GenerationService(service).download(generation_id), f'offline_generation_{generation_id}.san')

    @app.get('/api/v1/ssm-extractions')
    def extractions(request: Request):
        from ...application.extractions import ExtractionService
        raw_limit = request.query_params.get('limit', '10')
        if not raw_limit.isascii() or not raw_limit.isdecimal() or len(raw_limit) > 2 or not 1 <= int(raw_limit) <= 50:
            raise ServiceError('invalid_page_size', 400)
        return ExtractionService(service).list_records(limit=int(raw_limit), before=request.query_params.get('before'))

    @app.get('/api/v1/ssm-extractions/{extraction_id}/report')
    def extraction_report(extraction_id: str):
        from ...application.extractions import ExtractionService
        return ExtractionService(service).report(extraction_id)

    @app.get('/api/v1/ssm-extractions/{extraction_id}/artifact')
    def extraction_artifact(extraction_id: str):
        from ...application.extractions import ExtractionService
        return download(ExtractionService(service).download(extraction_id), f'ssm_{extraction_id}.json', 'application/json')

    @app.get('/')
    def workbench():
        directory = settings.project_root / 'frontend/dist'
        if not (directory / 'index.html').is_file():
            raise ServiceError('frontend_not_built', 503)
        response = static_file(directory, 'index.html')
        response.headers['Content-Security-Policy'] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; "
            "connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        return response

    @app.get('/assets/{filename:path}')
    def frontend_asset(filename: str):
        return static_file(settings.project_root / 'frontend/dist/assets', filename)

    @app.post('/api/v1/inputs')
    def create_input(request: Request, payload=Depends(json_body)):
        owner = request.state.account['user']['id'] if settings.auth_mode == 'multi_user' else None
        return JSONResponse(service.create_input(payload, owner_id=owner), status_code=201)

    @app.post('/api/v1/tasks')
    def create_task(payload=Depends(json_body)):
        return JSONResponse(service.create_task(payload), status_code=201)

    @app.get('/api/v1/tasks')
    def list_tasks():
        return dict(items=service.list_tasks())

    @app.post('/api/v1/tasks/{task_id}/runs')
    def enqueue(task_id: str, request: Request, payload=Depends(json_body)):
        return JSONResponse(service.enqueue(task_id, payload, request.headers.get('Idempotency-Key')), status_code=202)

    @app.get('/api/v1/runs/{run_id}')
    def run(run_id: str):
        return service.run(run_id)

    @app.get('/api/v1/runs')
    def runs(request: Request):
        raw_limit = request.query_params.get('limit', '10')
        if not raw_limit.isascii() or not raw_limit.isdecimal() or len(raw_limit) > 2:
            raise ServiceError('invalid_page_size', 400)
        return service.list_runs(limit=int(raw_limit), before=request.query_params.get('before'), status=request.query_params.get('status'))

    @app.get('/api/v1/runs/{run_id}/events')
    def events(run_id: str, request: Request):
        after = request.query_params.get('after', '0')
        if not after.isascii() or not after.isdecimal() or len(after) > 12:
            raise ServiceError('invalid_event_cursor', 400)
        return dict(items=service.events(run_id, int(after)))

    @app.get('/api/v1/runs/{run_id}/report')
    def report(run_id: str):
        return service.report(run_id)

    @app.get('/api/v1/runs/{run_id}/artifact')
    def artifact(run_id: str):
        return download(service.download(run_id), 'development_fixture.san')

    @app.post('/api/v1/runs/{run_id}/cancel')
    def cancel(run_id: str, payload=Depends(json_body)):
        fields(payload, ())
        service.cancel(run_id)
        return service.run(run_id)

    @app.post('/api/v1/runs/{run_id}/resume')
    def resume(run_id: str, payload=Depends(json_body)):
        fields(payload, ())
        service.resume(run_id)
        return JSONResponse(service.run(run_id), status_code=202)

    from .migrations import register_migration_routes
    register_migration_routes(app, service)
    record_methods(app, app.router)
    return app


async def _empty_body():
    if False:
        yield b''
