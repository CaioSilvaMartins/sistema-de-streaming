# Sistema de streaming

Projeto de banco de dados para uma plataforma de streaming de filmes. O repositório contém a modelagem, a criação do banco MySQL, um gerador de dados fictícios e consultas para explorar catálogo, assinaturas e consumo.

## Funcionalidades

- Cadastro de clientes, países, filmes, gêneros e planos.
- Catálogo com disponibilidade de filmes por país.
- Histórico de assinaturas e mudanças de plano.
- Registro de sessões de visualização, favoritos e avaliações.
- Consultas de consumo, preferências, avaliações e planos.
- Geração e carga transacional de dados de exemplo.

O projeto reúne o banco de dados e suas ferramentas de carga e consulta; não inclui uma aplicação de reprodução de vídeo.

## Tecnologias e requisitos

- MySQL 8; criação e carga já executadas com MySQL 8.0.46.
- Python 3 com `venv` e `pip`; ambiente de referência com Python 3.14.
- Dependências Python listadas em [requirements.txt](requirements.txt).

## Estrutura

| Caminho | Conteúdo |
| --- | --- |
| [docs/modelo-conceitual.md](docs/modelo-conceitual.md) | Entidades, relacionamentos e cardinalidades |
| [docs/modelo-relacional.md](docs/modelo-relacional.md) | Esquema relacional e normalização |
| [docs/manual-gerador.md](docs/manual-gerador.md) | Instruções detalhadas de instalação, carga e consultas |
| [docs/arquitetura-paises.md](docs/arquitetura-paises.md) | País da conta, disponibilidade, histórico e evolução da aplicação |
| [docs/roteiro-aplicacao.md](docs/roteiro-aplicacao.md) | Etapas da aplicação, carrosséis por gênero e recomendações futuras |
| [sql/criacao.sql](sql/criacao.sql) | Criação do banco e das 11 tabelas |
| [sql/consultas.sql](sql/consultas.sql) | Consultas com filtros ajustáveis |
| [sql/verificacao_carga.sql](sql/verificacao_carga.sql) | Verificações de integridade da carga |
| `scripts/` | Gerador de dados e carga no MySQL |
| `seeds/` | CSV de países, planos, gêneros e filmes fictícios |

## Como executar

A estrutura atual usa `pais`, `cliente.id_pais` e `filme_pais`. Para uma instalação nova, crie a base com `sql/criacao.sql` e siga o manual do gerador.

Crie um ambiente virtual Python, instale as dependências e execute `sql/criacao.sql` no MySQL para criar o banco vazio `sistema_streaming`. Em seguida, execute o gerador a partir da pasta do projeto:

```bash
.venv/bin/python scripts/carga_mysql.py --clientes 1000 --sessoes 50000
```

No Windows, use `.\.venv\Scripts\python.exe` no lugar de `.venv/bin/python`. O programa solicita usuário e senha no terminal e conecta em `127.0.0.1:3306`. A carga exige que todas as tabelas estejam vazias; não execute duas cargas simultaneamente. O script de criação não apaga bancos existentes.

Para instruções completas de preparação, verificação e execução das consultas, consulte o [manual](docs/manual-gerador.md). O procedimento completo em Linux ainda precisa ser reproduzido; as consultas precisam ser validadas com cenários de resultado conhecido e na carga ampliada.

## Dados e regras

O catálogo contém 500 filmes fictícios. A carga ampliada gera 1.000 clientes e 50.000 sessões; sem parâmetros, o gerador usa 20 clientes e 150 sessões. A referência padrão é 19/11/2026 e a semente numérica é 10, configuradas em [scripts/configuracao.py](scripts/configuracao.py).

- Avaliações e favoritos registram a associação atual de cada cliente com cada filme.
- Assinaturas mantêm histórico; o início da vigência é inclusivo e o término é exclusivo. Término `NULL` representa um período aberto.
- Um filme pode ter vários gêneros. Seu tempo assistido é contabilizado em cada gênero associado.
- A consulta 5 considera o consumo global dos filmes disponíveis no país selecionado; a consulta 8 considera sessões de clientes vinculados a esse país.
- Nas consultas de demonstração, último mês significa o mês civil anterior completo e último trimestre significa os três meses civis anteriores completos. Ajuste a data de referência conforme necessário.
- O esquema garante chaves e restrições locais; regras entre registros, como sobreposição de assinaturas e disponibilidade de filmes, são tratadas pelo gerador e verificadas pelo script de integridade.

## Aplicação de catálogo em desenvolvimento

