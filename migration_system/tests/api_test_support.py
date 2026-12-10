"""Assertion/fixture adapters for pre-existing HTTP tests, never imported by runtime.

Requests execute the real FastAPI ASGI app through Starlette TestClient. This
keeps historical response/cookie assertions unchanged, not a Flask/WSGI bridge.
Browser fixtures below use a real Uvicorn server on a disposable loopback port.
"""
from collections.abc import MutableMapping
from pathlib import Path
from types import SimpleNamespace
import socket
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from starlette.testclient import TestClient
import uvicorn
from card_migration_system.interfaces.api.app import create_app


class _Headers:
    def __init__(self, headers): self.headers = headers
    def __getitem__(self, key): return self.headers[key]
    def __contains__(self, key): return key in self.headers
    def get(self, key, default=None): return self.headers.get(key, default)
    def getlist(self, key): return self.headers.get_list(key)


class _Response:
    def __init__(self, response):
        self.response = response
        self.status_code, self.data = response.status_code, response.content
        self.headers = _Headers(response.headers)
    @property
    def json(self): return self.response.json()
    def get_json(self): return self.json
    def get_data(self, as_text=False): return self.response.text if as_text else self.data
    def close(self): self.response.close()


class _Client:
    def __init__(self, app):
        self.client = TestClient(app, base_url='http://127.0.0.1:8790', raise_server_exceptions=False)
    def open(self, path, method='GET', base_url=None, data=None, content_type=None, **kwargs):
        if data is not None: kwargs['content'] = data
        if content_type:
            kwargs.setdefault('headers', {})['Content-Type'] = content_type
        return _Response(self.client.request(method, (base_url.rstrip('/') if base_url else '') + path, **kwargs))
    def get(self, path, **kwargs): return self.open(path, 'GET', **kwargs)
    def post(self, path, **kwargs): return self.open(path, 'POST', **kwargs)
    def options(self, path, **kwargs): return self.open(path, 'OPTIONS', **kwargs)
    def head(self, path, **kwargs): return self.open(path, 'HEAD', **kwargs)
    def set_cookie(self, key, value, *, domain, path='/'):
        self.client.cookies.set(key, value, domain=domain, path=path)
    def get_cookie(self, key, *, domain, path='/'):
        value = self.client.cookies.get(key, domain=domain, path=path)
        return SimpleNamespace(value=value) if value is not None else None


class _Config(MutableMapping):
    def __init__(self, app): self.app = app
    def __getitem__(self, key):
        if key != 'ALLOWED_PORT': raise KeyError(key)
        return self.app.state.allowed_port
    def __setitem__(self, key, value):
        if key != 'ALLOWED_PORT': raise KeyError(key)
        self.app.state.allowed_port = value
    def __delitem__(self, key): raise TypeError('port required')
    def __iter__(self): return iter(('ALLOWED_PORT',))
    def __len__(self): return 1


class TestApplication:
    def __init__(self, native):
        self.native = native
        self.state = native.state
        self.extensions = {'migration_service': native.state.migration_service}
        self.config = _Config(native)
    def test_client(self): return _Client(self.native)


def create_test_app(*args, **kwargs):
    return TestApplication(create_app(*args, **kwargs))


class QuietHandler:
    """Unused argument placeholder for historical browser fixture signatures."""


class _Server:
    def __init__(self, host, port, app):
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.socket.bind((host, port))
        self.socket.listen(128)
        self.server_port = self.socket.getsockname()[1]
        native = app.native if isinstance(app, TestApplication) else app
        self.server = uvicorn.Server(uvicorn.Config(native, host=host, port=self.server_port,
            proxy_headers=False, server_header=False, log_level='critical', access_log=False))
    def serve_forever(self): self.server.run(sockets=[self.socket])
    def shutdown(self): self.server.should_exit = True
    def server_close(self): self.socket.close()


def make_server(host, port, app, *, request_handler=None):
    return _Server(host, port, app)
