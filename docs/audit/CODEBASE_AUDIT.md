# CODEBASE_AUDIT — Fase 1 (Auditoria do Backend)

> Auditoria em **2026-12-09**, branch `main` (`9683d1f`).
> **Nenhum arquivo de código-fonte foi modificado.** Todos os números abaixo
> foram medidos no container de teste, não estimados. Sondas temporárias de
> medição viveram fora do repositório e foram apagadas.

## 0. Conclusão de partida: este não é um backend "sem arquitetura"

A premissa do prompt de refatoração — extrair services, criar selectors, separar
camadas — **já foi executada neste repositório**. Existem:

- camadas `api/` → `application/{commands,queries}/` → `domain/` → `infrastructure/`;
- 7 ADRs (`docs/adr/0001`–`0007`) justificando cada decisão estrutural;
- `ARCHITECTURE.md` que descreve com precisão o que está no disco;
- uma auditoria anterior (`.cartographer/`, 222 achados) cujos P0 foram em boa
  parte **corrigidos** — verifiquei um a um (§6).

Portanto a recomendação **não** é refatorar a arquitetura de novo. É **terminar
e endurecer** o que foi começado: a estrutura está no lugar, mas as regras que
ela promete são violadas em pontos concretos, e o núcleo de negócio — o cálculo
da folha — não tem rede de testes.

Reescrever a estrutura agora seria churn sem ganho e destruiria a rastreabilidade
dos ADRs. **Recomendo rejeitar a reestruturação em massa** e executar o plano
cirúrgico em `REFACTORING_PLAN.md`.

## 1. Estrutura descoberta

```
payroll-backend/                        9.413 LOC Python (sem migrations/caches)
├── core/            config do projeto  (settings 411, urls 19, exceptions 114)
├── users/           1.064 LOC   auth, empresas, assinaturas, config de folha
│   ├── api/         views 920 · serializers 107 · urls 153 · permissions 13
│   ├── application/ commands/{user_service 526, company_manager 255} · queries/selectors 80
│   ├── infrastructure/models.py 214
│   ├── integration.py 35          ← interface pública p/ outros apps
│   └── tests/       2 arquivos, 14 testes
├── site_manage/     3.451 LOC   prestadores, folhas, dashboard, relatórios
│   ├── api/         views 882 · serializers 416 · urls 107
│   ├── application/ commands/{payroll 766, excel 433, csv 187, report 135, email 70}
│   │                queries/selectors 253
│   ├── domain/      payroll_calculator.py 782   ← o núcleo do produto
│   ├── infrastructure/ models 598 · permissions 103 · authentication 52 · pagination 17
│   ├── management/commands/populate_db.py 399
│   ├── integration.py 17
│   └── tests/       3 arquivos, 13 testes
├── app_emails/      flat por decisão (ADR 0001) — models 73 · services 147
├── utils/           redis_publisher 61 · token_crypto 40
└── testing/         factories.py 96 (factory-boy + Faker)
```

### Mapa de domínios e dependências

```mermaid
graph TD
    subgraph core["core (config)"]
        S[settings.py]
        EX[exceptions.py]
    end

    subgraph users["users — Identidade, Tenancy, Billing"]
        UA[api/views 920]
        UC[application/commands]
        UQ[application/queries/selectors]
        UM[infrastructure/models<br/>Company · User · Subscription · PasswordResetToken]
        UI[integration.py]
    end

    subgraph sm["site_manage — Folha de Pagamento"]
        SA[api/views 882]
        SC[application/commands<br/>payroll · excel · csv · report · email]
        SQ[application/queries/selectors]
        SD[domain/payroll_calculator 782]
        SM[infrastructure/models<br/>Provider · Payroll · PayrollItem · Payment<br/>PayrollConfiguration · PayrollMathTemplate]
        SI[integration.py]
        SINF[infrastructure/<br/>auth · permissions · pagination]
    end

    subgraph emails["app_emails (flat)"]
        EM[models + services]
    end

    subgraph ext["Externo"]
        R[(Redis<br/>payroll.events)]
        W[["Worker de e-mail<br/>NÃO EXISTE NESTE REPO"]]
        MH[MailHog / SMTP]
    end

    UA --> UC --> UM
    UA --> UQ
    SA --> SC --> SD
    SA --> SQ --> SM
    SC --> SM

    SM -->|FK Company, User| UM
    EM -->|FK Company| UM

    UQ -.->|import| SI
    UI -.->|import tardio dentro de função| SI
    UA ==>|acopla direto: serializers, selectors, models| sm
    SA -.->|subscription_can_add_provider| UQ
    SQ -.->|import User| UM

    UA --> R --> W
    W -.->|não entrega hoje| MH
    SC --> MH
    S -.->|caminhos pontilhados| SINF

    classDef bad fill:#ffdddd,stroke:#cc0000,stroke-width:2px
    classDef ghost fill:#eeeeee,stroke:#999999,stroke-dasharray: 5 5
    class UA bad
    class W ghost
```

