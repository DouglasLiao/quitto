# 0005 — Concerns transversais vivem em `infrastructure/`

- **Status:** Aceito
- **Data:** 2026-12-07

## Contexto

O app `site_manage` mantinha concerns transversais (autenticação, paginação,
permissões, signals) soltos na raiz do app, misturados com a configuração do
app. Isso contrariava a estrutura em camadas do ADR 0001, onde detalhes técnicos
de framework pertencem à camada de infraestrutura.

## Decisão

Concerns transversais passam a residir em `site_manage/infrastructure/`:

- `authentication.py` — `JWTCookieAuthentication` (lê o JWT de cookie e header).
- `pagination.py` — `CustomPageNumberPagination`.
- `permissions.py` — classes de permissão do DRF.

> **Atualização (follow-up):** `signals.py` foi **removido**. Era um receiver
> órfão (recalculava folhas DRAFT ao salvar um Provider) nunca registrado em
> `AppConfig.ready()`. Optou-se por apagar o código morto em vez de registrá-lo;
> o recálculo continua explícito via endpoint.

As strings de caminho pontilhado em `core/settings.py` foram atualizadas (ex.:
`DEFAULT_PAGINATION_CLASS` e a classe de autenticação apontam para
`site_manage.infrastructure.*`), e todos os importadores foram ajustados.

## Consequências

- A raiz do app fica enxuta; detalhes de framework ficam concentrados na camada
  de infraestrutura, coerente com o ADR 0001.
- Mover esses arquivos exige atualizar settings e importadores em conjunto —
  caminhos pontilhados em settings são acoplamento por string e não são
  verificados pelo type checker.
- O `signals.py` órfão (receiver não registrado em `AppConfig.ready()`) foi
  removido num follow-up posterior; ver nota acima.

## Alternativas consideradas

- **Manter os concerns na raiz do app:** rejeitado; inconsistente com a camada
  de infraestrutura.
- **Criar um app separado para concerns compartilhados:** rejeitado; esses
  concerns são específicos de `site_manage`, não globais.
