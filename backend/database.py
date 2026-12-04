"""Acesso MySQL e transações compartilhadas pela API."""

import os
from contextlib import contextmanager

import mysql.connector

from .config import inteiro_positivo


@contextmanager
def cursor():
    try:
        porta = inteiro_positivo("MYSQL_PORT", 3306)
    except ValueError:
        raise mysql.connector.InterfaceError("Configuração de porta inválida.") from None

    with mysql.connector.connect(
        host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=porta,
        user=os.getenv("MYSQL_USER", "root"),
        password=os.getenv("MYSQL_PASSWORD", ""),
        database=os.getenv("MYSQL_DATABASE", "sistema_streaming"),
        connection_timeout=5,
        autocommit=False,
    ) as connection:
        with connection.cursor(dictionary=True, buffered=True) as cur:
            try:
                yield cur
                connection.commit()
            except Exception:
                connection.rollback()
                raise
