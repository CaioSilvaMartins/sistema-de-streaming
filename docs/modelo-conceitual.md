# Modelo conceitual — versão de 04/12/2026

O modelo, o código e a base local usam país como entidade geográfica. A [arquitetura de países](arquitetura-paises.md) distingue a estrutura atual das evoluções futuras de vigência e histórico.

O modelo conceitual descreve as entidades, os atributos e os relacionamentos do sistema de streaming. O diagrama Mermaid abaixo apresenta os relacionamentos; os atributos e as cardinalidades estão detalhados nas tabelas. O esquema relacional e o DDL correspondem a etapas distintas da modelagem.

## Entidades e atributos

As tabelas a seguir apresentam as entidades e seus atributos. Cada `id` é o identificador da respectiva entidade.

| Entidade | Atributos |
| --- | --- |
| Cliente | **id**, nome completo, email, data de nascimento, data de cadastro |
| Assinatura | **id**, data início, data término |
| Plano | **id**, nome, valor mensal, quantidade dispositivos, qualidade máxima |
| País | **id**, código, nome |
| Sessão | **id**, data, h. início, duração, dispositivo, qualidade |
| Filme | **id**, título, ano lançamento, duração, classificação indicativa, produtora, idioma original, sinopse |
| Gênero | **id**, tipo |

| Relacionamento com atributos | Atributos |
| --- | --- |
| Avalia (Cliente–Filme) | nota, data |
| Favorita (Cliente–Filme) | data |

## Diagrama equivalente

A representação abaixo apresenta os relacionamentos, enquanto os atributos estão nas tabelas anteriores. Os rótulos descrevem a função de cada relacionamento denominado “Contém” no diagrama conceitual. Os limites mínimos e máximos de participação estão detalhados na tabela de cardinalidades.

```mermaid
erDiagram
    CLIENTE ||--o{ ASSINATURA : realiza
    PLANO ||--o{ ASSINATURA : referencia
    PAIS ||--o{ CLIENTE : residencia
    CLIENTE ||--o{ SESSAO : inicia
    FILME ||--o{ SESSAO : exibido
    CLIENTE }o--o{ FILME : avalia
    CLIENTE }o--o{ FILME : favorita
    FILME }o--|{ PAIS : disponibilidade
    FILME }o--|{ GENERO : classificacao
```

## Cardinalidades dos relacionamentos

A coluna de participação informa quantas ocorrências do relacionamento cada instância da entidade pode ter. Esses limites estão expressos textualmente, independentemente da posição dos símbolos na notação Mermaid.

| Relacionamento | Participação de uma entidade | Participação da outra entidade |
| --- | --- | --- |
| Realiza | Cliente: 0 a N assinaturas | Assinatura: exatamente 1 cliente |
| Contém (Assinatura–Plano) | Assinatura: exatamente 1 plano | Plano: 0 a N assinaturas |
| Pertence | Cliente: exatamente 1 país | País: 0 a N clientes |
| Inicia | Cliente: 0 a N sessões | Sessão: exatamente 1 cliente |
| Contém (Sessão–Filme) | Sessão: exatamente 1 filme | Filme: 0 a N sessões |
| Avalia | Cliente: 0 a N filmes | Filme: 0 a N clientes |
| Favorita | Cliente: 0 a N filmes | Filme: 0 a N clientes |
| Contém (Filme–País) | Filme: 1 a N países | País: 0 a N filmes |
| Contém (Filme–Gênero) | Filme: 1 a N gêneros | Gênero: 0 a N filmes |

## Decisões representadas e justificativas

