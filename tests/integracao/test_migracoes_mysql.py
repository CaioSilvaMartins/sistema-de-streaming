from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import unittest

import mysql.connector

from mysql_isolado import banco_isolado, consultar, executar, integracao_habilitada
from scripts.esquema_mysql import BASE, CONTAS, HISTORICO
from scripts.migrar_mysql import ErroMigracao, SQL, ler_comandos, migrar


DDL_BASE = ler_comandos(SQL / "criacao.sql")[2:]
DDL_CONTAS = ler_comandos(SQL / "migracoes" / "001_contas.sql")


def tabelas(conexao):
    return {nome for nome, in consultar(conexao, "SHOW TABLES")}


def preencher_base(conexao):
    executar(
        conexao,
        "INSERT INTO pais VALUES (13, 'BR', 'Brasil')",
        "INSERT INTO cliente VALUES (27, 13, 'Cliente sintético', '1990-08-09', '2026-01-01', 'demo@exemplo.invalid')",
        "INSERT INTO filme VALUES (53, 'Filme teste', 0, 'Português', 'Estúdio', 120, 'Sinopse', 2025)",
        "INSERT INTO genero VALUES (64, 'Documentário')",
        "INSERT INTO plano VALUES (72, 'Plano teste', 20.00, 2, 'HD')",
        "INSERT INTO assinatura VALUES (84, 72, 27, '2026-01-01', NULL)",
        "INSERT INTO filme_genero VALUES (53, 64)",
        "INSERT INTO filme_pais VALUES (53, 13)",
        "INSERT INTO sessao VALUES (91, 27, 53, '2026-01-02', '12:13:14', 90, 'TV', 'HD')",
        "INSERT INTO avalia VALUES (27, 53, '2026-01-02', 5)",
        "INSERT INTO favorita VALUES (27, 53, '2026-01-03')",
    )


