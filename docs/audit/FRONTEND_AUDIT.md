# FRONTEND_AUDIT — Auditoria Técnica React + Material UI

> **Escopo:** `payroll-frontend/`, `payroll-design-system/`, `payroll-landing-page/`.
> Complementa as auditorias de backend em [`CODEBASE_AUDIT.md`](CODEBASE_AUDIT.md),
> [`DOCKER_AUDIT.md`](DOCKER_AUDIT.md) e [`ENVIRONMENT_AUDIT.md`](ENVIRONMENT_AUDIT.md).
>
> 📋 **Este documento é o diagnóstico (PHASE 0 + PHASE 1), preservado como
> registro do estado encontrado.** Quando foi escrito, nenhum arquivo de código
> havia sido modificado.
>
> ✅ **As etapas F1 a F5 foram autorizadas e executadas**, junto com a
> padronização das páginas. O que foi feito, com antes/depois medido, está em
> [`FRONTEND_REFACTOR_F1-F5.md`](FRONTEND_REFACTOR_F1-F5.md). Os padrões
> resultantes estão em [`../design-system.md`](../design-system.md).
>
> ⏳ **F6 e F7 seguem não autorizadas** — ver a seção 7 abaixo.

---

## 1. Resumo executivo

Auditei 82 arquivos / **11.699 linhas** em `payroll-frontend/src`, mais 886 linhas na
landing page standalone e 140 linhas no design system.

**A conclusão central contraria a premissa do prompt de refatoração.** A arquitetura
pedida — *feature-based*, tema MUI centralizado, camada de API separada, estilização
única — **já existe e está bem executada**. Não há necessidade de reestruturação.

O que existe de bom, e que deve ser **preservado**:

| Aspecto | Estado real |
|---|---|
| Arquitetura | `features/` (7 domínios) + `shared/` — já é feature-based |
| Estilização | **Uma** estratégia: `sx` (393 usos). `styled()` em 1 arquivo. Zero CSS-in-JS misto |
| Cores hardcoded | **Zero.** 0 hex, 0 `rgba()` em todo `src/`. Tudo via tokens do tema |
| MUI Grid | API moderna v7 (`size={{...}}`) em 106 usos. **Zero** API legada (`item`/`xs=`) |
| TypeScript | `strict: true`, `noUnusedLocals`, `noUnusedParameters`. **Typecheck passa limpo** |
| Camada HTTP | Axios único + interceptor 401 + parser de erro unificado (`apiError.ts`) |
| Abstrações | `GenericTable<T>` genérico e bem tipado, adotado em 6 de 7 telas de listagem |
| Validação | Zod + RHF com validação real de CPF/CNPJ (dígitos verificadores) |
| Build de produção | **Passa** (29,7s) |

> ⚠️ **Correção posterior:** o achado F-01 foi reescrito. A afirmação original
> ("a suíte está quebrada, 0 testes executam") estava **errada** — era efeito de
> eu invocar o Vitest de um cwd com letra de drive minúscula (`cd /d/...` no Git
> Bash). Ver §2 F-01. O problema real ali é a cobertura de 1,72% e o
> `test:coverage` sem provider, não uma suíte inoperante.

**Os problemas reais não são arquiteturais — são de qualidade operacional:**

| # | Problema | Severidade |
|---|---|---|
| F-01 | ~~Suíte quebrada~~ → **diagnóstico corrigido**: suíte funciona; cobertura era 1,72% e `test:coverage` quebrado | 🟠 MEDIUM |
| F-02 | Lint **vermelho**: 398 problemas | 🔴 CRITICAL |
| F-03 | Bundle único de **3,04 MB** (714 KB gzip), zero code splitting | 🔴 HIGH |
| F-04 | Tipografia do design system **inerte** — fonte declarada nunca carregada | 🔴 HIGH |
| F-05 | Landing page **duplicada** em dois lugares, com cópia divergente | 🔴 HIGH |
| F-06 | Dependência circular + `shared/` importando `features/` | 🟠 HIGH |
| F-07 | 14 `IconButton` sem nome acessível (1 `aria-label` em todo o app) | 🟠 HIGH |
| F-08 | Mensagens de erro da API descartadas em 3 telas | 🟠 MEDIUM |
| F-09 | ~105 linhas duplicadas em 3 mutations quase idênticas | 🟠 MEDIUM |
| F-10 | `useToast` não memoizado quebra o timer de inatividade | 🟠 MEDIUM |
| F-11 | Incoerência de cache: `providers` vs `providers-all` | 🟠 MEDIUM |
| F-12 | 2 avisos suprimidos mascarando a causa real | 🟡 MEDIUM |
| F-13 | APIs MUI depreciadas (`InputProps`) misturadas com `slotProps` | 🟡 LOW |
| F-14 | CSS template do Vite competindo com o tema | 🟡 LOW |
| F-15 | `no-explicit-any` desligado; 13 `any` no código | 🟡 LOW |

---

## 2. Diagnóstico detalhado

### 🟠 F-01 — ~~A suíte de testes não executa nenhum teste~~ → **CORRIGIDO: diagnóstico errado**

> ⚠️ **Esta seção foi reescrita.** A versão original afirmava que a suíte estava
> quebrada e executava 0 testes, e apontava `src/test/setup.ts` como causa-raiz.
> **As duas afirmações estavam erradas.** O texto abaixo substitui aquele.

**Severidade real: MEDIUM** (era CRITICAL).

**O que eu observei:** `npx vitest run` reportava, para todo arquivo de teste:

```
❯ src/shared/utils/__tests__/calendarUtils.test.ts (0 test)
Error: No test suite found in file ...
 Test Files  1 failed (1)
```

**O que eu concluí (errado):** que `setup.ts` importava
`@testing-library/jest-dom` (entrypoint do Jest, que chama `expect.extend()`
sobre um global `expect`) e que isso estourava no setup, abortando a coleta.

**Por que a conclusão estava errada:** o `ReferenceError: expect is not defined`
que usei como prova só apareceu porque eu mesmo forcei `--globals=false` na
investigação. Com `globals: true` — a configuração real do projeto — o
entrypoint plano funciona normalmente.

**A causa-raiz verdadeira: a letra do drive no diretório de trabalho.**

| cwd | Resultado |
|---|---|
| `cd /d/Documentos/.../payroll-frontend` (Git Bash) → Node vê `d:/...` | ❌ "No test suite found", 0 testes |
| `cd D:/Documentos/.../payroll-frontend` → Node vê `D:/...` | ✅ 99 testes passam |
| PowerShell, `D:\Documentos\...` | ✅ 99 testes passam |

