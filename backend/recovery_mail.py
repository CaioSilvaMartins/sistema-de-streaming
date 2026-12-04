"""Transporte SMTP de recuperação de conta."""

import logging
import os
import smtplib
import ssl
from contextlib import contextmanager
from email.message import EmailMessage
from urllib.parse import urlsplit

from .config import inteiro_positivo

logger = logging.getLogger(__name__)


class RecuperacaoIndisponivel(Exception):
    pass


class TransporteRecuperacao:
    def __init__(self):
        self.host = os.getenv("SMTP_HOST", "")
        self.remetente = os.getenv("SMTP_FROM", "")
        self.origem = os.getenv("PUBLIC_FRONTEND_URL", "").rstrip("/")
        self.usuario = os.getenv("SMTP_USER")
        self._senha = os.getenv("SMTP_PASSWORD", "")

    @contextmanager
    def _conectar(self):
        try:
            origem = urlsplit(self.origem)
            porta = inteiro_positivo("SMTP_PORT", 587)
            if not (self.host and self.remetente and origem.hostname):
                raise RecuperacaoIndisponivel
            if origem.scheme not in {"http", "https"} or origem.query or origem.fragment:
                raise RecuperacaoIndisponivel

            with smtplib.SMTP(self.host, porta, timeout=10) as smtp:
                smtp.starttls(context=ssl.create_default_context())
                if self.usuario:
                    smtp.login(self.usuario, self._senha)
                yield smtp
        except (OSError, ValueError):
            raise RecuperacaoIndisponivel from None

    def verificar_disponibilidade(self) -> None:
        with self._conectar() as smtp:
            codigo, _ = smtp.noop()
            if codigo != 250:
                raise RecuperacaoIndisponivel

    def enviar(self, email: str, token: str) -> None:
        try:
            mensagem = EmailMessage()
            mensagem["Subject"] = "Recuperação de acesso"
            mensagem["From"] = self.remetente
            mensagem["To"] = email
            mensagem.set_content(
                "Use este link em até 30 minutos para definir uma nova senha: "
                f"{self.origem}/?recuperacao={token}"
            )
            with self._conectar() as smtp:
                smtp.send_message(mensagem)
        except (RecuperacaoIndisponivel, ValueError):
            logger.warning("Não foi possível entregar as instruções de recuperação.")


def transporte_recuperacao() -> TransporteRecuperacao:
    return TransporteRecuperacao()
