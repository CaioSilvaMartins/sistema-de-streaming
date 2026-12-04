import os
import unittest
from unittest.mock import patch

import mysql.connector

from mysql_isolado import banco_isolado, executar, integracao_habilitada
from scripts.migrar_mysql import migrar


@unittest.skipUnless(integracao_habilitada(), "Requer MYSQL_INTEGRACAO=1 e um MySQL 8.0 de teste.")
class CatalogoMySQL(unittest.TestCase):
    def test_carrosseis_limitam_por_genero_depois_de_filtrar_o_pais(self):
        from fastapi.testclient import TestClient

        from backend.main import app

        config = self.enterContext(banco_isolado())
        self.enterContext(patch.dict(os.environ, {
            f"MYSQL_{chave.upper()}": str(config[chave])
            for chave in ("host", "port", "user", "password", "database")
        }))
        conexao = self.enterContext(mysql.connector.connect(**config))
        migrar(conexao)
        executar(conexao,
                 "INSERT INTO pais VALUES (1, 'BR', 'Brasil'), (2, 'PT', 'Portugal')",
                 "INSERT INTO genero VALUES (1, 'Aventura'), (2, 'Drama'), (3, 'Suspense'), (4, 'Comédia')")
        with conexao.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO filme VALUES (%s, %s, 0, 'Português', 'Estúdio', 100, 'Sinopse', 2025)""",
                [(i, f"Filme {i:02d}") for i in range(1, 12)],
            )
            cursor.executemany("INSERT INTO filme_genero VALUES (%s, %s)",
                               [(i, 1) for i in range(1, 12)] + [(3, 2), (1, 3)])
            cursor.executemany("INSERT INTO filme_pais VALUES (%s, %s)",
                               [(i, 1) for i in range(3, 12)] + [(1, 2), (2, 2), (3, 2)])
        conexao.commit()
        with TestClient(app) as http:
            def faixas(pais=None):
                resposta = http.get("/api/carrosseis", params={} if pais is None else {"pais": pais})
                self.assertEqual(resposta.status_code, 200, resposta.text)
                return {faixa["tipo"]: [f["id"] for f in faixa["itens"]] for faixa in resposta.json()}

            self.assertEqual(faixas(), {"Aventura": list(range(1, 9)), "Drama": [3], "Suspense": [1]})
            self.assertEqual(faixas(1), {"Aventura": list(range(3, 11)), "Drama": [3]})
            self.assertEqual(faixas(2), {"Aventura": [1, 2, 3], "Drama": [3], "Suspense": [1]})
            self.assertEqual(faixas(99), {})
            self.assertEqual(http.get("/api/carrosseis?pais=0").status_code, 422)

            lista = http.get("/api/filmes?genero=1&pais=1").json()
            self.assertEqual(lista["total"], 9)
            self.assertEqual([filme["id"] for filme in lista["itens"]], list(range(3, 12)))
            self.assertEqual(http.get("/api/filmes/1?pais=1").status_code, 404)
            self.assertEqual(http.get("/api/filmes/1?pais=2").status_code, 200)
