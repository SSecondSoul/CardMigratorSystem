"""Cookie authentication/CSRF and account routers; business services are reused."""
from hmac import compare_digest
import json
from fastapi import APIRouter, Depends, Request
from starlette.responses import JSONResponse
from ...application.accounts import AccountService, audit_event
from ...application.service import ServiceError, fields
from ...persistence.database import transaction
from .http import ContractRoute, json_body, record_methods


class AccountBoundary:
    def __init__(self, app, base, anonymous_sessions):
        self.app, self.base, self.anonymous = app, base, anonymous_sessions
        self.service = AccountService(base)
        self.multi = base.settings.auth_mode == 'multi_user'

    def origin(self, request):
        return self.base.settings.public_origin or str(request.base_url).rstrip('/')

    def cookie_name(self):
        return 'cardmig_auth_' + str(self.app.state.allowed_port)

    def resolve(self, request):
        return self.service.resolve(request.cookies.get(self.cookie_name()), self.origin(request))

    def session_response(self, request):
        if not self.multi:
            if request.url.path == '/api/v1/auth/session':
                return JSONResponse(dict(mode='local', authenticated=False))
            return self.anonymous.bootstrap(request)
        current = self.resolve(request)
        if current:
            return JSONResponse(dict(mode='multi_user', authenticated=True, user=current['user'],
                                     csrf_token=current['csrf_token'], expires_in=current['expires_in']))
        response = self.anonymous.bootstrap(request)
        data = json.loads(response.body)
        data.update(mode='multi_user', authenticated=False, user=None)
        return JSONResponse(data, headers={'Set-Cookie': response.headers['set-cookie']})

    def authenticate(self, request):
        request.state.account = None
        if not self.multi or not request.url.path.startswith('/api/v1/'):
            return
        path = request.url.path
        public = path in ('/api/v1/auth/session', '/api/v1/browser-session', '/api/v1/auth/login')
        current = self.resolve(request)
        request.state.account = current
        if not public and not current:
            raise ServiceError('auth_required', 401)
        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            if request.headers.get('X-Cardmig-Token') is not None:
                raise ServiceError('script_token_disabled_in_multi_user', 403)
            if current:
                supplied = request.headers.get('X-Cardmig-CSRF', '')
                if not compare_digest(supplied.encode(), current['csrf_token'].encode()):
                    raise ServiceError('browser_csrf_required', 403)
            else:
                self.anonymous.authorize(request)
        if current and current['user']['must_change_password'] and path not in (
            '/api/v1/auth/session', '/api/v1/browser-session', '/api/v1/auth/password', '/api/v1/auth/logout'):
            raise ServiceError('password_change_required', 403)
        normal = path.startswith(('/api/v1/migrations', '/api/v1/auth/', '/api/v1/admin/')) or path in (
            '/api/v1/inputs', '/api/v1/browser-session', '/api/v1/system/readiness')
        if current and (path.startswith('/api/v1/admin/') or not normal) and current['user']['role'] != 'admin':
            raise ServiceError('admin_required', 403)
        if current and path.startswith('/api/v1/migrations/'):
            self.service.authorize_job(current['user'], path.split('/')[4])

    def require_multi(self):
        if not self.multi:
            raise ServiceError('multi_user_mode_required', 409)

    def audit(self, request, status):
        current = getattr(request.state, 'account', None)
        path = request.url.path
        if self.multi and current and 200 <= status < 300:
            if path.startswith('/api/v1/migrations/') and (request.method == 'POST' or path.endswith(('/files', '/artifact'))):
                with transaction(self.base.engine) as session:
                    audit_event(session, current['user']['id'], 'migration_' + path.rsplit('/', 1)[-1], path.split('/')[4])


def install_accounts(app, base, anonymous_sessions):
    boundary = AccountBoundary(app, base, anonymous_sessions)
    service = boundary.service
    router = APIRouter(route_class=ContractRoute)

    @router.get('/api/v1/auth/session')
    def auth_session(request: Request):
        return boundary.session_response(request)

    @router.post('/api/v1/auth/login')
    def login(request: Request, payload=Depends(json_body)):
        boundary.require_multi()
        fields(payload, ('username', 'password'), ('username', 'password'))
        token, user = service.login(payload['username'], payload['password'],
                                    request.client.host if request.client else 'unknown', boundary.origin(request))
        response = JSONResponse(dict(user=user))
        response.set_cookie(boundary.cookie_name(), token, max_age=service.lifetime, httponly=True, samesite='Strict',
                            secure=bool(base.settings.public_origin) or request.url.scheme == 'https', path='/api/v1')
        return response

    @router.post('/api/v1/auth/logout')
    def logout(request: Request, payload=Depends(json_body)):
        boundary.require_multi()
        fields(payload, ())
        service.logout(request.state.account['session_id'], request.state.account['user']['id'])
        response = JSONResponse(dict(status='logged_out'))
        response.delete_cookie(boundary.cookie_name(), path='/api/v1', httponly=True, samesite='Strict')
        return response

    @router.get('/api/v1/auth/usage')
    def usage(request: Request):
        boundary.require_multi()
        return service.usage(request.state.account['user']['id'])

    @router.post('/api/v1/auth/password')
    def password(request: Request, payload=Depends(json_body)):
        boundary.require_multi()
        fields(payload, ('current_password', 'new_password'), ('current_password', 'new_password'))
        service.change_password(request.state.account['user']['id'], payload['current_password'], payload['new_password'])
        response = JSONResponse(dict(status='password_changed_login_required'))
        response.delete_cookie(boundary.cookie_name(), path='/api/v1')
        return response

    @router.get('/api/v1/admin/users')
    def users():
        boundary.require_multi()
        return dict(items=service.users())

    @router.post('/api/v1/admin/users')
    def create_user(request: Request, payload=Depends(json_body)):
        boundary.require_multi()
        return JSONResponse(service.create_user(payload, request.state.account['user']['id']), status_code=201)

    @router.post('/api/v1/admin/users/{user_id}')
    def update_user(user_id: str, request: Request, payload=Depends(json_body)):
        boundary.require_multi()
        return service.manage_user(request.state.account['user']['id'], user_id, payload)

    @router.post('/api/v1/admin/users/{user_id}/limits')
    def update_limits(user_id: str, request: Request, payload=Depends(json_body)):
        boundary.require_multi()
        service.set_limits(request.state.account['user']['id'], user_id, payload)
        return dict(status='updated')

    @router.get('/api/v1/admin/audit')
    def audit():
        boundary.require_multi()
        return dict(items=service.audits())

    record_methods(app, router)
    app.include_router(router)
    return boundary
