# Países, disponibilidade e consumo

Atualização de 04/12/2026. País é a entidade geográfica usada pelo catálogo, cadastro e indicadores. Código, DDL e base local usam a mesma estrutura de onze tabelas.

## Estrutura adotada agora

| Elemento | Estrutura e significado |
| --- | --- |
| `pais` | `id`, `codigo` único e `nome`; a semente contém BR/Brasil e PT/Portugal |
| `cliente.id_pais` | FK obrigatória para o país da conta |
| `filme_pais` | Associação N:N com PK composta por `id_filme` e `id_pais`; define disponibilidade |

País é uma entidade com identidade própria. Não há coluna `pais.pais`: código e nome identificam e apresentam o país. A API usa IDs nas referências e filtros; `codigo` é o código estável de cadastro, como BR ou PT.

```mermaid
erDiagram
    PAIS ||--o{ CLIENTE : pais_da_conta
    PAIS ||--o{ FILME_PAIS : oferece
    FILME ||--|{ FILME_PAIS : disponibilidade
    CLIENTE ||--o{ SESSAO : inicia
    FILME ||--o{ SESSAO : reproduzido
```

O gerador mantém ao menos um país por filme. A FK isolada não garante esse mínimo; a verificação da carga confere a regra. Filmes sem oferta vigente poderão ser admitidos quando a disponibilidade temporal for implementada.

## Contrato implementado nos arquivos

| Operação | Contrato |
| --- | --- |
| `GET /api/paises` | Retorna `id`, `codigo` e `nome`, ordenados por nome |
| `GET /api/filmes?pais=1` | Filtra pelo ID do país, em conjunto com busca, gênero e paginação |
| `GET /api/filmes/{id}?pais=1` | Usa o mesmo filtro de disponibilidade nos detalhes |
| `POST /api/cadastro` | Recebe `id_pais`; valida a existência do país antes de criar o cliente |
| `GET /api/conta` | Inclui `id_pais` do cliente autenticado |

O cadastro mostra países e a interface consulta `/api/paises`. A base local acompanha esse contrato.

Os filtros de catálogo ainda são públicos e opcionais. “Todos os países” consulta a união do catálogo, sem duplicar títulos. Esse modo é demonstrativo e não concede reprodução. O player ainda não foi implementado. O país declarado no cadastro não comprova a localização física da pessoa.

País e idioma são dados independentes. País também não muda automaticamente moeda ou preço dos planos; preços por país exigirão uma modelagem própria.

## Evolução antes da reprodução real

1. Resolver o país autorizado no backend a partir da conta autenticada. Uma escolha de demonstração no navegador não poderá substituí-lo. Na navegação de uso autenticado, remover a opção global e rejeitar um país explícito conflitante.
2. Introduzir disponibilidade temporal por filme e país: `inicio_em` e `fim_em`, em UTC, no intervalo `[início, término)`. Término ausente representa período aberto. Evitar intervalos sobrepostos para o mesmo filme e país, inclusive em alterações concorrentes.
3. Registrar `sessao.id_pais_catalogo` e o instante de início, além da referência à permissão utilizada. As referências precisam corresponder ao mesmo filme e país. País da sessão não será recalculado após mudanças no cadastro.
4. Revalidar assinatura, disponibilidade e qualidade ao autorizar a mídia. Proteger a entrega do vídeo, além da operação que inicia a sessão. Novas autorizações devem respeitar o término da oferta.
5. Implementar alteração auditada do país da conta, inicialmente restrita à administração. Não reescrever sessões antigas nem mudar planos automaticamente.

Essas alterações são planejamento. A versão atual usa a associação simples `filme_pais` e não exige essas novas colunas.

## Levantamento de dados

O país é a unidade geográfica dos relatórios demonstrativos.

Relatórios atuais que agrupam sessões por `cliente.id_pais` refletem o cadastro atual. Depois de implementar o histórico, os indicadores de consumo usarão o país do catálogo registrado em cada sessão. Esse dado representará o mercado autorizado, sem afirmar medir localização física.

Não inferir localização histórica com base no cadastro atual sem identificar a inferência.

## Dados da demonstração

A semente contém dois países, Brasil e Portugal. Cada cliente referencia um país e cada título possui uma ou mais associações em `filme_pais`.

O gerador cria dados de demonstração com semente controlada e exige tabelas vazias. Não deve ser executado para completar uma base populada.

As consultas 1, 5 e 8 usam país. A 5 considera consumo global dos títulos disponíveis no país selecionado; a 8 usa o país atual dos clientes.

## Verificações necessárias

- Listagem e detalhes aplicam o mesmo país; busca, gênero e paginação continuam combinados.
- Filmes disponíveis em dois países aparecem uma única vez na visão global.
- Cadastro aceita país existente e recusa referência inválida; os dados da conta devolvem `id_pais`.
- Gerador e carga usam `pais`, `filme_pais` e FKs consistentes. Cada sessão gerada usa um filme disponível no país do cliente.
- Executar API e interface com os dois países e conferir as consultas sobre dados conhecidos.
- Antes do player, validar fronteiras temporais, concorrência e preservação do país histórico conforme o planejamento acima.
