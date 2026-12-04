"""Favoritos e avaliações vinculados à identidade da sessão."""

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, Field

from .accounts import usuario_atual
from .database import cursor

router = APIRouter(prefix="/api", tags=["preferências"])


class Avaliacao(BaseModel):
    nota: int = Field(strict=True, ge=1, le=5)


def resumo_avaliacoes(cur, filme_id):
    cur.execute("""
        SELECT ROUND(AVG(nota), 2) AS media, COUNT(*) AS quantidade
        FROM avalia WHERE id_filme = %s
    """, (filme_id,))
    return cur.fetchone()


def exigir_filme(cur, filme_id, *, bloquear=False):
    trava = " FOR SHARE" if bloquear else ""
    cur.execute("SELECT id FROM filme WHERE id = %s" + trava, (filme_id,))
    if not cur.fetchone():
        raise HTTPException(404, "Filme não encontrado.")


@router.get("/filmes/{filme_id}/preferencias")
def preferencias(filme_id: int = Path(gt=0), usuario=Depends(usuario_atual)):
    cliente_id = usuario["id"]
    with cursor() as cur:
        exigir_filme(cur, filme_id)
        cur.execute("""
            SELECT EXISTS(
                SELECT 1 FROM favorita WHERE id_cliente = %s AND id_filme = %s
            ) AS favorito, (
                SELECT nota FROM avalia WHERE id_cliente = %s AND id_filme = %s
            ) AS nota
        """, (cliente_id, filme_id, cliente_id, filme_id))
        preferencias_cliente = cur.fetchone()
    return {"favorito": bool(preferencias_cliente["favorito"]), "nota": preferencias_cliente["nota"]}


@router.put("/filmes/{filme_id}/favorito", status_code=204)
def adicionar_favorito(filme_id: int = Path(gt=0), usuario=Depends(usuario_atual)):
    with cursor() as cur:
        exigir_filme(cur, filme_id, bloquear=True)
        cur.execute("""
            INSERT INTO favorita (id_cliente, id_filme, data)
            VALUES (%s, %s, CURRENT_DATE())
            ON DUPLICATE KEY UPDATE data = data
        """, (usuario["id"], filme_id))


@router.delete("/filmes/{filme_id}/favorito", status_code=204)
def remover_favorito(filme_id: int = Path(gt=0), usuario=Depends(usuario_atual)):
    with cursor() as cur:
        exigir_filme(cur, filme_id, bloquear=True)
        cur.execute("DELETE FROM favorita WHERE id_cliente = %s AND id_filme = %s",
                    (usuario["id"], filme_id))


@router.put("/filmes/{filme_id}/avaliacao")
def gravar_avaliacao(avaliacao: Avaliacao, filme_id: int = Path(gt=0), usuario=Depends(usuario_atual)):
    nota = avaliacao.nota
    with cursor() as cur:
        exigir_filme(cur, filme_id, bloquear=True)
        cur.execute("""
            INSERT INTO avalia (id_cliente, id_filme, data, nota)
            VALUES (%s, %s, CURRENT_DATE(), %s)
            ON DUPLICATE KEY UPDATE
                data = IF(nota <> %s, CURRENT_DATE(), data),
                nota = %s
        """, (usuario["id"], filme_id, nota, nota, nota))
        resumo = resumo_avaliacoes(cur, filme_id)
    return {"nota": nota, "avaliacoes": resumo}


@router.get("/favoritos")
def listar_favoritos(
    pagina: int = Query(default=1, ge=1, le=100000),
    por_pagina: int = Query(default=12, ge=1, le=50),
    usuario=Depends(usuario_atual),
):
    cliente_id = usuario["id"]
    with cursor() as cur:
        cur.execute("SELECT COUNT(*) AS total FROM favorita WHERE id_cliente = %s", (cliente_id,))
        total = cur.fetchone()["total"]
        cur.execute("""
            SELECT f.id, f.titulo, f.ano_lancamento, f.duracao, fav.data AS favoritado_em
            FROM favorita fav JOIN filme f ON f.id = fav.id_filme
            WHERE fav.id_cliente = %s
            ORDER BY fav.data DESC, fav.id_filme DESC
            LIMIT %s OFFSET %s
        """, (cliente_id, por_pagina, (pagina - 1) * por_pagina))
        itens = cur.fetchall()
    return {"itens": itens, "total": total, "pagina": pagina, "por_pagina": por_pagina}
