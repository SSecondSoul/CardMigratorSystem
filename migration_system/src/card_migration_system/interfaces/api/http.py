"""HTTP contract helpers shared by native FastAPI routers (no business logic)."""
import json
from http import HTTPStatus
from pathlib import Path
from urllib.parse import quote
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from starlette.exceptions import HTTPException
from starlette.responses import FileResponse, JSONResponse, Response
from ...application.service import ServiceError
from ...application.storage import StorageError


class ContractRoute(APIRoute):
    """Preserve automatic HEAD/OPTIONS without executing POST dependencies."""
    def __init__(self, *args, **kwargs):
        methods = set(kwargs.get('methods') or ['GET'])
        if 'GET' in methods:
            methods.add('HEAD')
        kwargs['methods'] = methods | {'OPTIONS'}
        super().__init__(*args, **kwargs)

    def get_route_handler(self):
        original = super().get_route_handler()
        async def handler(request):
            if request.method == 'OPTIONS':
                methods = request.app.state.methods_by_path.get(self.path_format, self.methods)
                return Response(headers={'Allow': ', '.join(sorted(methods))})
            return await original(request)
        return handler


def record_methods(app, router):
    """Record declared routes without depending on included-router internals."""
    for route in router.routes:
        if isinstance(route, APIRoute):
            app.state.methods_by_path.setdefault(route.path_format, set()).update(route.methods)


async def json_body(request: Request):
    media = request.headers.get('content-type', '').split(';', 1)[0].strip().lower()
    if media != 'application/json' and not (media.startswith('application/') and media.endswith('+json')):
        raise HTTPException(415)
    try:
        return json.loads(await request.body())
    except (ValueError, UnicodeError):
        raise HTTPException(400) from None


def error_response(request, error):
    if isinstance(error, ServiceError):
        code, status = error.code, error.status
    elif isinstance(error, StorageError):
        code, status = str(error), 409
    elif isinstance(error, RequestValidationError):
        code, status = 'bad_request', 400
    elif isinstance(error, HTTPException):
        status = error.status_code
        code = HTTPStatus(status).phrase.replace(' ', '_').lower()
        if status == 413:
            code = 'request_entity_too_large'
    else:
        code, status = 'internal_execution_error', 500
    return JSONResponse({'error': {'code': code, 'request_id': getattr(request.state, 'request_id', None)}}, status_code=status)


def download(content, filename, media_type='application/octet-stream'):
    encoded = quote(filename, safe='')
    disposition = (f'attachment; filename="{filename}"' if encoded == filename
                   else "attachment; filename*=UTF-8''" + encoded)
    return Response(content, media_type=media_type, headers={'Content-Disposition': disposition})


def static_file(directory, filename):
    root = Path(directory).resolve()
    target = (root / filename).resolve()
    if not target.is_relative_to(root) or not target.is_file():
        raise HTTPException(404)
    return FileResponse(target)