@unittest.skipUnless(integracao_habilitada(), "Requer MYSQL_INTEGRACAO=1 e um MySQL 8.0 de teste.")
class MigracoesMySQL(unittest.TestCase):
    def setUp(self):
        configuracao = self.enterContext(banco_isolado())
        self.configuracao = configuracao
        self.conexao = self.enterContext(mysql.connector.connect(**configuracao))

    def test_banco_vazio_e_reexecucoes_concorrentes(self):
        inicio = Barrier(2, timeout=10)

        def executar_migracoes():
            with mysql.connector.connect(**self.configuracao) as conexao:
                inicio.wait()
                return migrar(conexao)

        with ThreadPoolExecutor(max_workers=2) as executor:
            resultados = list(executor.map(lambda _: executar_migracoes(), range(2)))
        self.assertCountEqual(resultados, [{0: "aplicada", 1: "aplicada"}, {0: "verificada", 1: "verificada"}])
        self.assertEqual(tabelas(self.conexao), BASE.keys() | CONTAS.keys() | {HISTORICO})
        self.conexao.commit()
        self.assertEqual(migrar(self.conexao), {0: "verificada", 1: "verificada"})

    def test_base_existente_preserva_dados_ids_e_clientes_sinteticos(self):
        executar(self.conexao, *DDL_BASE)
        preencher_base(self.conexao)
        antes = {nome: consultar(self.conexao, f"SELECT * FROM {nome}") for nome in BASE}
        self.conexao.commit()
        self.assertEqual(migrar(self.conexao), {0: "reconhecida", 1: "aplicada"})
        self.assertEqual(
            {nome: consultar(self.conexao, f"SELECT * FROM {nome}") for nome in BASE},
            antes,
        )
        for nome in CONTAS:
            self.assertEqual(consultar(self.conexao, f"SELECT COUNT(*) FROM {nome}"), [(0,)])

    def test_reconhece_contas_sem_historico_e_preserva_registros(self):
        executar(self.conexao, *DDL_BASE, *DDL_CONTAS)
        preencher_base(self.conexao)
        executar(
            self.conexao,
            "INSERT INTO conta_acesso (id_cliente, senha_hash) VALUES (27, 'hash de fixture')",
            "INSERT INTO sessao_acesso (id_cliente, token_hash, expira_em)"
            " VALUES (27, REPEAT('a', 64), '2026-01-02 08:00:00')",
        )
        antes = {nome: consultar(self.conexao, f"SELECT * FROM {nome}") for nome in CONTAS}
        self.conexao.commit()
        self.assertEqual(migrar(self.conexao), {0: "reconhecida", 1: "reconhecida"})
        self.assertEqual(
            {nome: consultar(self.conexao, f"SELECT * FROM {nome}") for nome in CONTAS},
            antes,
        )
        self.conexao.commit()
        self.assertEqual(migrar(self.conexao), {0: "verificada", 1: "verificada"})

    def test_interrompe_com_baseline_parcial(self):
        executar(self.conexao, DDL_BASE[0])
        with self.assertRaisesRegex(ErroMigracao, "000 parcial"):
            migrar(self.conexao)
        self.assertEqual(tabelas(self.conexao), {"pais"})

    def test_interrompe_com_ddl_parcial_de_contas(self):
        executar(self.conexao, *DDL_BASE, DDL_CONTAS[0])
        with self.assertRaisesRegex(ErroMigracao, "001 parcial"):
            migrar(self.conexao)
        self.assertEqual(tabelas(self.conexao), BASE.keys() | {"conta_acesso"})

    def test_recusa_contas_com_indice_divergente_antes_de_criar_historico(self):
        executar(
            self.conexao, *DDL_BASE, *DDL_CONTAS,
            "ALTER TABLE sessao_acesso ADD UNIQUE INDEX id_cliente_unico (id_cliente)",
        )
        with self.assertRaisesRegex(ErroMigracao, "sessao_acesso: chaves ou índices"):
            migrar(self.conexao)
        self.assertEqual(tabelas(self.conexao), BASE.keys() | CONTAS.keys())

    def test_interrompe_com_registro_pendente(self):
        migrar(self.conexao)
        executar(self.conexao, f"UPDATE {HISTORICO} SET estado = 'aplicando' WHERE versao = 1")
        with self.assertRaisesRegex(ErroMigracao, "001 interrompida"):
            migrar(self.conexao)

    def test_recusa_checksum_divergente_no_historico(self):
        migrar(self.conexao)
        executar(self.conexao, f"UPDATE {HISTORICO} SET checksum = REPEAT('0', 64) WHERE versao = 1")
        with self.assertRaisesRegex(ErroMigracao, "Checksum divergente na versão 001"):
            migrar(self.conexao)

    def test_verificacao_aceita_cliente_sem_plano_apenas_no_modo_aplicacao(self):
        migrar(self.conexao)
        preencher_base(self.conexao)
        executar(
            self.conexao,
            "INSERT INTO cliente VALUES (28, 13, 'Conta nova', '1990-08-09', '2026-01-01', 'novo@exemplo.invalid')",
            "INSERT INTO conta_acesso (id_cliente, senha_hash) VALUES (28, 'hash de fixture')",
        )
        comandos = ler_comandos(SQL / "verificacao_carga.sql")

        def verificar(modo):
            with self.conexao.cursor() as cursor:
                cursor.execute("SET @modo_verificacao = %s", (modo,))
                for comando in comandos:
                    cursor.execute(comando)
                return dict(cursor.fetchall())

        demonstracao = verificar(None)
        self.assertEqual(demonstracao.pop("cliente sem assinatura"), 1)
        self.assertEqual(len(demonstracao), 11)
        self.assertEqual(set(demonstracao.values()), {0})
        self.assertEqual(verificar("aplicacao"), demonstracao)

        executar(
            self.conexao,
            "INSERT INTO sessao VALUES (92, 28, 53, '2026-01-02', '12:13:14', 90, 'TV', 'HD')",
        )
        problemas = verificar("aplicacao")
        self.assertEqual(problemas.pop("sessao sem assinatura vigente"), 1)
        self.assertEqual(set(problemas.values()), {0})
