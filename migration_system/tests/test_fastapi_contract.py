"""Native ASGI contract regression, disposable SQLite; no model/cloud access."""
from pathlib import Path
import unittest
from unittest.mock import patch
from fastapi import FastAPI
from starlette.testclient import TestClient
import test_vertical_slice as fixtures
from card_migration_system.interfaces.api.app import create_app
from card_migration_system.interfaces.api.http import download


class FastAPIContractTests(unittest.TestCase):
    setUp = fixtures.VerticalSliceTests.setUp

    def native(self):
        app = create_app(self.settings, write_token=fixtures.TOKEN)
        self.addCleanup(app.state.migration_service.close)
        return app

    def test_native_asgi_routes_and_no_wsgi_or_flask_runtime(self):
        app = self.native()
        self.assertIsInstance(app, FastAPI)
        routes = app.state.methods_by_path
        self.assertEqual(sum(len(methods - {'HEAD', 'OPTIONS'}) for methods in routes.values()), 41)
        for path in ('/api/v1/auth/login', '/api/v1/inputs', '/api/v1/migrations',
                     '/api/v1/migrations/{key}/artifact', '/api/v1/runs/{run_id}/events'):
            self.assertIn(path, routes)
        root = Path(__file__).resolve().parents[1] / 'src/card_migration_system/interfaces'
        self.assertFalse((root / 'wsgi.py').exists())
        for path in (root / 'api').glob('*.py'):
            self.assertNotIn('from flask import', path.read_text(encoding='utf8'))

    def test_invalid_json_content_type_and_size_keep_error_envelope(self):
        with TestClient(self.native(), base_url=fixtures.BASE) as client:
            headers = {'X-Cardmig-Token': fixtures.TOKEN, 'Content-Type': 'application/json'}
            cases = [('{broken', headers, 400, 'bad_request'),
                     ('{}', {'X-Cardmig-Token': fixtures.TOKEN}, 415, 'unsupported_media_type'),
                     ('x' * 300001, headers, 413, 'request_entity_too_large')]
            for content, h, status, code in cases:
                response = client.post('/api/v1/inputs', content=content, headers=h)
                self.assertEqual(response.status_code, status, response.text)
                self.assertEqual(response.json()['error']['code'], code)
                self.assertEqual(len(response.json()['error']['request_id']), 32)
                self.assertEqual(response.headers['cache-control'], 'no-store')
            response = client.post('/api/v1/inputs', content=iter([b'x' * 150001, b'x' * 150000]), headers=headers)
            self.assertEqual(response.status_code, 413)

    def test_head_options_missing_route_and_wrong_method(self):
        with TestClient(self.native(), base_url=fixtures.BASE) as client:
            get = client.get('/health/live')
            head = client.head('/health/live')
            self.assertEqual(head.status_code, 200)
            self.assertEqual(head.content, b'')
            self.assertEqual(head.headers['content-length'], get.headers['content-length'])
            response = client.options('/api/v1/inputs')
            self.assertEqual(response.status_code, 200, response.text)
            self.assertIn('POST', response.headers['allow'])
            self.assertNotIn('access-control-allow-origin', response.headers)
            for method, path, status, code in (
                ('GET', '/does-not-exist', 404, 'not_found'),
                ('GET', '/api/v1/inputs', 405, 'method_not_allowed')):
                response = client.request(method, path)
                self.assertEqual(response.status_code, status)
                self.assertEqual(response.json()['error']['code'], code)

    def test_internal_error_never_leaks_exception_and_lifespan_closes(self):
        app = self.native()
        with patch.object(app.state.migration_service, 'close', wraps=app.state.migration_service.close) as close:
            with TestClient(app, base_url=fixtures.BASE, raise_server_exceptions=False) as client:
                with patch.object(app.state.migration_service, 'create_input', side_effect=RuntimeError('private-secret')):
                    response = client.post('/api/v1/inputs', json={}, headers={'X-Cardmig-Token': fixtures.TOKEN})
                self.assertEqual(response.status_code, 500)
                self.assertEqual(response.json()['error']['code'], 'internal_execution_error')
                self.assertNotIn('private-secret', response.text)
            close.assert_called_once()

    def test_proxy_headers_cannot_authorize_foreign_host_or_origin(self):
        with TestClient(self.native(), base_url=fixtures.BASE) as client:
            response = client.get('/health/live', headers={
                'Host': 'foreign.example', 'X-Forwarded-Host': '127.0.0.1:8790', 'X-Forwarded-Proto': 'https'})
            self.assertEqual(response.status_code, 403)
            response = client.post('/api/v1/inputs', json={}, headers={
                'X-Cardmig-Token': fixtures.TOKEN, 'Origin': 'https://foreign.example'})
            self.assertEqual(response.status_code, 403)

    def test_attachment_bytes_and_non_ascii_names(self):
        response = download(b'<script>not executed</script>', '报告.san')
        self.assertEqual(response.body, b'<script>not executed</script>')
        self.assertTrue(response.headers['content-disposition'].startswith("attachment; filename*=UTF-8''"))
        self.assertEqual(response.headers['content-type'], 'application/octet-stream')


if __name__ == '__main__':
    unittest.main()