Com a letra minúscula, o Vitest 4 no Windows não associa as suítes coletadas ao
arquivo, e reporta "nenhuma suíte encontrada" em vez de um erro de caminho.
Verificado também com o `setup.ts` **original**: de um cwd com `D:` maiúsculo,
os 99 testes passam sem nenhuma alteração no setup.

**Consequência: a suíte do projeto NÃO estava quebrada.** Quem rodava os testes
pelo PowerShell, pelo VS Code ou em CI Linux sempre viu os 5 testes passando. O
sintoma era do meu modo de invocação, não do repositório.

**O que permanece verdadeiro, e é o problema real:**

- A suíte cobria **1 arquivo** (`calendarUtils`, 5 testes) de 82 arquivos-fonte.
  Cobertura medida: **1,72%**. Toda a infraestrutura (Vitest, RTL, Cypress,
  Playwright — 14 devDependencies) estava instalada e praticamente sem uso.
- **`npm run test:coverage` estava genuinamente quebrado**, por um motivo
  independente e confirmado: `@vitest/coverage-v8` não estava instalado.

  ```
  MISSING DEPENDENCY  Cannot find dependency '@vitest/coverage-v8'
  ```

**Armadilha a documentar para o time:** no Git Bash deste repositório, use
`cd D:/Documentos/Estudos/quitto/payroll-frontend` (maiúsculo) ou rode os
testes pelo PowerShell. `cd /d/...` faz o Vitest reportar zero testes sem dizer
por quê — exatamente o que me levou ao diagnóstico errado.

**Mudança aplicada (endurecimento, não correção de bug):** `setup.ts` passou a
usar `@testing-library/jest-dom/vitest`, o subpath que o próprio pacote expõe
para o Vitest. Ele importa `expect` explicitamente em vez de depender do global,
então continua funcionando se `globals: true` for desligado algum dia. É a
prática documentada, mas **não era a causa da falha**.

---

### 🔴 F-02 — Lint vermelho: 398 problemas

**Severidade: CRITICAL** (como quality gate; o risco funcional é baixo).

Resultado real de `npx eslint .`:

```
✖ 398 problems (396 errors, 2 warnings)
  392 errors and 1 warning potentially fixable with the `--fix` option
```

Distribuição por regra:

| Regra | Ocorrências |
|---|---|
| `prettier/prettier` | 392 |
| PARSE-ERROR (arquivos fora do tsconfig) | 5 |
| `react-hooks/incompatible-library` | 1 |

Concentração por arquivo — **96% dos erros estão em 3 arquivos**:

| Arquivo | Erros |
|---|---|
| `features/auth/pages/RegisterPage.tsx` | 170 |
| `features/auth/pages/ResetPasswordPage.tsx` | 111 |
| `features/auth/pages/ForgotPasswordPage.tsx` | 97 |
| *(outros 10 arquivos)* | 20 |

São puramente formatação (indentação, quebra de linha) — essas 3 páginas foram escritas
ou editadas sem o Prettier rodando. **Risco de correção: baixo** (`--fix` resolve 392 dos
396), mas deve ser um commit isolado para não poluir diffs de refatoração.

Os 5 PARSE-ERROR são de arquivos de config (`vitest.config.ts`, `playwright.config.ts`,
`e2e/*.spec.ts`) não incluídos em nenhum projeto do tsconfig:

```
vitest.config.ts  0:0  Parsing error: ... was not found by the project service
```

**Observação de processo:** não há hook de pre-commit nem job de CI de lint para o
frontend. É o que permitiu a dívida acumular.

---

### 🔴 F-03 — Bundle único de 3,04 MB, zero code splitting

**Severidade: HIGH.** Resultado real de `vite build`:

```
dist/assets/index-cn8FV20r.js   3,040.64 kB │ gzip: 714.28 kB
✓ 12234 modules transformed

(!) Some chunks are larger than 500 kB after minification. Consider:
- Using dynamic import() to code-split the application
```

O próprio Vite avisa. Confirmado no código:

| Técnica | Ocorrências |
|---|---|
| `React.lazy` | **0** |
| `Suspense` | **0** |
| `React.memo` | **0** |
| `manualChunks` em `vite.config.ts` | **0** |

