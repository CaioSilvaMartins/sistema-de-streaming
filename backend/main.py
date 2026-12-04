"""API de leitura do catálogo existente. Configure MYSQL_* no ambiente."""
import os
from contextlib import contextmanager

import mysql.connector
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Catálogo de streaming", version="0.1.0")
app.add_middleware(CORSMiddleware, allow_origins=[os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")], allow_methods=["GET"], allow_headers=["*"])

@contextmanager
def cursor():
    connection = mysql.connector.connect(host=os.getenv("MYSQL_HOST", "127.0.0.1"), port=int(os.getenv("MYSQL_PORT", "3306")), user=os.getenv("MYSQL_USER", "root"), password=os.getenv("MYSQL_PASSWORD", ""), database=os.getenv("MYSQL_DATABASE", "sistema_streaming"), connection_timeout=5)
    cur = connection.cursor(dictionary=True)
    try:
        yield cur
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        cur.close()
        connection.close()

@app.exception_handler(mysql.connector.Error)
async def database_error(request, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=503, content={"detail": "Não foi possível consultar o catálogo. Tente novamente mais tarde."})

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

# Importação após a criação da aplicação e do gerenciador de conexão.
from .accounts import router as accounts_router
app.include_router(accounts_router)
