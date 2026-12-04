from concurrent.futures import ThreadPoolExecutor
import os
from threading import Barrier
import unittest
from unittest.mock import patch

import mysql.connector

from mysql_isolado import banco_isolado, consultar, executar, integracao_habilitada
from scripts.migrar_mysql import migrar


CADASTRO = {
    "nome_completo": "Cliente Teste",
    "id_pais": 13,
    "data_nascimento": "1995-06-17",
    "email": "cliente@exemplo.invalid",
    "senha": "senha-de-integracao",
}
CREDENCIAIS = {campo: CADASTRO[campo] for campo in ("email", "senha")}


class TransporteEmMemoria:
    def __init__(self):
        self.envios = []

    def verificar_disponibilidade(self):
        pass

    def enviar(self, email, token):
        self.envios.append((email, token))


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


@unittest.skipUnless(integracao_habilitada(), "Requer MYSQL_INTEGRACAO=1 e um MySQL 8.0 de teste.")
class ContasMySQL(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient

        from backend.accounts import transporte_recuperacao
        from backend.attempts import limitar_tentativas
        from backend.main import app

        self.app = app
        self.test_client = TestClient
        self.transporte = TransporteEmMemoria()
        configuracao = self.enterContext(banco_isolado())
        ambiente = {
            f"MYSQL_{chave.upper()}": str(configuracao[chave])
            for chave in ("host", "port", "user", "password", "database")
        }
        self.enterContext(patch.dict(os.environ, ambiente))
        self.enterContext(patch.dict(app.dependency_overrides, {
            transporte_recuperacao: lambda: self.transporte,
            limitar_tentativas: lambda: None,
        }))
        self.conexao = self.enterContext(mysql.connector.connect(**configuracao, autocommit=True))
        migrar(self.conexao)
        executar(self.conexao, "INSERT INTO pais VALUES (13, 'BR', 'Brasil')")

    def _login(self, http, credenciais=CREDENCIAIS):
        resposta = http.post("/api/login", json=credenciais)
        self.assertEqual(resposta.status_code, 200, resposta.text if resposta.status_code != 200 else None)
        corpo = resposta.json()
        self.assertEqual(corpo["tipo"], "bearer")
        self.assertEqual(corpo["expira_em_segundos"], 28800)
        return corpo["token"]

    def _post_concorrente(self, rota, *requisicoes):
        inicio = Barrier(len(requisicoes), timeout=10)

        def enviar(payload):
            with self.test_client(self.app) as http:
                inicio.wait()
                return http.post(rota, json=payload)

        with ThreadPoolExecutor(max_workers=len(requisicoes)) as executor:
            return list(executor.map(enviar, requisicoes))

    def test_cadastro_login_conta_logout_e_expiracao(self):
        from backend.security import senha_confere, token_hash

        with self.test_client(self.app) as http:
            self.assertEqual(http.get("/api/conta").status_code, 401)
            self.assertEqual(http.post("/api/cadastro", json={**CADASTRO, "id_pais": 99}).status_code, 422)
            self.assertEqual(http.post("/api/cadastro", json=CADASTRO).status_code, 201)
            cliente = consultar(self.conexao, """
                SELECT c.id, a.perfil, a.senha_hash FROM cliente c JOIN conta_acesso a ON a.id_cliente = c.id
            """)
            self.assertEqual(len(cliente), 1)
            id_cliente, perfil, senha_hash = cliente[0]
            self.assertEqual(perfil, "cliente")
            self.assertTrue(senha_confere(CADASTRO["senha"], senha_hash))
            self.assertEqual(consultar(self.conexao, "SELECT COUNT(*) FROM assinatura"), [(0,)])
            self.assertEqual(http.post("/api/login", json={**CREDENCIAIS, "senha": "outra-senha"}).status_code, 401)

            token = self._login(http, {**CREDENCIAIS, "email": CADASTRO["email"].upper()})
            (hash_persistido, duracao), = consultar(self.conexao, """
                SELECT token_hash, TIMESTAMPDIFF(SECOND, UTC_TIMESTAMP(), expira_em)
                FROM sessao_acesso
            """)
            self.assertEqual(hash_persistido, token_hash(token))
            self.assertTrue(28770 <= duracao <= 28800, duracao)
            conta = http.get("/api/conta", headers=bearer(token))
            self.assertEqual(conta.status_code, 200)
            self.assertEqual(conta.json(), {
                "id": id_cliente, "nome_completo": CADASTRO["nome_completo"],
                "email": CADASTRO["email"], "id_pais": CADASTRO["id_pais"], "perfil": "cliente",
            })
            self.assertEqual(http.post("/api/logout", headers=bearer(token)).status_code, 204)
            self.assertEqual(http.get("/api/conta", headers=bearer(token)).status_code, 401)
            self.assertEqual(consultar(self.conexao, "SELECT COUNT(*) FROM sessao_acesso"), [(0,)])

            token_expirado = self._login(http)
            executar(self.conexao, "UPDATE sessao_acesso SET expira_em = UTC_TIMESTAMP() - INTERVAL 1 SECOND")
            self.assertEqual(http.get("/api/conta", headers=bearer(token_expirado)).status_code, 401)

    def test_cadastros_concorrentes_com_mesmo_email_criam_uma_conta(self):
        respostas = self._post_concorrente(
            "/api/cadastro", CADASTRO, {**CADASTRO, "email": CADASTRO["email"].upper()},
        )
        self.assertCountEqual([resposta.status_code for resposta in respostas], [201, 409])
        self.assertEqual(consultar(self.conexao, "SELECT email FROM cliente"), [(CADASTRO["email"],)])
        self.assertEqual(consultar(self.conexao, """
            SELECT COUNT(*) FROM conta_acesso a JOIN cliente c ON c.id = a.id_cliente
        """), [(1,)])

    def test_recuperacao_concorrente_redefine_uma_vez_e_revoga_todas_as_sessoes(self):
        from backend.security import token_hash

        with self.test_client(self.app) as http:
            self.assertEqual(http.post("/api/cadastro", json=CADASTRO).status_code, 201)
            sessoes = [self._login(http), self._login(http)]
            pedido = http.post("/api/recuperacao", json={"email": CADASTRO["email"]})
            ausente = http.post("/api/recuperacao", json={"email": "ausente@exemplo.invalid"})
            self.assertEqual((pedido.status_code, ausente.status_code), (200, 200))
            self.assertEqual(pedido.json(), ausente.json())
            (email, token), = self.transporte.envios
            self.assertEqual(email, CADASTRO["email"])
            (hash_persistido, duracao), = consultar(self.conexao, """
                SELECT token_hash, TIMESTAMPDIFF(SECOND, UTC_TIMESTAMP(), expira_em)
                FROM recuperacao_acesso
            """)
            self.assertEqual(hash_persistido, token_hash(token))
            self.assertTrue(1770 <= duracao <= 1800, duracao)

            redefinicoes = [
                {"token": token, "senha": "nova-senha-primeira"},
                {"token": token, "senha": "nova-senha-segunda"},
            ]
            respostas = self._post_concorrente("/api/redefinir-senha", *redefinicoes)
            self.assertCountEqual([resposta.status_code for resposta in respostas], [200, 400])
            vencedora, = [
                dados["senha"]
                for dados, resposta in zip(redefinicoes, respostas, strict=True)
                if resposta.status_code == 200
            ]
            self.assertEqual(consultar(self.conexao, "SELECT COUNT(*) FROM recuperacao_acesso"), [(0,)])
            self.assertEqual(consultar(self.conexao, "SELECT COUNT(*) FROM sessao_acesso"), [(0,)])
            for sessao in sessoes:
                self.assertEqual(http.get("/api/conta", headers=bearer(sessao)).status_code, 401)
            self.assertEqual(http.post("/api/redefinir-senha", json=redefinicoes[0]).status_code, 400)
            self.assertEqual(http.post("/api/login", json=CREDENCIAIS).status_code, 401)
            nova_sessao = self._login(http, {**CREDENCIAIS, "senha": vencedora})
            self.assertEqual(http.get("/api/conta", headers=bearer(nova_sessao)).status_code, 200)
