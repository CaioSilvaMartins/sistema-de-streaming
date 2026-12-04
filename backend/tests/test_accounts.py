import unittest
from unittest.mock import patch

from fastapi import HTTPException
from fastapi.testclient import TestClient
from mysql.connector import InterfaceError

from backend import attempts
from backend.accounts import administrador_atual, transporte_recuperacao
from backend.main import app
from backend.recovery_mail import RecuperacaoIndisponivel


class AccountHttpTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(app.dependency_overrides.clear)
        limite = patch.object(attempts, '_limite', attempts.LimiteTentativas(2, 60))
        limite.start()
        self.addCleanup(limite.stop)

    def test_invalid_password_is_not_echoed(self):
        response = self.client.post('/api/login', json={'email': 'pessoa@example.com', 'senha': 'privada'})
        self.assertEqual(response.status_code, 422)
        self.assertNotIn('privada', response.text)

    def test_anonymous_and_database_failures_have_distinct_statuses(self):
        self.assertEqual(self.client.get('/api/conta').status_code, 401)
        with patch('backend.accounts.cursor', side_effect=InterfaceError('detalhe interno')):
            response = self.client.get('/api/conta', headers={'Authorization': 'Bearer token'})
        self.assertEqual(response.status_code, 503)
        self.assertNotIn('detalhe interno', response.text)

    def test_recovery_validates_email_and_reports_smtp_failure(self):
        class SmtpIndisponivel:
            def verificar_disponibilidade(self):
                raise RecuperacaoIndisponivel

        app.dependency_overrides[transporte_recuperacao] = SmtpIndisponivel
        self.assertEqual(self.client.post('/api/recuperacao', json={'email': 'inválido'}).status_code, 422)
        self.assertEqual(self.client.post('/api/recuperacao', json={'email': 'pessoa@example.com'}).status_code, 503)

    def test_attempts_are_limited_per_route(self):
        for _ in range(2):
            self.assertEqual(self.client.post('/api/login', json={}).status_code, 422)
        response = self.client.post('/api/login', json={})
        self.assertEqual(response.status_code, 429)
        self.assertGreater(int(response.headers['retry-after']), 0)
        self.assertEqual(self.client.post('/api/recuperacao', json={}).status_code, 422)

    def test_cors_allows_local_login(self):
        response = self.client.options('/api/login', headers={
            'Origin': 'http://127.0.0.1:5173',
            'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'authorization,content-type',
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers['access-control-allow-origin'], 'http://127.0.0.1:5173')

    def test_administrative_dependency_requires_profile(self):
        with self.assertRaises(HTTPException) as raised:
            administrador_atual({'perfil': 'cliente'})
        self.assertEqual(raised.exception.status_code, 403)
        admin = {'perfil': 'administrador'}
        self.assertEqual(administrador_atual(admin), admin)
