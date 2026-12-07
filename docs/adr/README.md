# Architecture Decision Records (ADRs)

Este diretório registra as decisões arquiteturais do monorepo **Quitto**. Cada
ADR documenta uma decisão tomada, o contexto que a motivou, suas consequências e
as alternativas descartadas. Visão geral da arquitetura: ver
[`../../ARCHITECTURE.md`](../../ARCHITECTURE.md).

## Índice

| # | Título | Resumo |
|---|--------|--------|
| [0001](0001-estrutura-em-camadas-do-backend.md) | Estrutura em camadas do backend | DDD/CQRS por app; `domain/` só quando há lógica real; apps triviais permanecem flat. |
| [0002](0002-models-shim-de-reexport.md) | `models.py` como shim de re-export | `models.py` re-exporta explicitamente os modelos de `infrastructure/models.py`, preservando o `app_label` do Django. |
| [0003](0003-organizacao-de-testes.md) | Organização de testes | Testes vivem só no pacote `tests/` por app; removido o `tests.py` que sombreava o pacote. |
| [0004](0004-seeder-unico-via-management-command.md) | Seeder único | Semeadura só via `manage.py populate_db`; script standalone duplicado removido. |
| [0005](0005-concerns-transversais-em-infrastructure.md) | Concerns transversais em `infrastructure/` | Auth, paginação, permissões e signals movidos para `site_manage/infrastructure/`. |
| [0006](0006-frontend-feature-first.md) | Frontend feature-first | `src/features/` + `src/shared/`; `use*` reservado a hooks reais. |
| [0007](0007-token-reset-cifrado-para-worker-email.md) | Token de reset cifrado para o worker | Token de reset cifrado (Fernet) no evento Redis; banco guarda só o hash. |

## Como adicionar um novo ADR

1. Copie o número seguinte da sequência (`0007-...`), com um slug curto e
   descritivo no nome do arquivo.
2. Siga o formato padrão (MADR simplificado): **Título**, **Status**
   (Proposto / Aceito / Substituído / Obsoleto), **Data**, **Contexto**,
   **Decisão**, **Consequências** e **Alternativas consideradas**.
3. Documente o que **é**, não aspirações; descreva o estado real do código.
4. Adicione a linha correspondente na tabela de índice acima.
5. Ao substituir uma decisão, não apague o ADR antigo: marque seu status como
   "Substituído por 000X" e referencie o novo.
