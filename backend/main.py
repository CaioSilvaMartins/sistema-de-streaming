"""API de leitura do catálogo existente. Configure MYSQL_* no ambiente."""
import mysql.connector
from fastapi import FastAPI, HTTPException, Query
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .accounts import router as accounts_router
from .config import origens_frontend
from .database import cursor

app = FastAPI(title="Catálogo de streaming", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=origens_frontend(),
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["Retry-After"],
)
app.include_router(accounts_router)

@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # O valor original pode conter senha ou token.
    detalhes = [
        {campo: erro[campo] for campo in ("type", "loc", "msg")}
        for erro in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": detalhes})

@app.exception_handler(mysql.connector.Error)
async def database_error(request, exc):
    return JSONResponse(status_code=503, content={"detail": "Serviço temporariamente indisponível. Tente novamente mais tarde."})

@app.get("/api/generos")
def generos():
    with cursor() as cur:
        cur.execute("SELECT id, tipo FROM genero ORDER BY tipo, id")
        return cur.fetchall()

@app.get("/api/paises")
def paises():
    with cursor() as cur:
        cur.execute("SELECT id, codigo, nome FROM pais ORDER BY nome, id")
        return cur.fetchall()

@app.get("/api/filmes")
def filmes(busca: str = Query(default="", max_length=100), genero: int | None = Query(default=None, gt=0), pais: int | None = Query(default=None, gt=0), pagina: int = Query(default=1, ge=1, le=100000), por_pagina: int = Query(default=12, ge=1, le=50)):
    conditions = []
    params = []
    if busca.strip():
        conditions.append("f.titulo LIKE %s ESCAPE '!'")
        term = busca.strip().replace('!', '!!').replace('%', '!%').replace('_', '!_')
        params.append(f"%{term}%")
    if genero is not None:
        conditions.append("EXISTS (SELECT 1 FROM filme_genero fg WHERE fg.id_filme=f.id AND fg.id_genero=%s)")
        params.append(genero)
    if pais is not None:
        conditions.append("EXISTS (SELECT 1 FROM filme_pais fr WHERE fr.id_filme=f.id AND fr.id_pais=%s)")
        params.append(pais)
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    with cursor() as cur:
        cur.execute("SELECT COUNT(*) AS total FROM filme f" + where, tuple(params))
        total = cur.fetchone()["total"]
        cur.execute("SELECT f.id, f.titulo, f.ano_lancamento, f.duracao, f.classificacao_indicativa, f.sinopse FROM filme f" + where + " ORDER BY f.titulo, f.id LIMIT %s OFFSET %s", tuple(params + [por_pagina, (pagina - 1) * por_pagina]))
        items = cur.fetchall()
    return {"itens": items, "total": total, "pagina": pagina, "por_pagina": por_pagina}

@app.get("/api/filmes/{filme_id}")
def filme(filme_id: int, pais: int | None = Query(default=None, gt=0)):
    with cursor() as cur:
        sql = "SELECT f.* FROM filme f WHERE f.id=%s"
        params = [filme_id]
        if pais is not None:
            sql += " AND EXISTS (SELECT 1 FROM filme_pais fr WHERE fr.id_filme=f.id AND fr.id_pais=%s)"
            params.append(pais)
        cur.execute(sql, tuple(params))
        item = cur.fetchone()
        if not item:
            raise HTTPException(status_code=404, detail="Filme não encontrado nesta seleção.")
        cur.execute("SELECT g.id, g.tipo FROM genero g JOIN filme_genero fg ON fg.id_genero=g.id WHERE fg.id_filme=%s ORDER BY g.tipo", (filme_id,))
        item["generos"] = cur.fetchall()
        return item