O primeiro fluxo da aplicação está em `backend/` (FastAPI) e `frontend/` (React, TypeScript e Vite). Ele consulta as tabelas existentes: busca literal por título, filtros combinados por gênero e país, paginação e detalhes. A seleção de país também limita os detalhes acessíveis pelo catálogo. As imagens dos cartões são ilustrações geradas pela interface; não são capas de filmes.

### Preparação e execução local

Para executar a aplicação, use Node.js com pnpm, Python e MySQL 8. Instale as dependências do backend em um ambiente virtual:

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

Prepare o banco com `sql/criacao.sql` e a carga descrita acima **somente se ainda não existirem**. O script cria o banco e não é uma migração para bancos existentes; não o execute novamente sobre dados existentes. Configure o acesso no terminal, sem gravar a senha no repositório, e inicie a API a partir da raiz:

```powershell
$env:MYSQL_HOST = '127.0.0.1'
$env:MYSQL_PORT = '3306'
$env:MYSQL_DATABASE = 'sistema_streaming'
$env:MYSQL_USER = 'root'
$env:MYSQL_PASSWORD = 'sua-senha'
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

Em outro terminal, instale e inicie a interface:

```powershell
cd frontend
pnpm install --frozen-lockfile
pnpm run dev
```

Abra o endereço exibido pelo Vite (normalmente `http://localhost:5173`). O servidor de desenvolvimento encaminha `/api` à API em `127.0.0.1:8000`. A documentação interativa está em `http://127.0.0.1:8000/docs`. Para criar a versão de produção da interface, execute `pnpm run build` dentro de `frontend`. Na hospedagem, configure um proxy para encaminhar `/api` ao backend.

### Contrato atual de país

Os endpoints abaixo já usam país: `pais(id, codigo, nome)`, `cliente.id_pais` e `filme_pais`. A [arquitetura de países](docs/arquitetura-paises.md) documenta evoluções futuras, incluindo vigência e país histórico da sessão. A filtragem pública atual não autoriza reprodução.

- `GET /api/generos` e `GET /api/paises`: opções dos filtros.
- `GET /api/filmes?busca=&genero=1&pais=1&pagina=1&por_pagina=12`: lista e total; filtros são opcionais, combinados e a busca trata `%` e `_` como caracteres literais. Páginas começam em 1, com até 50 itens.
- `GET /api/filmes/{id}?pais=1`: detalhes e gêneros; retorna 404 se o filme não existir ou não estiver disponível no país selecionado.
- Parâmetros fora dos limites retornam 422; indisponibilidade do banco retorna 503 sem expor credenciais.

Esta entrega é a base do catálogo, não a versão completa do roteiro. Migrações versionadas, contas e recuperação de acesso, favoritos e avaliações, assinaturas, player, administração, testes integrados e publicação ainda precisam ser implementados. A carga e as consultas existentes continuam independentes da aplicação; as consultas analíticas ainda precisam ser validadas conforme o manual.

## Contas em desenvolvimento

A migração `sql/migracoes/001_contas.sql` acrescenta contas, sessões e tokens de recuperação sem modificar clientes existentes. Faça backup e aplique esse arquivo **uma vez** ao banco `sistema_streaming`, depois da criação das tabelas originais. Clientes gerados anteriormente não recebem senha nem acesso automaticamente. A migração ainda não possui executor ou controle automático de versões.

A interface oferece cadastro, entrada, saída, consulta dos próprios dados e recuperação de senha. A API guarda hashes scrypt das senhas e hashes dos tokens; sessões expiram após oito horas, e a redefinição revoga as sessões existentes. O token de sessão é mantido em `sessionStorage`, até o logout ou o fechamento da aba. O perfil de novas contas é sempre `cliente`; não há interface para criar administradores.

Para habilitar recuperação de acesso, configure no processo da API `SMTP_HOST`, `SMTP_PORT` (padrão 587), `SMTP_FROM`, `PUBLIC_FRONTEND_URL` e, se necessário, `SMTP_USER` e `SMTP_PASSWORD`. O servidor SMTP deve oferecer STARTTLS. Sem essa configuração, a API informa que a recuperação não está disponível. Em produção, `PUBLIC_FRONTEND_URL` deve usar HTTPS e apontar para a interface. As instruções de recuperação expiram em 30 minutos.

**Estado de validação:** a implementação de contas ainda não foi verificada em execução com MySQL, SMTP e interface. Antes de disponibilizá-la publicamente, complete a revisão de segurança e testes de autorização e concorrência, incluindo limitação de tentativas e requisições, proteção contra enumeração de contas e verificação da entrega de email. A configuração local e os endpoints atuais são uma base de desenvolvimento, não uma implantação pronta para produção.

Testes locais das primitivas de senha e token:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend/tests -v
```
