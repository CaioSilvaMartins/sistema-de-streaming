"""Infraestrutura para testes que criam o próprio banco descartável."""

from contextlib import contextmanager
import os
import re
from uuid import uuid4

import mysql.connector


def integracao_habilitada():
    return os.getenv("MYSQL_INTEGRACAO") == "1"


def configuracao_mysql():
    return {
        "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "root"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "connection_timeout": 5,
    }


def executar(conexao, *comandos):
    with conexao.cursor() as cursor:
        for comando in comandos:
            cursor.execute(comando)
    conexao.commit()


def consultar(conexao, comando, parametros=()):
    with conexao.cursor() as cursor:
        cursor.execute(comando, parametros)
        return cursor.fetchall()


@contextmanager
def banco_isolado():
    if not integracao_habilitada():
        raise RuntimeError("Banco de testes requer MYSQL_INTEGRACAO=1.")
    nome = f"streaming_teste_{uuid4().hex}"
    if re.fullmatch(r"streaming_teste_[0-9a-f]{32}", nome) is None:
        raise RuntimeError("Nome inválido para um banco descartável.")

    configuracao = configuracao_mysql()
    with mysql.connector.connect(**configuracao, autocommit=True) as admin:
        with admin.cursor() as cursor:
            cursor.execute(f"CREATE DATABASE `{nome}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
            try:
                yield {**configuracao, "database": nome}
            finally:
                # Remova apenas o banco deste teste, depois que CREATE terminou com sucesso.
                cursor.execute(f"DROP DATABASE `{nome}`")