As arestas em vermelho/pontilhado são os pontos de atrito analisados em §3.

## 2. Superfície de API (contratos a preservar)

~40 endpoints. **Autenticação:** JWT via cookie httpOnly *ou* header
`Authorization`. **Padrão global:** `IsAuthenticated` + paginação
`CustomPageNumberPagination` (`page`, `page_size`, máx. 100).

| Rota | Métodos | Permissão |
|---|---|---|
| `/providers/` | GET, POST | `IsAuthenticated` + `IsCustomerAdminOrReadOnly` |
| `/providers/<pk>/` | GET, PUT, PATCH, DELETE | idem |
| `/providers/bulk-vt-fare/` | POST | idem |
| `/payrolls/` | GET | idem |
| `/payrolls/<pk>/` | GET, PUT, PATCH, DELETE | idem (DELETE só em `DRAFT` → 409) |
| `/payrolls/calculate/` | POST | idem + checagem inline de role |
| `/payrolls/<pk>/close/`, `/mark-as-paid/`, `/reopen/` | POST | idem *(depreciados)* |
| `/payrolls/<pk>/transition/` | POST `{action}` | idem *(substituto unificado)* |
| `/payrolls/<pk>/export-file/` | GET | idem (XLSX) |
| `/payrolls/monthly-report/` | GET | idem (CSV) |
| `/payrolls/email-report/` | POST | idem |
| `/payrolls/stats/` | GET | idem |
| `/dashboard/` | GET | `IsAuthenticated` + role inline |
| `/receipt/<pk>/` | GET | `IsAuthenticated`, escopo por tenant → 404 cross-tenant |
| `/users/auth/token/`, `/refresh/` | POST | `AllowAny` (throttle `10/min`) |
| `/users/auth/me/`, `/logout/`, `/change-password/`, `/update-timeout/` | — | `IsAuthenticated` |
| `/users/auth/register/` | POST | `AllowAny` (throttle `3/hour`) |
| `/users/auth/password-reset/{request,confirm}/` | POST | `AllowAny` (throttle `5/hour`) |
| `/users/companies/...` (8 rotas) | — | `IsSuperAdmin` |
| `/users/subscriptions/...` (3 rotas) | — | `IsSuperAdmin` |
| `/users/math-templates/`, `/payroll-configs/...` | — | `IsSuperAdmin` |
| `/users/super-admin/stats/` | GET | `IsSuperAdmin` |

**Throttling** configurado e aplicado nos 4 escopos de auth — correto, inclusive
a classe `FunctionScopedRateThrottle` que resolve a limitação real do
`ScopedRateThrottle` com `@api_view`.

## 3. Achados — classificados por risco

### 🔴 P0 — Críticos

---

**C1 — O motor de cálculo da folha tem 0% de cobertura de testes.**

`site_manage/domain/payroll_calculator.py` — 782 LOC, 153 statements,
**0% cobertos**. `payroll_service.py` — 766 LOC, **13%**.

Este é um sistema de folha de pagamento: o cálculo *é* o produto. Hoje nada
impede que uma mudança em `calcular_dsr`, `calcular_hora_extra_50`,
`calcular_desconto_falta_por_dia` ou `calcular_vale_transporte` altere
silenciosamente valores pagos a pessoas reais. São 29 testes no total para
9.413 LOC, e nenhum deles toca a aritmética.

Agravante: existe um projeto irmão `data_audit/` (com 6 arquivos de teste,
incluindo `test_calculations.py` e `test_parity.py`) cuja razão de existir é
justamente reconciliar discrepâncias de cálculo em planilhas. O risco já se
materializou uma vez.

