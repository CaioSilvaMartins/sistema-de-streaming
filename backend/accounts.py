import os
import re
import smtplib
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage

import mysql.connector
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator
from .security import novo_token, senha_confere, senha_hash, token_hash
from .main import cursor

router = APIRouter(prefix='/api', tags=['contas'])
bearer = HTTPBearer(auto_error=False)

def agora():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Credenciais(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    senha: str = Field(min_length=10, max_length=128)
    @field_validator('email')
    @classmethod
    def email_valido(cls, v):
        v = v.strip().lower()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', v):
            raise ValueError('Informe um email válido.')
        return v

class Cadastro(Credenciais):
    nome_completo: str = Field(min_length=2, max_length=150)
    data_nascimento: date
    id_pais: int = Field(gt=0)
    @field_validator('nome_completo')
    @classmethod
    def nome_valido(cls, v):
        v = v.strip()
        if len(v) < 2:
            raise ValueError('Informe o nome completo.')
        return v
    @field_validator('data_nascimento')
    @classmethod
    def data_valida(cls, v):
        if v >= date.today():
            raise ValueError('Informe uma data de nascimento válida.')
        return v

class EmailPedido(BaseModel):
    email: str = Field(min_length=3, max_length=254)

class NovaSenha(BaseModel):
    token: str = Field(min_length=20, max_length=128)
    senha: str = Field(min_length=10, max_length=128)


def usuario_atual(auth: HTTPAuthorizationCredentials | None = Depends(bearer)):
    if not auth or auth.scheme.lower() != 'bearer' or len(auth.credentials) > 128:
        raise HTTPException(401, 'Acesso necessário.')
    with cursor() as cur:
        cur.execute('SELECT c.id, c.nome_completo, c.email, c.id_pais, a.perfil FROM sessao_acesso s JOIN conta_acesso a ON a.id_cliente=s.id_cliente JOIN cliente c ON c.id=a.id_cliente WHERE s.token_hash=%s AND s.expira_em>%s', (token_hash(auth.credentials), agora()))
        user = cur.fetchone()
    if not user:
        raise HTTPException(401, 'Sessão inválida ou expirada.')
    return user

@router.post('/cadastro', status_code=201)
def cadastro(data: Cadastro):
    with cursor() as cur:
        try:
            cur.execute('SELECT id FROM pais WHERE id=%s', (data.id_pais,))
            if not cur.fetchone():
                raise HTTPException(422, 'País inválido.')
            cur.execute('INSERT INTO cliente (id_pais,nome_completo,data_nascimento,data_cadastro,email) VALUES (%s,%s,%s,%s,%s)', (data.id_pais,data.nome_completo,data.data_nascimento,date.today(),data.email))
            client_id=cur.lastrowid
            cur.execute('INSERT INTO conta_acesso (id_cliente,senha_hash) VALUES (%s,%s)', (client_id,senha_hash(data.senha)))
        except mysql.connector.IntegrityError:
            raise HTTPException(409, 'Não foi possível criar a conta com este email.')
    return {'mensagem':'Conta criada. Entre com seu email e senha.'}

@router.post('/login')
def login(data: Credenciais):
    with cursor() as cur:
        cur.execute('SELECT c.id, a.senha_hash FROM cliente c JOIN conta_acesso a ON a.id_cliente=c.id WHERE c.email=%s', (data.email,))
        row=cur.fetchone()
        if not row or not senha_confere(data.senha,row['senha_hash']):
            raise HTTPException(401, 'Email ou senha inválidos.')
        token=novo_token()
        cur.execute('INSERT INTO sessao_acesso (token_hash,id_cliente,expira_em) VALUES (%s,%s,%s)', (token_hash(token),row['id'],agora()+timedelta(hours=8)))
    return {'token':token, 'tipo':'bearer', 'expira_em_segundos':28800}

@router.get('/conta')
def conta(user=Depends(usuario_atual)):
    return user

@router.post('/logout', status_code=204)
def logout(user=Depends(usuario_atual), auth: HTTPAuthorizationCredentials = Depends(bearer)):
    with cursor() as cur:
        cur.execute('DELETE FROM sessao_acesso WHERE token_hash=%s AND id_cliente=%s', (token_hash(auth.credentials),user['id']))

@router.post('/recuperacao')
def recuperacao(data: EmailPedido):
    host=os.getenv('SMTP_HOST')
    origin=os.getenv('PUBLIC_FRONTEND_URL')
    sender=os.getenv('SMTP_FROM')
    if not (host and origin and sender):
        raise HTTPException(503, 'Recuperação de acesso não configurada.')
    with cursor() as cur:
        cur.execute('SELECT c.id FROM cliente c JOIN conta_acesso a ON a.id_cliente=c.id WHERE c.email=%s', (data.email.strip().lower(),))
        row=cur.fetchone()
        if row:
            token=novo_token()
            cur.execute('DELETE FROM recuperacao_acesso WHERE id_cliente=%s', (row['id'],))
            cur.execute('INSERT INTO recuperacao_acesso (token_hash,id_cliente,expira_em) VALUES (%s,%s,%s)', (token_hash(token),row['id'],agora()+timedelta(minutes=30)))
            message=EmailMessage()
            message['Subject']='Recuperação de acesso'
            message['From']=sender
            message['To']=data.email.strip().lower()
            message.set_content('Use este link em até 30 minutos para definir uma nova senha: ' + origin.rstrip('/') + '/?recuperacao=' + token)
            try:
                with smtplib.SMTP(host, int(os.getenv('SMTP_PORT','587')), timeout=10) as smtp:
                    smtp.starttls()
                    if os.getenv('SMTP_USER'):
                        smtp.login(os.environ['SMTP_USER'], os.getenv('SMTP_PASSWORD',''))
                    smtp.send_message(message)
            except (OSError, smtplib.SMTPException):
                # Resposta genérica também quando o serviço não consegue entregar.
                pass
    return {'mensagem':'Se a conta existir, as instruções serão enviadas.'}

@router.post('/redefinir-senha')
def redefinir(data: NovaSenha):
    with cursor() as cur:
        cur.execute('SELECT id_cliente FROM recuperacao_acesso WHERE token_hash=%s AND expira_em>%s FOR UPDATE', (token_hash(data.token),agora()))
        row=cur.fetchone()
        if not row:
            raise HTTPException(400, 'Link inválido ou expirado.')
        cur.execute('UPDATE conta_acesso SET senha_hash=%s WHERE id_cliente=%s', (senha_hash(data.senha),row['id_cliente']))
        cur.execute('DELETE FROM recuperacao_acesso WHERE id_cliente=%s', (row['id_cliente'],))
        cur.execute('DELETE FROM sessao_acesso WHERE id_cliente=%s', (row['id_cliente'],))
    return {'mensagem':'Senha alterada. Entre novamente.'}
