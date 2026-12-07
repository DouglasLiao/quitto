# Arquitetura — Quitto (Folha de Pagamento PJ)

Este documento é a visão geral da arquitetura do monorepo **Quitto**. Para o
mapa de funcionalidades e fluxos de negócio, ver
[`FLUXO_E_FEATURES.md`](FLUXO_E_FEATURES.md) e [`README.md`](README.md). Para as
decisões que levaram a esta estrutura, ver os
[ADRs](docs/adr/README.md).

## Visão geral do monorepo

O repositório é um monorepo que isola responsabilidades por pilar:

```
quitto/
├── payroll-backend/          # API Django REST Framework (Python)
├── payroll-frontend/         # Aplicação React + Vite + TypeScript
├── payroll-landing-page/     # Landing page
├── payroll-design-system/    # Design system compartilhado (@payroll/design-system)
├── payroll-nginx/            # Reverse proxy (nginx.conf)
├── docker-compose.yml        # Orquestração dos serviços
├── Makefile
└── docs/adr/                 # Architecture Decision Records
```

## Backend (`payroll-backend`)

Django REST Framework organizado por apps. Apps com regra de negócio relevante
seguem camadas (Clean Architecture / DDD + CQRS); apps triviais permanecem flat.

Apps: `users`, `site_manage`, `app_emails`, `core` (config do projeto) e
`utils` (helpers compartilhados).

### Diagrama de camadas por app (apps com regra de negócio)

```
site_manage/                     # app em camadas (exemplo completo)
├── models.py                    # shim: re-export de infrastructure/models.py (ADR 0002)
├── apps.py                      # AppConfig.ready() importa infrastructure.models
├── admin.py
├── api/                         # entrega HTTP
│   ├── views.py
│   ├── serializers.py
│   └── urls.py
├── application/                 # orquestração (CQRS)
│   ├── commands/                # escritas: payroll/report/csv/excel/email services
│   └── queries/                 # leituras: selectors.py
├── domain/                      # lógica pura — SÓ quando existe (ADR 0001)
│   └── payroll_calculator.py
├── infrastructure/              # detalhes técnicos (ADR 0005)
│   ├── models.py                # modelos ORM reais
│   ├── authentication.py        # JWTCookieAuthentication
│   ├── pagination.py
│   └── permissions.py
├── management/commands/
│   └── populate_db.py           # seeder único (ADR 0004)
├── migrations/
└── tests/                       # pacote de testes (ADR 0003)

users/                           # app em camadas, SEM domain/ (não há lógica de domínio)
├── models.py                    # shim de re-export (ADR 0002)
├── api/            (views, serializers, urls, permissions)
├── application/    (commands/, queries/)
├── infrastructure/ (models.py)
└── tests/

app_emails/                      # app trivial: permanece FLAT (ADR 0001)
├── models.py  services.py  views.py  admin.py  tests.py  migrations/

utils/                           # pacote de helpers compartilhados (não é app em camadas)
└── redis_publisher.py

core/                            # configuração do projeto Django
└── settings.py  urls.py  asgi.py  wsgi.py
```

### Convenções do backend

- **Camadas (apps com negócio):** `api/` (HTTP) → `application/` (`commands/`
  escritas, `queries/` leituras — CQRS) → `domain/` (negócio puro, só quando
  existe) → `infrastructure/` (ORM + concerns transversais).
- **`domain/` é condicional:** existe apenas quando há lógica de domínio real
  (ex.: `site_manage/domain/payroll_calculator.py`). `users` não tem `domain/`.
- **`models.py` é shim de re-export** sobre `infrastructure/models.py`, com
  imports explícitos + `__all__`, preservando o `app_label` do Django (ADR 0002).
- **Apps triviais permanecem flat** por decisão explícita (`app_emails`) —
  layering um app quase vazio seria over-engineering (ADR 0001).