*Evidência:* relatório `--cov` do baseline; smoke da sonda confirmou que
`calcular_valor_hora(4400, 220) = 20.00` e que o módulo é importável — ou seja,
não há nada de errado com o código, apenas nada que o proteja.

---

**C2 — O stack de desenvolvimento não sobe (`SECRET_KEY`).**

Verificado: `docker compose run --rm --no-deps backend python manage.py check`
→ `ValueError: SECRET_KEY environment variable is not set!`.
Detalhe completo em `DOCKER_AUDIT.md` §3.

---

**C3 — Não existe CI para o backend.**

`.github/workflows/` só contém `deploy-landing-page.yml`. A suíte, o `check` e o
`ruff` existem, funcionam, e **nada os executa num merge**. Toda a disciplina
descrita nos ADRs depende de execução manual.

---

**C4 — O fluxo de recuperação de senha não entrega e-mail neste ambiente.**

`users/api/views.py:password_reset_request` grava o token (hash no banco),
cifra o token bruto (Fernet, ADR 0007 — correto) e publica
`user.password_reset_requested` no canal Redis `payroll.events`.
**Nenhum consumidor existe neste repositório nem no `docker-compose.yml`.**
O endpoint responde `200` ("se o e-mail estiver cadastrado, você receberá
instruções") e nada acontece. É uma dependência externa não declarada.

Além disso `event_publisher` (`utils/redis_publisher.py:61`) é um singleton
instanciado **no import do módulo**, acoplando a importação de
`users.api.views` à configuração do Redis.

---

### 🟠 P1 — Altos

---

**H1 — Vazamento de bounded context: `users` ↔ `site_manage` acoplados nos dois sentidos.**

O projeto criou `integration.py` em ambos os apps como interface pública — boa
decisão. Mas ela é contornada:

1. `users/application/queries/selectors.py:7-8` importa **ao mesmo tempo**
   `site_manage.integration` e `users.integration`.
2. `users/integration.py:18` faz `from site_manage.integration import ...`
   **dentro da função**, para fugir de um ciclo de import. O ciclo não foi
   removido; foi escondido. É uma dependência circular latente.
3. `users/api/views.py` importa **diretamente** de `site_manage`:
   `api.serializers.{PayrollConfigurationSerializer, PayrollMathTemplateSerializer, ProviderSerializer}`,
   `application.queries.selectors.{math_template_get_by_id, provider_list_for_user, math_template_list, payroll_config_list}`,
   `infrastructure.models.{PayrollConfiguration, PayrollMathTemplate}`,
   `infrastructure.pagination`.

O efeito é que **`PayrollConfiguration` e `PayrollMathTemplate` — modelos de
`site_manage` — são servidos sob URLs `/users/`** (`/users/math-templates/`,
`/users/payroll-configs/`). O domínio de configuração de cálculo está partido
entre dois apps, com o dono do dado (`site_manage`) e o dono da rota (`users`)
em lados opostos. Isso viola a regra 4 ("evitar manipulação direta de modelos
cross-domain") e o próprio ADR 0001.

---

**H2 — Views gordas: 920 e 882 LOC, com CRUD manual repetido ~12×.**

`users/api/views.py` (920) e `site_manage/api/views.py` (882) são os dois
maiores arquivos do backend. O padrão abaixo aparece repetido para Company,
Subscription, MathTemplate, PayrollConfig, Provider, Payroll:

```python
def _get_object(self, pk): return get_object_or_404(Model, pk=pk)
def get(...):    return Response(Ser(obj).data)
def put(...):    s = Ser(obj, data=request.data);          s.is_valid(raise_exception=True); s.save(); return Response(s.data)
def patch(...):  s = Ser(obj, data=request.data, partial=True); ...
def delete(...): obj.delete(); return Response(status=204)
```

São `APIView`s escritas à mão onde `ListCreateAPIView`/`RetrieveUpdateDestroyAPIView`
resolveriam. Três consequências mensuráveis:

- **86 warnings `drf_spectacular.W002`** no `check --deploy`: sem
  `serializer_class`, o schema OpenAPI é inútil para quase toda a API. E
  `schema.yml` está versionado, portanto vai divergir.
- **`DEFAULT_FILTER_BACKENDS` é inerte.** `DjangoFilterBackend` e
  `OrderingFilter` estão configurados globalmente, mas `APIView` não os usa.
  O código reimplementa filtros à mão — e os comentários admitem:
  *"Filtros manuais básicos compensando DjangoFilterBackend"*
  (`site_manage/api/views.py:60,235`).
- **Paginação manual** repetida em 8 views (`paginator = CustomPageNumberPagination(); ...`).

---

**H3 — `DashboardView` carrega ~130 linhas de regra de negócio na camada HTTP.**

`site_manage/api/views.py:689-820`. A view faz, dentro do método `get`:
enumeração de meses com `relativedelta`, `Payroll.objects.filter(...)` **direto
no model** (ignorando o selector), montagem de `monthly_data`, cálculo de
tendências e percentuais de crescimento, ordenação por chave `split("/")`.

Viola as regras 1 e 2 e o ADR 0001 — e é o único lugar do backend que acessa
`Payroll.objects` de dentro de uma view. `dashboard_stats_for_company()` existe
e é chamado para *parte* dos dados; o resto foi escrito ao lado dele.

Agravante: usa `datetime.now()` (naive, hora local do servidor) com
`USE_TZ=True` e `TIME_ZONE="America/Sao_Paulo"` → filtros de período erram perto
da virada do dia. Mesmo problema em `report_service.py:27`.

---

**H4 — Dois contratos de erro coexistem.**

`core/exceptions.py` define um envelope unificado e bem feito:
`{"error": {"code", "message", "field_errors"}}`. Mas o handler só normaliza
**exceções levantadas** — não respostas *retornadas*. E as views retornam corpos
ad-hoc em ~25 pontos:

```python
return Response({"error": "Apenas Customer Admin pode fechar folhas."}, status=403)
return Response({"detail": "Não encontrado."}, status=404)
return Response(serializer.errors, status=400)
```

O frontend parseia um formato; recebe dois. (O `_normalize_detail` do handler
tenta absorver o legado, o que confirma que a divergência é conhecida.)

---

**H5 — N+1 medido: `GET /users/companies/` faz 32 queries para 10 linhas.**

Medido com `CaptureQueriesContext`:

| Endpoint | Cenário | Queries |
|---|---|---:|
| `GET /users/companies/` | 10 empresas | **32** |
| `GET /payrolls/` | 5 folhas | 3 ✅ |
| `GET /providers/` | 10 prestadores | 2 ✅ |
| `GET /dashboard/` | 5 folhas | 10 |
| `GET /payrolls/stats/` | — | 3 |

Causa: `CompanySerializer` tem três `SerializerMethodField` que vão ao banco por
linha — `get_admin_count` (`obj.users.filter(...).count()`),
`get_provider_count` (`obj.providers.count()`), `get_subscription_end_date`
(`obj.subscription.end_date`) — e `company_list_filtered()` não faz
`annotate`/`prefetch_related`. Padrão 3N+2.

Os selectors de payroll/provider, em contraste, estão **bem otimizados**
(`select_related("provider__company")` + `prefetch_related("items")`) — a
disciplina existe, só não foi aplicada em `users`.

`/payrolls/stats/` emite 3 `COUNT` separados onde uma agregação condicional
resolveria em 1.

---

**H6 — Escrita durante leitura: um `GET` cria registro no banco.**

Confirmado por sonda: `math_template_list()` → contagem de `PayrollMathTemplate`
vai de **0 → 1**.

`site_manage/application/queries/selectors.py:221-237` — um *selector*, camada
de leitura por definição (o docstring do próprio arquivo diz "Selectors são
funções que LEEM dados") — executa `PayrollMathTemplate.objects.create(...)`
quando não encontra o template default. Serve `GET /users/math-templates/`.

Problemas: (a) um `GET` muta estado; (b) sem `get_or_create`, duas requisições
concorrentes colidem no `unique=True` de `name`; (c) a **mesma** lógica de
auto-criação está duplicada em
`payroll_service.py:_calcular_valores_folha` (linhas 150-168).

O lugar certo é uma data migration ou o seeder (`populate_db`), não uma query.

---

**H7 — `except Exception` engolindo erro e vazando internals ao cliente.**

Cinco endpoints de export/relatório/e-mail fazem:

```python
except Exception as e:
    return Response({"error": str(e)}, status=500)
```

(`PayrollExportFileAPIView`, `PayrollMonthlyReportAPIView`,
`PayrollEmailReportAPIView`). O texto da exceção vai para o cliente — caminhos
de arquivo, nomes de coluna, detalhes de driver — e nada é logado com
`exc_info`. Viola "preferir exceções explícitas a falhas silenciosas" e
"não engolir exceções". O handler global já produziria um 500 limpo e logado.

---

**H8 — `reference_month` é `CharField("MM/YYYY")` e é ordenado como texto.**

Medido:

```
Meta.ordering = ["-reference_month", "provider__name"]
resultado real:        ['12/2025', '11/2025', '02/2026', '01/2026']
cronológico correto:   ['02/2026', '01/2026', '12/2025', '11/2025']
```

**Bug de correção, não de estilo.** Toda listagem de folhas que cruza a virada
do ano sai fora de ordem — na API, no admin, e em qualquer relatório que confie
no `ordering` default. `PayrollListAPIView` reforça o mesmo `order_by`.

A `DashboardView` contorna com `sorted(key=lambda x: (x.split("/")[1], x.split("/")[0]))`
— prova de que o problema é conhecido e foi remendado num lugar só.

Raiz: o mês de referência é um dado temporal guardado como string não ordenável.

---

### 🟡 P2 — Médios

**M1 — CSRF.** Autenticação por cookie (`JWTCookieAuthentication` lê
`request.COOKIES["access_token"]`) sem defesa de CSRF. `JWTAuthentication` não
é `SessionAuthentication`, logo o `CsrfViewMiddleware` não protege as views DRF.
A única mitigação é `SameSite=Lax` (default). Requisições que mudam estado vindas
do SPA viajam em cookie. Mitigação real: exigir header `X-CSRFToken` quando o
token vier de cookie, ou usar `SameSite=Strict`.

**M2 — Settings monolítico.** `core/settings.py` tem 411 linhas com ramos
`if DEBUG:` / `if not DEBUG:`. A estrutura-alvo pede
`config/settings/{base,development,production,test}.py`. Além disso o
`SPECTACULAR_SETTINGS["DESCRIPTION"]` publica, na documentação da API:
*"Autenticação será implementada em fase futura. Por enquanto, todos os
endpoints estão abertos para desenvolvimento."* — **falso e perigosamente
enganoso**; a API é autenticada por padrão.

**M3 — Checagens de role duplicadas dentro das views.** `request.user.role !=
"CUSTOMER_ADMIN"` aparece inline em ~8 views de `site_manage`, *além* de
`permission_classes = [IsAuthenticated, IsCustomerAdminOrReadOnly]`. Role
comparada como **string literal** em vez de `UserRole.CUSTOMER_ADMIN` em ~15
pontos (views, selectors, permissions) — o enum existe e não é usado.

**M4 — Código morto e vestigial.**
- `Payroll.save()` e `Subscription.save()` fazem apenas `super().save()`.
- `require_role`, `super_admin_only`, `customer_admin_only`, `provider_only`,
  `admin_only` (`infrastructure/permissions.py:46-103`) — definidos,
  re-exportados por `users/api/permissions.py`, **nunca usados**.
- `users/api/permissions.py` é só um shim de re-export.
- Modelo `Payment` + `PaymentSerializer` + `/receipt/<pk>/`: **não há endpoint
  que crie `Payment`** (só o admin do Django). Dois conceitos de pagamento
  convivem — `Payment` (vestigial) e `Payroll` (real).
- Campos marcados `DEPRECATED` nos models (`absence_hours`, `vt_discount`) ainda
  são lidos pelo calculador e serializados na API.
- Branch de `SUPER_ADMIN` em `ProviderListCreateAPIView.post` é **inalcançável**:
  medido → `403`, porque `IsCustomerAdminOrReadOnly` barra escrita de não-admin
  antes. *(Isto corrige o achado "B6 → 500/IntegrityError" da auditoria
  `.cartographer` anterior: não é um 500, é código morto.)*

**M5 — 22 achados de lint, incluindo imports de módulo no meio do arquivo.**

| Regra | Qtd. | Onde |
|---|---:|---|
| F401 import não usado | 11 | `users/application/queries/selectors.py` (4), `users/api/views.py` (3), testes (2), outros |
| F811 redefinição | 6 | `PayrollConfigurationSerializer` reimportado em 6 métodos de `users/api/views.py` |
| E402 import fora do topo | 4 | `users/api/views.py:642, 644, 836, 837` |
| F841 variável não usada | 1 | `excel_service.py:336` (`sep_cell2`) |

Além do lint: **34 imports locais dentro de funções** (27 em
`users/api/views.py`, 7 em `site_manage/api/views.py`). Alguns são defensivos
contra ciclos (sintoma de H1); a maioria é só desorganização e esconde o grafo
real de dependências.

**M6 — Duplicação.** `_format_currency` implementado **3×** com a mesma
semântica BRL em `csv_service.py:20`, `excel_service.py:28`,
`report_service.py`. Transições de folha: `close/`, `mark-as-paid/`, `reopen/`
**e** `transition/` fazem o mesmo trabalho — a janela de depreciação está aberta
e não tem data de fechamento.

**M7 — Listagens sem limite.** `CompanyAdminsAPIView` e
`CompanyProvidersAPIView` retornam arrays completos sem paginação (as demais
paginam). Resposta ilimitada cresce com o tenant.

**M8 — Banco: invariantes só na aplicação.**
- Única constraint de negócio: `unique_together ["provider", "reference_month"]`.
- **Sem `CHECK`** em valores monetários e percentuais: o banco aceita
  `monthly_value` negativo, `vt_fare` negativo, percentuais > 100. As validações
  existem no domínio (`payroll_calculator` levanta `ValueError`) e na view do
  bulk-VT, mas o banco não as garante — e `bulk-vt-fare` usa `.update()`, que
  **não** chama `save()` nem validadores.
- Índices de `Payroll` são bons (5 índices, incluindo compostos para dashboard).
  `Provider.company` tem índice implícito de FK. `PasswordResetToken` indexado ✅.
- `on_delete=CASCADE` de `Company` → `User`, `Provider`, `PayrollConfiguration`,
  `Subscription`: excluir uma empresa apaga tudo. `CompanyDetailAPIView.delete`
  protege apenas `company.id == 1` por número mágico.
- Sem `conn_max_age`/pooling.

**M9 — Migrations.** 3 em `site_manage`, 2 em `users`, 2 em `app_emails`.
`makemigrations --check --dry-run` → **No changes detected** ✅. Grafo de
dependências consistente, sem `run_before` nem `RunPython` — portanto **sem
migrations de dados** e nenhum histórico editado. Estado saudável; o risco está
no `recreate_db.sh` (ver `DOCKER_AUDIT.md` §8), que apagaria tudo isso.

### 🟢 P3 — O que está bem feito (preservar)

- Camadas, ADRs e `ARCHITECTURE.md` **coerentes com o código real** — raro.
- `core/exceptions.py`: envelope de erro bem desenhado.
- Throttling de auth, incluindo a solução correta para `@api_view`.
- Reset de senha: só o **hash** SHA-256 no banco; token bruto cifrado com Fernet
  para transporte (ADR 0007); resposta sempre `200` (sem oráculo de existência).
- Endpoint de enumeração `check-email` **removido**, com teste de regressão que
  trava a regressão (`test_check_email_route_does_not_resolve`).
- `/receipt/<pk>/` com escopo de tenant e **404** (não 403) em cross-tenant —
  decisão correta, travada por teste.
- `app_emails.render_safe`: substituição de placeholder por regex em vez do
  template engine do Django — fecha o vetor de RCE via template no banco.
- Selectors de payroll/provider com `select_related`/`prefetch_related` corretos
  (3 e 2 queries, medidos).
- `PayrollMathTemplate` default protegido contra edição/remoção (403).
- `DELETE /payrolls/<pk>/` só em `DRAFT`, com **409** — máquina de estados respeitada.
- JWT não é mais ecoado no corpo da resposta de login (só cookie httpOnly).
- `env_bool()` unificado em settings; `ALLOWED_HOSTS` levanta
  `ImproperlyConfigured` com `DEBUG=False`.
- `docker-compose.test.yml`: banco efêmero em tmpfs, targets por suíte.
- `.gitattributes` com LF forçado — a decisão certa para Windows+WSL2.
- `testing/factories.py` com Faker semeado deterministicamente.
- Isolamento multi-tenant **verificado**: um `PROVIDER` da empresa B recebe
  `count=0` em `GET /payrolls/`.

## 4. Dívida técnica — resumo quantitativo

| Dimensão | Medido |
|---|---|
| LOC Python (sem migrations) | 9.413 |
| Dois maiores arquivos | `users/api/views.py` 920 · `site_manage/api/views.py` 882 |
| Testes | 29 (14 users · 13 site_manage · 2 app_emails) |
| Cobertura total | **46%** |
| Cobertura do núcleo de cálculo | **0%** (calculator) / **13%** (service) |
| Achados de lint | 22 |
| Imports locais em funções | 34 |
| Warnings de schema OpenAPI | 86 |
| Queries em `/users/companies/` (10 linhas) | 32 |
| Endpoints com envelope de erro ad-hoc | ~25 |
| Dependência circular contornada por import tardio | 1 |
| Migrations de dados | 0 |

## 5. Riscos de preservação de comportamento

O que **não pode** mudar sem aprovação explícita:

1. **Contratos de API** — o frontend consome ~40 endpoints; `/payrolls/`,
   `/dashboard/` e `/users/companies/` têm shapes de resposta detalhados
   (`monthly_aggregation`, `trends`, `stats.financial`).
2. **Autenticação** — cookie httpOnly + header, e o fato de o login **não**
   devolver tokens no corpo.
3. **Rotas depreciadas** `close/`, `mark-as-paid/`, `reopen/` — ainda em uso.
4. **Fórmulas de cálculo** — qualquer alteração muda valores pagos. Corrigir H8
   (ordenação) e M8 (constraints) não deve tocar a aritmética.
5. **Migrations aplicadas** — nenhuma reescrita.
6. **`populate_db`** — seeder único (ADR 0004), usado pelo fluxo e2e.
7. **Isolamento de tenant** — travado por testes; não relaxar.

## 6. Verificação da auditoria anterior (`.cartographer/`)

Confirmei item a item os P0 da auditoria prévia no código de hoje:

| Achado anterior | Estado hoje |
|---|---|
| fix-1 / S6 — `/receipt/` sem auth | ✅ **corrigido** — `ReceiptDownloadAPIView`, `IsAuthenticated`, escopo de tenant, 404 |
| fix-3 / S7 — RCE via template no banco | ✅ **corrigido** — `render_safe` por regex |
| fix-4 / S8, S9 — `env_bool`, `ALLOWED_HOSTS="*"` | ✅ **corrigido** |
| S1 — oráculo de enumeração `check-email` | ✅ **removido**, com teste de regressão |
| S2 — JWT ecoado no corpo | ✅ **corrigido** |
| S4 — token de reset em claro | ✅ **corrigido** — hash no banco + Fernet no transporte (ADR 0007) |
| S5 — sem rate limit em auth | ✅ **corrigido** — 4 escopos de throttle |
| S10 — validadores de senha ignorados no registro | ✅ **corrigido** — `validate_password` em `register_company` |
| S11 — `AUTH_COOKIE_SECURE` default `False` | ✅ **corrigido** — default `True` |
| B5 — `DELETE /payrolls/` em qualquer status | ✅ **corrigido** — 409 fora de `DRAFT` |
| D12 — views de transição duplicadas | ⚠️ **parcial** — endpoint unificado criado, antigos ainda ativos |
| S3 — CSRF com auth por cookie | ❌ **aberto** → M1 |
| B6 — `SUPER_ADMIN` cria provider → 500 | ⚠️ **reclassificado** — medido `403`; é código morto, não 500 → M4 |
| B7 — `math_template_list()` escreve num GET | ❌ **aberto**, confirmado 0→1 → H6 |
| D3 — `_format_currency` triplicado | ❌ **aberto** → M6 |
| D14 — imports locais em métodos de view | ❌ **aberto**, 34 ocorrências → M5 |

Dos 11 achados de segurança P0/HIGH anteriores, **10 foram efetivamente
corrigidos**. O backlog remanescente é de arquitetura, performance e teste — não
de segurança crítica. Isso reforça a conclusão de §0.