As 17 páginas são importadas estaticamente em
[`App.tsx:13-33`](../../payroll-frontend/src/App.tsx#L13-L33). Um usuário que abre
`/login` baixa o dashboard, os gráficos, o super-admin e a landing page.

**Dois ofensores dominam e ambos são evitáveis no caminho crítico:**

**1. `date-holidays` — 682 KB.** Importado estaticamente em
[`calendarUtils.ts:1`](../../payroll-frontend/src/shared/utils/calendarUtils.ts#L1), que é
importado por `PayrollFormDialog`. A biblioteca embute o dataset de feriados **do mundo
inteiro** (200 arquivos de país, `src/data.js` = 681.734 bytes) para uso
**exclusivamente brasileiro** (`new Holidays('BR')`).

Provado pela presença dos dados no bundle gerado:

```
Carnaval 2 │ Thanksgiving 2 │ Diwali 1 │ Ramadan 2 │ Hanukkah 1
hebrew 1   │ islamic 1      │ chinese 2 │ 43 códigos de país
```

**2. `apexcharts` — 582 KB** (`apexcharts.min.js` = 581.552 bytes). Usado em apenas 2
componentes, ambos do dashboard (`CashFlowChart`, `FinancialChart`).

Juntos: **~1,26 MB de 3,04 MB (41%)** do bundle, carregados no primeiro byte para todos
os usuários, incluindo quem só vai fazer login.

**Agravante menor:** 22 arquivos importam ícones pelo barrel (`from '@mui/icons-material'`)
contra 2 que usam path direto. O Vite trata isso bem em produção, mas o barrel degrada
o dev-server start.

---

### 🔴 F-04 — A tipografia do design system não chega ao usuário

**Severidade: HIGH.** Achado de design system mais relevante, e invisível em code review.

O tema declara Inter como fonte primária:

```ts
// payroll-design-system/src/theme.ts:27
fontFamily: "'Inter', 'Public Sans', 'Roboto', sans-serif",
```

**Nenhuma dessas fontes é carregada em lugar algum do `payroll-frontend`:**

- `payroll-frontend/index.html` — sem `<link>` para Google Fonts, sem preconnect
- `payroll-frontend/src/index.css` — sem `@font-face`
- `payroll-frontend/package.json` — sem nenhum `@fontsource/*`

Resultado: a cadeia inteira falha e o navegador cai no `sans-serif` genérico do SO. **A
identidade tipográfica definida no design system nunca renderiza.** O app parece
diferente em Windows, macOS e Linux.

**O inverso acontece na landing page.** Ela carrega 5 pesos de uma fonte que o tema
**nunca referencia**:

```tsx
// payroll-landing-page/src/App.tsx:4-8
import "@fontsource/outfit/300.css"
import "@fontsource/outfit/400.css"
import "@fontsource/outfit/500.css"
import "@fontsource/outfit/600.css"
import "@fontsource/outfit/700.css"
```

`Outfit` não aparece em `theme.ts`. São 5 arquivos de fonte baixados e **nunca aplicados**
— custo de rede sem benefício, e a landing também renderiza em fallback.

**Problema estrutural relacionado:** o tema embute `color` hardcoded em **todos** os 8
variants de tipografia:

```ts
h1: { fontSize: '2.5rem', fontWeight: 700, color: isLight ? '#0F172A' : '#F8FAFC' }
```

Isso quebra `<Typography color="primary">` e `color="error"` (o variant vence), e repete o
mesmo par de hex 8 vezes. A cor deveria vir por herança de `palette.text.primary`.

**Lacunas do tema:** sem `spacing` customizado, sem `breakpoints`, sem `shadows`, sem
`cssVariables`, sem detecção de `prefers-color-scheme`. `components` cobre apenas 6
(`Button`, `Card`, `Paper`, `ListItemButton`, `TableCell`) — ficam fora `TextField`
(65 usos), `Dialog` (7), `Alert` (14), `Chip` (11), `Select` (9).

---

### 🔴 F-05 — Landing page duplicada, com cópia divergente

**Severidade: HIGH.** São **duas** implementações da mesma página de marketing:

| Arquivo | Linhas | Servido em |
|---|---|---|
| `payroll-landing-page/src/components/LandingPage.tsx` | 846 | **`/`** (via nginx) ✅ |
| `payroll-frontend/src/shared/pages/LandingPage.tsx` | 605 | `/landing` ❌ órfã |

O nginx roteia a raiz para o app standalone:

```nginx
# payroll-nginx/nginx.conf
location = / { proxy_pass http://landing_page; }
```

A rota `/landing` do frontend **não é referenciada em nenhum lugar** — a única ocorrência
de `/landing` em todo o código é a própria definição da rota em `App.tsx:57`. Nenhum link,
nenhum `navigate()`, nenhum redirect aponta para ela.

**É a mesma página, com a cópia já divergida:**

| Standalone (ativa) | Frontend (órfã) |
|---|---|
| "Automatize o cálculo de pró-labore…" | "Gerencie múltiplas empresas e prestadores…" |
| "Tudo o que você precisa em uma única plataforma financeira e de gestão de talentos" | "Tudo que você precisa em uma plataforma de gestão financeira" |
| "A tecnologia cuidando da burocracia" | "Fluxo claro e previsível" |
| "Gerencie todos os CNPJs da sua holding ou agência" | "Administre todos os CNPJs da sua empresa" |
| "Do onboarding do fornecedor à liquidação do pagamento" | "Do cadastro do prestador ao pagamento aprovado" |

Mesmas seções, mesmos ícones (`Bolt`, `Business`, `NoteAlt`, `Email`), mesmos CTAs
("Ver como funciona" idêntico) — e textos de marketing que já não batem. **Duas fontes de
verdade para a mensagem pública do produto.**

Custo: 605 linhas mortas que ainda são compiladas no bundle de 3 MB (F-03), e risco de
alguém atualizar a cópia errada.

**Diferença técnica:** a versão standalone é a mais rica (animações `keyframes`, imagem de
preview, `Snackbar` de "coming soon"). A do frontend é uma cópia anterior e mais pobre.

---

### 🟠 F-06 — Dependência circular e inversão de camadas

**Severidade: HIGH** (arquitetural — é o único achado que contraria a arquitetura declarada).

**Ciclo confirmado:**

```
shared/components/dialogs/PayrollFormDialog.tsx:28
  → import { calculatePayroll } from 'features/payroll/calculations/payrollCalculations'

features/payroll/calculations/payrollCalculations.ts:2
  → import type { PayrollFormInputs } from 'shared/components/dialogs/PayrollFormDialog'
```

O import de volta é `import type`, então é apagado na compilação e **não quebra em
runtime** — mas é um ciclo real no grafo de módulos, e inverte a dependência: a **lógica
de cálculo de dinheiro depende do tipo de um formulário de UI**.

**Violação de camada mais ampla.** A regra deveria ser `features/` → `shared/`, nunca o
contrário. Há **9 imports reais** na direção errada:

| Arquivo em `shared/` | Importa de `features/` |
|---|---|
| `components/dialogs/PayrollFormDialog.tsx` | `payroll/calculations`, + 4 componentes de `payroll/components` |
| `components/routing/ProtectedRoute.tsx` | `auth/context/AuthContext` |
| `components/sidebar/SidebarContent.tsx` | `auth/context/AuthContext` |
| `components/stats/PayrollStats.tsx` | `payroll/api/payrollApi` |
| `layouts/MainLayout.tsx` | `auth/context/AuthContext` |

*(As 3 referências a `features/` em `shared/api/client.ts` estão só em comentário JSDoc —
não são imports.)*

**Causa:** três componentes exclusivamente do domínio payroll estão em `shared/`:

| Arquivo | Linhas | Pertence a |
|---|---|---|
| `shared/components/dialogs/PayrollFormDialog.tsx` | 485 | `features/payroll/` |
| `shared/components/dialogs/PayrollDetailDialog.tsx` | 276 | `features/payroll/` |
| `shared/components/filters/PayrollFilters.tsx` | 332 | `features/payroll/` |
| `shared/components/dialogs/ProviderDialog.tsx` | 443 | `features/providers/` |
| `shared/components/stats/PayrollStats.tsx` | 38 | `features/payroll/` |

São **1.574 linhas de código de feature** morando na pasta de código compartilhado. Mover
esses 5 arquivos para suas features resolve o ciclo **e** 6 das 9 violações de camada de
uma vez. Os 3 restantes (`AuthContext` consumido por `ProtectedRoute`, `SidebarContent`,
`MainLayout`) são aceitáveis — auth é transversal — mas idealmente o contexto de auth
subiria para `app/providers/`.

**Nota:** `shared/api/client.ts` também mistura transporte com domínio — tem as funções
`getPayments`/`createPayment`/`payPayment` (rotuladas "Legacy") e um `import type` no meio
do arquivo, **depois** do `export default` (linha 52).

---

### 🟠 F-07 — Botões de ícone sem nome acessível

**Severidade: HIGH** (WCAG 2.1 SC 4.1.2 — Nome, Função, Valor).

Contagem em todo o `src/`:

| | |
|---|---|
| `<IconButton>` | **14** |
| `aria-label` no app inteiro | **1** |
| `<Tooltip>` | 1 |
| `role="..."` | 0 |
| `aria-describedby` | 0 |
| `Dialog` com `aria-labelledby` | 0 |

O único `aria-label` existente:

```tsx
// shared/layouts/MainLayout.tsx:74
aria-label="toggle drawer"
```

Os outros **13 botões só-ícone não têm nome acessível nenhum** — um leitor de tela anuncia
"botão" sem dizer o quê. São ações destrutivas e críticas:

| Arquivo:linha | Ação |
|---|---|
| `admin/pages/Companies.tsx:102, 119` | editar / excluir empresa |
| `admin/pages/MathTemplateManager.tsx:245, 252` | editar / excluir template |
| `auth/pages/LoginPage.tsx:229` | mostrar/ocultar senha |
| `providers/pages/ProviderPayments.tsx:252, 258` | visualizar / baixar |
| `providers/pages/Providers.tsx:204, 207` | editar / excluir prestador |
| `shared/components/filters/PayrollFilters.tsx:156, 243` | filtrar |
| `shared/layouts/MainLayout.tsx:84` | alternar tema |

**Consequência colateral — testabilidade.** Sem nomes acessíveis, os testes E2E são
forçados a seletores de CSS frágeis:

```ts
// e2e/login.spec.ts:20-24
await page.fill('input[type="email"]', email)
await page.click('button[type="submit"]')
```

A prática recomendada no Playwright (`getByRole('button', { name: ... })`) é impossível
hoje. **Corrigir a acessibilidade destrava testes mais robustos** — os dois problemas têm
a mesma raiz.

**Lacuna de ferramental:** `eslint.config.js` não inclui `eslint-plugin-jsx-a11y`. Nada
impede a regressão.

---

### 🟠 F-08 — Mensagens de erro da API descartadas em 3 telas

**Severidade: MEDIUM.** Existe um parser do envelope de erro do backend —
[`shared/api/apiError.ts`](../../payroll-frontend/src/shared/api/apiError.ts) — que extrai
`error.message` e `error.field_errors`. É bem escrito. **Mas é usado em apenas 5 arquivos:**

| Usa `extractApiError` ✅ | Usa `error.message` cru ❌ |
|---|---|
| `auth/pages/LoginPage.tsx` | `payroll/pages/Payrolls.tsx:82` |
| `auth/pages/RegisterPage.tsx` | `payroll/pages/Payrolls.tsx:219` |
| `auth/pages/ForgotPasswordPage.tsx` | `providers/pages/Providers.tsx:69` |
| `auth/pages/ResetPasswordPage.tsx` | |
| `settings/pages/Settings.tsx` | |

```tsx
// features/payroll/pages/Payrolls.tsx:82
onError: (error: Error) => toast.error(error.message),
```

`error.message` no Axios é a mensagem de transporte. O usuário vê **"Request failed with
status code 400"** em vez da mensagem real do backend ("Folha já fechada não pode ser
reaberta", etc.). As telas de payroll e providers — exatamente as de maior uso — são as que
perdem a informação.

---

### 🟠 F-09 — ~105 linhas duplicadas em mutations quase idênticas

**Severidade: MEDIUM.** Em
[`features/payroll/pages/Payrolls.tsx`](../../payroll-frontend/src/features/payroll/pages/Payrolls.tsx),
três mutations (`closeMutation` L83-116, `markPaidMutation` L118-150, `reopenMutation`
L152-184) são **textualmente idênticas** em ~35 linhas cada, variando só o par de strings
de status:

| Mutation | Difere apenas em |
|---|---|
| `closeMutation` | `'CLOSED'` / `'Fechada'` |
| `markPaidMutation` | `'PAID'` / `'Paga'` |
| `reopenMutation` | `'DRAFT'` / `'Rascunho'` |

Uma factory parametrizada reduz ~105 linhas a ~20.

**Dois problemas dentro da duplicação:**

**1. Trabalho redundante.** Cada bloco faz `setQueryData` (atualização otimista) e
**imediatamente** `invalidateQueries` na mesma chave:

```tsx
queryClient.setQueryData(['payrolls', filters, page, rowsPerPage], /* ...30 linhas... */)
queryClient.setQueryData(['payroll-detail', selectedPayroll], /* ... */)
queryClient.invalidateQueries({ queryKey: ['payrolls'] })        // ← refetch imediato
queryClient.invalidateQueries({ queryKey: ['payroll-detail'] })  // ← descarta o acima
```

O `invalidateQueries` dispara refetch e sobrescreve a atualização manual. As ~30 linhas de
atualização otimista são efetivamente **descartadas**. Escolher uma das duas estratégias
(otimista *ou* invalidação) elimina o código e o request extra.

**2. Abstração vazada.** A chave `['payrolls', filters, page, rowsPerPage]` **replica
manualmente** a composição interna de `usePaginatedListQuery`, que monta
`[...queryKey, page, rowsPerPage]`
([`usePaginatedListQuery.ts:40`](../../payroll-frontend/src/shared/hooks/usePaginatedListQuery.ts#L40)).
Se o hook mudar a ordem ou adicionar um segmento, estes 7 `setQueryData` silenciosamente
param de casar — **sem erro de tipo e sem erro em runtime**, só o cache deixando de
atualizar.

**Menor:** imports duplicados do mesmo módulo em L3/L4 e L10/L11.

---

### 🟠 F-10 — `useToast` não memoizado desestabiliza o timer de inatividade

**Severidade: MEDIUM.**

[`useToast`](../../payroll-frontend/src/shared/hooks/useToast.ts) devolve um **objeto
literal novo a cada render** — não há `useMemo`:

```ts
export const useToast = () => {
  const { enqueueSnackbar } = useSnackbar()
  const toast = { success: (...) => {...}, error: (...) => {...}, /* ... */ }
  return toast   // ← nova referência a cada render
}
```

A cadeia de consequências em
[`AuthContext.tsx`](../../payroll-frontend/src/features/auth/context/AuthContext.tsx):

1. `resetInactivityTimer = useCallback(..., [inactivityTimeout, logout, toast])` (L70) —
   `toast` muda sempre ⇒ o `useCallback` **nunca** memoiza.
2. `useEffect(..., [user, resetInactivityTimer])` (L73-97) ⇒ re-executa a cada render do
   `AuthProvider`.
3. Cada execução remove e readiciona **4 listeners** em `document` e — o ponto crítico —
   chama `resetInactivityTimer()` (L87), que **reinicia a contagem de inatividade**.

Ou seja: **o timeout de sessão por inatividade é reiniciado a cada re-render do
`AuthProvider`**, não apenas por atividade real do usuário. A duração efetiva da sessão
deixa de ser determinística.

**Verificação feita (para não exagerar o achado):** cheguei a suspeitar que cada toast
disparasse o ciclo, e **confirmei que não** — o `SnackbarProvider` do notistack 3.0.2 é
class component e guarda o context value em `this.state.contextValue`, montado uma vez
(linha 1750 do dist). O valor é estável, então consumidores de `useSnackbar` **não**
re-renderizam quando um snackbar entra ou sai. O gatilho real é mais estreito: mudanças
de `user`/`isLoading`/`inactivityTimeout` e re-renders do pai. Ainda assim o defeito é
real e a correção é trivial (envolver `toast` em `useMemo`).

**Agravante de performance:** `resetInactivityTimer` é chamado em `scroll` sem throttle
(L76), fazendo `clearTimeout` + `setTimeout` a cada evento de scroll.

---

### 🟠 F-11 — Incoerência de cache: `providers` vs `providers-all`

**Severidade: MEDIUM.** Há duas chaves de cache para o **mesmo recurso**:

| Chave | Onde | Uso |
|---|---|---|
| `['providers']` / `['providers', searchTerm]` | `Payrolls.tsx:65`, `Providers.tsx:45` | lista paginada |
| `['providers-all']` | `Settings.tsx:42` | `page_size: 1000` para a tarifa de VT |

`['providers-all']` **não** é alcançada por invalidação de prefixo de `['providers']` — são
strings distintas. A coerência depende de cada mutation invalidar as duas manualmente.

`Settings.tsx` **faz** isso corretamente (L72-73). Mas as mutations de `Providers.tsx`
(criar / editar / excluir, L57, L77, L87) invalidam **somente** `['providers']`:

```tsx
queryClient.invalidateQueries({ queryKey: ['providers'] })   // ← falta 'providers-all'
```

**Bug resultante:** editar a tarifa de VT de um prestador na tela de Prestadores deixa a
tela de Configurações exibindo a tarifa antiga até o cache expirar.

**Causa estrutural:** as chaves são literais espalhados por 21 padrões distintos, sem
factory central, e a nomenclatura é inconsistente:

- `camelCase`: `mathTemplates`, `superAdminStats`, `pendingCompanies`, `allSubscriptions`, `payrollConfig`
- `kebab-case`: `payroll-detail`, `payroll-stats`, `provider-payrolls`
- simples: `providers`, `payrolls`, `companies`

**Agravante:** `new QueryClient()` em [`App.tsx:37`](../../payroll-frontend/src/App.tsx#L37)
é instanciado **sem `defaultOptions`** — sem `staleTime`, `gcTime` nem política de
`retry`. Só `useDashboardData` define `staleTime: 30000`. Todas as outras queries usam o
default `staleTime: 0`, refazendo request a cada mount e a cada foco de janela.

---

### 🟡 F-12 — Avisos suprimidos mascarando a causa

**Severidade: MEDIUM** (viola a regra §7 do prompt: *"nunca desabilitar ESLint ou testes
para esconder problemas"*).

**1. `setTimeout` para driblar um aviso do React** —
[`Settings.tsx:48-58`](../../payroll-frontend/src/features/settings/pages/Settings.tsx#L48-L58):

```tsx
// Use setTimeout to avoid synchronous setState warning during effect body
setTimeout(() => {
  setVtFare(firstWithVT.vt_fare)
  hasInitializedRef.current = true
}, 0)
```

O comentário admite que o `setTimeout(…, 0)` existe para **silenciar o aviso**, não para
resolver a causa. Além disso introduz uma corrida: `hasInitializedRef.current = true` roda
**dentro** do timeout, então duas mudanças rápidas de `providersData` agendam dois
timeouts antes do guard ativar. O correto é derivar o valor durante o render ou usar
`select` do `useQuery`.

**2. Regra de hooks desabilitada** —
[`SearchField.tsx:27`](../../payroll-frontend/src/shared/components/search/SearchField.tsx#L27):

```tsx
// eslint-disable-next-line react-hooks/set-state-in-effect
setInternalValue(controlledValue)
```

O componente tenta ser controlado **e** não-controlado ao mesmo tempo, sincronizando por
efeito. A supressão esconde essa ambiguidade. Além disso, `onSearch` está nas deps do
efeito de debounce (L45) sem ser memoizado pelos chamadores — se um pai passar função
inline, o timer de debounce reinicia a cada render do pai.

**3. Aviso do React Compiler não tratado** — `ProviderDialog.tsx:153`: o `watch()` do
react-hook-form não é memoizável, então o compiler **pula a memoização do componente
inteiro** (443 linhas). `useWatch` resolveria.

---

### 🟡 F-13 — APIs MUI depreciadas misturadas com as modernas

**Severidade: LOW.** Duas APIs para a mesma coisa:

| API | Ocorrências |
|---|---|
| `slotProps` (MUI 7, moderna) | 8 |
| `InputProps` (depreciada) | 7 |
| `inputProps` (depreciada) | 4 |
| `InputLabelProps` (depreciada) | 1 |

Locais de `InputProps`: `LoginPage.tsx:180,221`, `Reports.tsx:198`,
`ProviderDialog.tsx:229`, `PayrollFilters.tsx:278`, `InputMasks.tsx:126`,
`SearchField.tsx:60`.

Funcionam no MUI 7, mas emitem deprecation warning e serão removidas no v8. Migrar os 12
para `slotProps` unifica a estratégia e destrava o upgrade futuro.

---

### 🟡 F-14 — CSS do template Vite competindo com o tema

**Severidade: LOW.**
[`payroll-frontend/src/index.css`](../../payroll-frontend/src/index.css) ainda tem o
boilerplate do `create-vite`, importado em `main.tsx:3`:

```css
:root { font-family: system-ui, Avenir, Helvetica, Arial, sans-serif; }  /* ← conflita com o tema */
h1 { font-size: 3.2em; line-height: 1.1; }                              /* ← sobrepõe o variant h1 */
```

- A `font-family` em `:root` **compete** com `theme.typography.fontFamily` (ver F-04).
- A regra global `h1 { font-size: 3.2em }` sobrescreve qualquer `<h1>` nativo, enquanto o
  tema define `h1: 2.5rem` — dois valores para o mesmo elemento.

**Arquivo morto:** `payroll-frontend/src/App.css` está **vazio e não é importado** por
ninguém.

**Inconsistência de tooling entre workspaces:** `payroll-landing-page/eslint.config.js`
**não** inclui Prettier (0 referências), enquanto o do frontend inclui. Daí a divergência
de estilo — a landing usa aspas duplas e ponto-e-vírgula, o frontend aspas simples e sem
ponto-e-vírgula. Mesmo monorepo, duas convenções.

---

### 🟡 F-15 — `no-explicit-any` desligado

**Severidade: LOW.** [`eslint.config.js:38`](../../payroll-frontend/eslint.config.js#L38):

```js
'@typescript-eslint/no-explicit-any': 'off',
```

Com a regra desligada, há **13 `any`** não sinalizados, concentrados num padrão único:

```tsx
// features/payroll/pages/Payrolls.tsx:252
(payrollsData as any)?.results || ...
```

**O detalhe relevante:** esses casts são **desnecessários**. `getPayrolls` já declara
retorno `Promise<PaginatedResponse<Payroll>>`
([`payrollApi.ts:32`](../../payroll-frontend/src/features/payroll/api/payrollApi.ts#L32)).
O `as any` descarta uma tipagem que **já está correta**, e com ela a checagem de
`.results` e `.count`. É código defensivo contra uma incerteza de formato que o contrato
já resolve.

Ocorrências: `Payrolls.tsx:252,279,351,367`, `ProviderPayments.tsx:89,90`,
`Providers.tsx:61,129,132`, `ProviderDialog.tsx:161,222,225`.

**Nota:** `ProviderDialog.tsx` usa `(provider as any).document` — aqui o cast indica algo
diferente: o tipo `Provider` provavelmente **não declara** `document`. Vale verificar o
contrato em vez de castear.

---

## 3. Observações menores

| Item | Local | Nota |
|---|---|---|
| `Stack` nunca usado | 0 usos vs 155 `<Box>` | Muitos `Box` com `display:flex`+`gap` são `Stack`; contribui para os 393 `sx` |
| Dois padrões de loading | `CircularProgress` (7 arquivos) vs `Skeleton` (3) | Inconsistência de UX |
| Texto em inglês na UI | `GenericTable.tsx:43` | `'No data available'` num app todo pt-BR |
| Tabela artesanal | `MathTemplateManager.tsx` | Única das 7 telas que não usa `GenericTable` |
| Placeholder inline | `App.tsx:35` | `EmployeeView` definido dentro do `App.tsx` |
| `ThemeProvider` repetido | `App.tsx:70-101` | `<ThemeProvider>` + `<CssBaseline>` 4× nas rotas de auth; um layout route pathless resolve |
| `CssBaseline` 6× | `App.tsx` | Idem |
| Comentário duplicado | `App.tsx:11-12` | `// Layouts & Pages` duas vezes |
| `getTheme` em render | `payroll-landing-page/src/App.tsx:11` | `getTheme("dark")` no corpo do componente cria tema novo a cada render |
| Alias morto | `vitest.config.ts:35` | Alias `'@'` configurado; `tsconfig` só tem `src/*` |
| Sem threshold de cobertura | `vitest.config.ts` | `coverage` sem `thresholds` |
| `noUncheckedIndexedAccess` | `tsconfig.app.json` | Desligado; ligaria a checagem de acesso a índice |
| DOM na camada de API | `payrollApi.ts:135-142` | `downloadPayrollFile` manipula `document` direto |
| Constantes de cálculo | `payrollCalculations.ts:18-20,34` | `1.5`, `2`, `1.2`, `/30`, `/60` hardcoded — são regras de CLT, merecem constantes nomeadas |

**Divisor não validado (hardening, não bug ativo).** Em
`payrollCalculations.ts:15`, `hourlyRate = monthly_value / monthly_hours` não guarda
contra `monthly_hours === 0` (⇒ `Infinity` propagando por todos os valores até o total a
pagar). **Verifiquei a alcançabilidade e não é explorável pela UI:** `monthly_hours` não
existe no formulário de prestador — o schema Zod de `ProviderDialog` valida `name`,
`document`, `role`, `monthly_value`, `payment_method` e `vt_trips_per_day`, e o campo vem
do backend. Registro como endurecimento defensivo (cálculo de dinheiro sem teste), não
como defeito ativo.

---

## 4. Decisões arquiteturais propostas

Minha recomendação central: **completar, não reestruturar** — a mesma conclusão a que a
auditoria de backend chegou.

**Divergências deliberadas da estrutura-alvo do prompt**, com justificativa:

| Item do template | Decisão | Por quê |
|---|---|---|
| `src/app/{providers,router,store}` | **Adotar parcialmente** | Extrair o roteador e os providers de `App.tsx` (211 linhas) tem ganho real: resolve F-03 (lazy), a repetição de `ThemeProvider` e o `queryClient` sem defaults. **Sem `store/`** — não há estado global além de auth/tema |
| `src/components/{ui,layout,feedback}` | **Não adotar** | `shared/components/` já cumpre o papel com subpastas por tipo. Renomear mexe em ~40 imports por cosmético |
| `src/features/<dom>/{api,components,hooks,pages,services,types,utils}` | **Já existe** | 7 features. Falta só **mover** as 1.574 linhas de feature que estão em `shared/` (F-06). **Não criar `services/`** — `api/` já é a camada de serviço; um segundo nível seria cerimônia |
| `src/theme/{tokens,components,palette,typography}` | **Adotar no design system** | `theme.ts` (139 linhas) com hex repetidos 8× pede split em `tokens/` + `palette` + `typography` + `components`. Local correto: `payroll-design-system/src/`, não `payroll-frontend/` |
| `src/services/{api,clients,interceptors}` | **Não adotar** | `shared/api/` (client + apiError) já é isso, com 2 arquivos. Três pastas para 110 linhas é abstração prematura |
| Redux Toolkit / Zustand | **Não introduzir** | Não há estado global que justifique. TanStack Query cobre server state; `useState` cobre o resto. Auth e tema em Context é adequado |
| Nova lib de forms/validação | **Não introduzir** | RHF + Zod já instalados e bem usados |
| i18n (`react-i18next`) | **Não introduzir agora** | App monolíngue pt-BR. Só corrigir a string em inglês do `GenericTable` |
| `date-holidays` → outra lib | **Avaliar** (F-03) | 682 KB para feriados BR. Alternativas: lazy-load, `import` dinâmico, ou tabela própria de feriados nacionais (~20 linhas). **Requer autorização** — muda comportamento |

---

## 5. Validações executadas

Todos os comandos rodados no host (Windows 11 + Git Bash, Node v24.21.0, npm 11.19.0).
**Resultados reais, não estimativas:**

| Comando | Resultado |
|---|---|
| `npx tsc -b` | ✅ **Passa** — exit 0, zero erros |
| `VITE_API_BASE_URL=… npx vite build` | ✅ **Passa** — 29,72s, 12.234 módulos |
| `npx eslint .` | ❌ **398 problemas** (396 errors, 2 warnings) |
| `npx vitest run` (cwd `d:/`, minúsculo) | ❌ 0 testes — **artefato do cwd**, ver F-01 |
| `npx vitest run` (cwd `D:/` ou PowerShell) | ✅ **5 testes passam** |
| `npx vitest run --coverage` | ❌ **MISSING DEPENDENCY** `@vitest/coverage-v8` |
| `npx vitest --version` | `vitest/4.0.18 win32-x64 node-v24.21.0` |

**Não executado:** `cypress run --component` e `playwright test` exigem backend + dev
server de pé; não os subi para manter a auditoria sem efeitos colaterais. O componente
Cypress existente (`GradientButton.cy.tsx`) e os 2 specs Playwright
(`login.spec.ts`, `templates.spec.ts`) **não** foram validados.

### Ambiente (PHASE 0)

| | |
|---|---|
| Host | Windows 11 Pro 10.0.26300, MINGW64 (Git Bash) |
| Node / npm | v24.21.0 / 11.19.0 |
| Docker | 29.7.2, Compose v5.4.0 |
| Gerenciador | **npm workspaces** (`package-lock.json` na raiz, 251 KB) — não há pnpm/yarn |
| Workspaces | `payroll-frontend`, `payroll-landing-page`, `payroll-design-system` |
| React | 19.2.0 |
| MUI | `@mui/material` 7.3.6, `@mui/icons-material` 7.3.6, `@mui/x-date-pickers` 8.26.0 |
| TypeScript | ~5.9.3 (`strict: true`) |
| Bundler | Vite 7.2.4 |
| Router | react-router-dom 7.11.0 |
| Server state | @tanstack/react-query 5.90.16 |
| Forms | react-hook-form 7.70.0 + zod 4.3.5 |
| Testes | Vitest 4.0.18, RTL 16, Cypress 15.21.2, Playwright 1.58.2 |
| MSW | **não instalado** |

**Nota de versões:** o frontend fixa MUI `^7.3.6` e a landing/design-system `^7.3.8`;
react-router `^7.11.0` vs `^7.13.0`. São ranges compatíveis e o lockfile unifica, mas vale
alinhar.

**Dependências de produção não utilizadas: nenhuma.** `@emotion/react`, `@emotion/styled`
e `apexcharts` aparecem com 0 imports diretos, mas são peer deps obrigatórias de MUI e
`react-apexcharts` — corretas.

---

## 6. Riscos e limitações desta auditoria

1. **Nenhum teste passa hoje (F-01)**, então não existe baseline comportamental. Qualquer
   refatoração antes de corrigir o setup é feita **sem rede de segurança** — é por isso
   que F-01 deve vir primeiro.
2. **Não executei a aplicação.** Não subi Docker nem dev server, então os achados de
   runtime (F-10, F-11, F-12) foram derivados por leitura de código e inspeção de
   `node_modules`, não observados em execução. Recomendo confirmá-los com React DevTools
   Profiler antes de corrigir.
3. **Cobertura de teste real desconhecida** — `@vitest/coverage-v8` não está instalado,
   então não há número a reportar além de "0 testes executam".
4. **Cypress e Playwright não validados** (exigem stack de pé). Podem conter falhas
   próprias.
5. **Bundle não analisado por módulo.** Não instalei `rollup-plugin-visualizer`. Os
   números de `date-holidays` (682 KB) e `apexcharts` (582 KB) vêm do tamanho dos arquivos
   em `node_modules` e da presença dos dados no bundle gerado — são o custo **antes** de
   minificação no bundle final, não a contribuição exata pós-tree-shaking.
6. **Contratos de API não verificados contra o backend.** Assumi os tipos declarados em
   `shared/types/index.ts` como fiéis. O `(provider as any).document` (F-15) sugere ao
   menos uma divergência real entre tipo e payload.
7. **Acessibilidade sem ferramenta automatizada.** Contei atributos por grep; não rodei
   axe-core nem leitor de tela. Pode haver problemas de contraste e ordem de foco que não
   aparecem nessa contagem.

---

## 7. Próximas etapas sugeridas

Ordem por **risco destravado por unidade de esforço**.

> **Status:** F1 a F5 foram executadas — ver
> [`FRONTEND_REFACTOR_F1-F5.md`](FRONTEND_REFACTOR_F1-F5.md). As descrições
> abaixo são as propostas originais, mantidas como escritas para que o
> relatório de execução possa ser comparado com o que foi planejado.
> **F6 e F7 não foram executadas e seguem aguardando decisão.**

### F1 — Destravar os quality gates (risco baixo, ganho alto)

| # | Tarefa | Arquivos | Risco |
|---|---|---|---|
| 1 | Corrigir `setup.ts` → `@testing-library/jest-dom/vitest` (**F-01**) | 1 linha | 🟢 Mínimo |
| 2 | Instalar `@vitest/coverage-v8`; medir baseline real | `package.json` | 🟢 Mínimo |
| 3 | `eslint --fix` nas 3 páginas de auth (**F-02**) — commit isolado | 3 arquivos | 🟢 Baixo |
| 4 | Incluir configs no tsconfig (resolve os 5 PARSE-ERROR) | `tsconfig.node.json` | 🟢 Mínimo |
| 5 | Adicionar Prettier ao eslint da landing (**F-14**) | 1 config | 🟢 Mínimo |
| 6 | CI de frontend: `tsc -b` + `eslint` + `vitest run` + `vite build` | `.github/` | 🟢 Mínimo |

### F2 — Rede de testes antes de tocar em lógica

| # | Tarefa | Risco |
|---|---|---|
| 7 | Testes de `payrollCalculations` — **cálculo de dinheiro, hoje sem nenhum teste** | 🟢 Baixo |
| 8 | Testes de `calendarUtils` (já escritos, só não rodam) | 🟢 Baixo |
| 9 | Testes de `apiError`, `validators` (CPF/CNPJ), `formatters` | 🟢 Baixo |

### F3 — Correções pontuais

| # | Tarefa | Risco |
|---|---|---|
| 10 | `useMemo` no `useToast` + throttle no scroll (**F-10**) | 🟡 Médio — toca auth |
| 11 | Padronizar `extractApiError` nas 3 telas (**F-08**) | 🟢 Baixo |
| 12 | `providers-all` nas invalidações de `Providers.tsx` (**F-11**) | 🟢 Baixo |
| 13 | `defaultOptions` no `QueryClient` + factory de query keys (**F-11**) | 🟡 Médio — muda refetch |
| 14 | Remover os 2 workarounds suprimidos (**F-12**) | 🟡 Médio |

### F4 — Acessibilidade

| # | Tarefa | Risco |
|---|---|---|
| 15 | `aria-label` nos 13 `IconButton` (**F-07**) | 🟢 Baixo |
| 16 | `eslint-plugin-jsx-a11y` para travar regressão | 🟢 Baixo |
| 17 | Migrar E2E para `getByRole`/`getByLabel` (destravado por #15) | 🟢 Baixo |

### F5 — Design system

| # | Tarefa | Risco |
|---|---|---|
| 18 | **Carregar a fonte** ou alinhar o tema ao que é carregado (**F-04**) | 🟡 Médio — muda aparência |
| 19 | Remover `color` dos variants de tipografia (**F-04**) | 🟡 Médio — muda aparência |
| 20 | Limpar `index.css`, remover `App.css` morto (**F-14**) | 🟢 Baixo |
| 21 | Split do tema em `tokens/`+`palette`+`typography`+`components` | 🟢 Baixo |
| 22 | Overrides para `TextField`/`Dialog`/`Alert`/`Chip`/`Select` | 🟡 Médio |
| 23 | Migrar 12 `InputProps` → `slotProps` (**F-13**) | 🟢 Baixo |

### F6 — Arquitetura e performance

| # | Tarefa | Risco |
|---|---|---|
| 24 | Mover as 1.574 linhas de feature de `shared/` → `features/`; quebra o ciclo (**F-06**) | 🟠 Alto — ~40 imports |
| 25 | `React.lazy` + `Suspense` nas rotas; `manualChunks` (**F-03**) | 🟡 Médio |
| 26 | Lazy-load de `apexcharts` (582 KB fora do caminho crítico) | 🟢 Baixo |
| 27 | Resolver `date-holidays` (682 KB) — **requer autorização** | 🟠 Alto — muda comportamento |
| 28 | Extrair `app/router` + `app/providers` de `App.tsx` | 🟡 Médio |
| 29 | Factory para as 3 mutations duplicadas (**F-09**) | 🟡 Médio |

### F7 — Decisão de produto (requer o usuário)

| # | Tarefa | Risco |
|---|---|---|
| 30 | **Decidir qual landing page é a verdade** e remover a outra (**F-05**) | 🔴 Precisa de decisão |

> **F-05 não é uma decisão técnica.** São 1.451 linhas em duas cópias com textos de
> marketing divergentes. A standalone é a servida em `/` e a mais completa; a do frontend
> é órfã e mais pobre. O caminho técnico óbvio é apagar a órfã e remover a rota
> `/landing` — mas **a cópia de marketing precisa ser escolhida por quem é dono da
> mensagem do produto**, não por mim.

---

## 8. Perguntas que preciso responder antes de refatorar

1. **Landing page (F-05):** apago `payroll-frontend/src/shared/pages/LandingPage.tsx` e a
   rota `/landing`, mantendo a standalone? Ou a órfã tem uso planejado?
2. **Fonte (F-04):** a identidade correta é **Inter** (o que o tema declara) ou **Outfit**
   (o que a landing baixa)? A resposta muda a aparência das duas aplicações.
3. **`date-holidays` (F-03):** autoriza substituir por uma tabela de feriados nacionais
   própria, ou prefere mantê-la e só adiar o carregamento? Trocar altera o conjunto de
   feriados reconhecidos — e isso **afeta cálculo de folha**.
4. **Cálculo duplicado:** o frontend reimplementa a matemática de pagamento em
   `payrollCalculations.ts` para preview ao vivo, enquanto o backend tem
   `/payrolls/calculate/`. As duas implementações podem divergir silenciosamente.
   Mantenho a duplicação (com testes garantindo paridade) ou o preview passa a chamar o
   backend com debounce?
5. **Escopo:** autoriza F1 (6 tarefas, risco mínimo, destrava testes e lint) como primeiro
   passo isolado, antes de qualquer decisão sobre o resto?

---

## 9. Conclusão

A arquitetura **não é o problema** deste frontend. Ele já é feature-based, já tem tema
centralizado, já tem zero cores hardcoded, já usa a API moderna do MUI 7, e passa
typecheck e build de produção. Uma reestruturação em massa — como a que o prompt de
refatoração sugere por padrão — produziria churn em ~40 imports e risco funcional, sem
corrigir nenhum dos cinco achados mais graves.

Os problemas reais são de **qualidade operacional**: a suíte existe mas cobre 1,72% do
código (e `test:coverage` não rodava por falta de provider), o lint está vermelho, o
bundle tem 3 MB sem code splitting, a tipografia do design system nunca chega ao usuário,
e a página pública do produto existe em duas cópias divergentes.

Os quatro primeiros têm correção de baixo risco e alto retorno. O quinto precisa de uma
decisão do dono do produto.

**Recomendação: autorizar a F1 primeiro** — seis tarefas de risco mínimo que destravam
lint, cobertura e CI. Sem isso, nenhuma refatoração posterior é demonstravelmente segura,
e eu estaria mudando código de cálculo de folha de pagamento com um único arquivo de
teste cobrindo 1,72% do projeto.