- **`utils/`** é pacote de helpers compartilhados, não um app em camadas.
- **Concerns transversais** (auth, paginação, permissões) vivem em
  `infrastructure/`; caminhos pontilhados em `core/settings.py` apontam para lá
  (ADR 0005).
- **Testes** vivem só no pacote `tests/` de cada app; sem `tests.py` sombreador
  (ADR 0003).
- **Seeding** só via `manage.py populate_db` (ADR 0004).

## Frontend (`payroll-frontend/src`)

Organização **feature-first**: cada feature co-localiza sua `api/`,
`components/`, `hooks/` e `pages/`; o que é genérico vive em `shared/`.

### Diagrama feature-first

```
src/
├── App.tsx  main.tsx  App.css  index.css      # entradas na raiz
├── features/
│   ├── auth/         api/  context/  pages/
│   ├── dashboard/    api/  components/  hooks/  pages/
│   ├── payroll/      api/  components/  pages/  calculations/
│   ├── providers/    api/  pages/
│   ├── admin/        api/  pages/
│   ├── reports/      pages/
│   └── settings/     pages/
└── shared/
    ├── api/          client.ts            # instância base do axios
    ├── components/   buttons/ dialogs/ table/ routing/ ... (UI genérica)
    ├── contexts/     ThemeContext.tsx
    ├── hooks/        useToast.ts
    ├── layouts/      MainLayout.tsx
    ├── pages/        LandingPage.tsx  UnauthorizedPage.tsx
    ├── types/        index.ts
    └── utils/        formatters, validators, calendarUtils, ...
```

### Convenções do frontend

- **Feature-first:** código de uma feature fica junto em
  `src/features/<feature>/`; o genuinamente compartilhado vai para `src/shared/`.
- **Imports via path alias** `src/...` do TypeScript.
- **Instância base de API:** `src/shared/api/client.ts`; cada feature tem seu
  `api/` com os clients específicos (ex.: `features/dashboard/api/dashboardApi.ts`).
- **Prefixo `use*` só para React hooks reais.** Um cálculo puro antes nomeado
  `usePayrollCalculations` foi renomeado para `calculatePayroll` em
  `features/payroll/calculations/payrollCalculations.ts` (ADR 0006).

## Decisões arquiteturais (ADRs)

As decisões que moldaram esta estrutura estão em [`docs/adr/`](docs/adr/README.md):

- 0001 — Estrutura em camadas do backend
- 0002 — `models.py` como shim de re-export
- 0003 — Organização de testes
- 0004 — Seeder único via management command
- 0005 — Concerns transversais em `infrastructure/`
- 0006 — Frontend feature-first
- 0007 — Token de reset cifrado para o worker de e-mail

## Known issues / follow-ups

Problemas conhecidos aflorados durante o refactor estrutural. Todos já
**resolvidos** nos follow-ups de segurança; registro mantido para histórico.

- **`site_manage/infrastructure/signals.py` órfão.** ✅ Resolvido: o receiver
  `update_draft_payrolls_on_provider_change` nunca era registrado em
  `AppConfig.ready()`. Optou-se por remover o código morto (ADR 0005, nota de
  follow-up); o recálculo continua explícito via endpoint.
- **`tests/test_config_integration.py::test_get_configuration` (`4 != 1`).**
  ✅ Resolvido: a resposta do endpoint é **paginada** (`{count, next, previous,
  results}` = 4 chaves), e o teste lia `len(response.data)` sobre o envelope em
  vez de `results`. O selector `payroll_config_list(company_id=...)` sempre
  filtrou corretamente; a correção foi no teste.
- **Token de reset vs. worker de e-mail.** ✅ Resolvido: ver ADR 0007 — o token
  bruto é cifrado (Fernet) e só o ciphertext trafega no evento Redis; o banco
  continua guardando apenas o hash.
- **Recibo para SUPER_ADMIN.** ✅ Decidido: deny-by-default (um SUPER_ADMIN sem
  empresa recebe 404), travado por teste de regressão.
