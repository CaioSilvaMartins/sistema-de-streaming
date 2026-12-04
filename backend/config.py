"""Configuração de ambiente da API."""

import os


def origens_frontend() -> list[str]:
    locais = ["http://127.0.0.1:5173", "http://localhost:5173"]
    extras = os.getenv("FRONTEND_ORIGINS", "").split(",")
    extras.append(os.getenv("FRONTEND_ORIGIN", ""))
    return list(dict.fromkeys(locais + [origem.strip() for origem in extras if origem.strip()]))


def inteiro_positivo(nome: str, padrao: int) -> int:
    try:
        valor = int(os.getenv(nome, str(padrao)))
    except ValueError:
        raise ValueError(f"{nome} deve ser um inteiro positivo.") from None
    if valor < 1:
        raise ValueError(f"{nome} deve ser um inteiro positivo.")
    return valor
