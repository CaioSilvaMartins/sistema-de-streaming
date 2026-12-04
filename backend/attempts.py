"""Limite básico de tentativas por endereço e rota no processo da API."""

from math import ceil
from threading import Lock
from time import monotonic

from fastapi import HTTPException, Request

from .config import inteiro_positivo


class LimiteTentativas:
    def __init__(self, limite: int, janela: int):
        self.limite = limite
        self.janela = janela
        self._contadores: dict[tuple[str, str], tuple[float, int]] = {}
        self._proxima_limpeza = 0.0
        self._lock = Lock()

    def registrar(self, endereco: str, rota: str) -> None:
        chave = (endereco, rota)
        with self._lock:
            agora = monotonic()
            if agora >= self._proxima_limpeza:
                self._contadores = {
                    chave: contador
                    for chave, contador in self._contadores.items()
                    if contador[0] > agora
                }
                self._proxima_limpeza = agora + self.janela

            expira, total = self._contadores.get(chave, (0.0, 0))
            if agora >= expira:
                expira, total = agora + self.janela, 0
            if total >= self.limite:
                raise HTTPException(
                    429,
                    "Muitas tentativas. Tente novamente mais tarde.",
                    headers={"Retry-After": str(ceil(expira - agora))},
                )
            self._contadores[chave] = (expira, total + 1)


_limite = LimiteTentativas(
    inteiro_positivo("AUTH_RATE_LIMIT", 10),
    inteiro_positivo("AUTH_RATE_WINDOW_SECONDS", 60),
)


def limitar_tentativas(request: Request) -> None:
    endereco = request.client.host if request.client else "<desconhecido>"
    _limite.registrar(endereco, request.url.path)