- Cliente pode se cadastrar antes de contratar um plano e, portanto, pode ter zero assinaturas. A reprodução exige assinatura vigente. Clientes com períodos encerrados permanecem cadastrados e mantêm o histórico.
- Assinatura tem identidade própria para permitir períodos distintos do mesmo cliente no mesmo plano, inclusive retorno após uma troca.
- Sessão tem identidade própria: reassistir ao mesmo filme gera uma nova ocorrência.
- Cada cliente referencia um único país da conta. País possui código único e nome. O catálogo e os levantamentos geográficos usam país.
- Disponibilidade do catálogo e consumo são fatos distintos: Filme–País registra disponibilidade; Sessão registra consumo.
- Um filme pode ter vários gêneros. Na soma por gênero, seus minutos entram em cada gênero associado; a soma desses grupos pode superar o tempo total do cliente.
- Nota pertence a Avalia, e a data em Favorita representa quando a associação atual foi criada.
- Chaves estrangeiras serão definidas no esquema relacional, não acrescentadas ao modelo conceitual.

## Regras propostas para consolidar na próxima etapa

As regras a seguir complementam o modelo conceitual e representam propostas para consolidação no esquema relacional. São decisões de modelagem adicionais aos requisitos explícitos do enunciado.

1. Assinatura: término ausente indica período aberto; quando preenchido, deve ser posterior ao início. Adotar intervalos de vigência [início, término), sem sobreposição para um mesmo cliente. Uma assinatura futura aberta não torna o cliente ativo antes do início.
2. Cliente ativo: possui assinatura vigente na data de referência.
3. Avaliação: uma avaliação atual por par cliente/filme; nota de 1 a 5. Alterar a nota atualiza a ocorrência, sem exigir histórico de notas.
4. Favorito: no máximo uma associação atual por par cliente/filme. Remover desfaz a associação; favoritar novamente cria uma nova data.
5. Duração de sessão e filme: explicitar unidade em minutos. Quantidade de dispositivos em Plano significa máximo permitido simultaneamente.
6. Consumo por país: a consulta demonstrativa usa o país atual do cliente. A estrutura atual não preserva o país utilizado em cada sessão; esse histórico será acrescentado antes da reprodução real.
7. Definir e-mail único, limites de qualidade de reprodução e exigência de assinatura vigente/disponibilidade por país para novas sessões.
8. Definir se preço e limites de Plano são constantes no escopo. O modelo não guarda versões históricas desses atributos.
9. Fixar interpretação de “último mês” e “último trimestre” e usar data de referência controlada na demonstração.
10. Consulta 5: as sessões dos títulos disponíveis em Y são contadas globalmente. A consulta 8 conta apenas sessões de clientes vinculados a Y.
11. Consulta 7: a média do máximo permitido por plano é o próprio limite quando a definição do plano é fixa; o resultado é NULL para planos sem clientes ativos.

## Cobertura das dez consultas

| Consulta | Informações disponíveis |
| --- | --- |
| 1 — catálogo por país | Filme–País e título |
| 2 — favoritos por data | Cliente–Favorita–Filme e data |
| 3 — gênero e média de nota | Filme–Gênero e Avalia.nota |
| 4 — filmes sem sessões no período | Filme–Sessão e data/hora |
| 5 — sessões e minutos dos títulos disponíveis em Y | Filme–País, Sessão e duração; consumo global dos títulos disponíveis |
| 6 — horas por gênero do cliente | Cliente–Sessão–Filme–Gênero; documentar contagem em vários gêneros |
| 7 — ativos por plano e limite de dispositivos | Assinatura, vigência e Plano.quantidade dispositivos |
| 8 — ranking por país do último mês | Cliente–País, Sessão, Filme e duração; país atual do cliente, sem histórico de mudanças |
| 9 — percentual de qualidade por cliente/período | Sessão.qualidade, cliente e data/hora |
| 10 — mudanças de plano no trimestre | Assinatura, cliente, plano e datas; comparar períodos consecutivos e planos diferentes |

## Próxima etapa

A base local acompanha o [esquema relacional](modelo-relacional.md). O arquivo `sql/criacao.sql` cria uma base nova; as próximas evoluções da aplicação serão introduzidas por migrações específicas.

