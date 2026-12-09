# FRONTEND_REFACTOR — Execução das etapas F1 a F5 + padronização das páginas

> **Autorização:** `Execute até a F05 e padronize as paginas`, referente às
> etapas propostas na seção 7 de [`FRONTEND_AUDIT.md`](FRONTEND_AUDIT.md).
>
> **Fora de escopo, não executado:** F6 (mover código de feature fora de
> `shared/`, code splitting, `date-holidays`/`apexcharts`) e F7 (decisão de qual
> landing page é a fonte da verdade). Ver a seção 6 deste documento.
>
> Padrões resultantes: [`../design-system.md`](../design-system.md).

---

## 1. Resultado em números

| Métrica | Antes | Depois |
| --- | --- | --- |
| Problemas de ESLint (`payroll-frontend`) | 398 | **0** |
| Problemas de ESLint (`payroll-landing-page`) | sem plugin Prettier | **0** |
| Erros de parse do ESLint | 5 | **0** |
| Testes executando | 5 | **115** (7 arquivos) |
| Cobertura (statements) | 1,72% | **10,53%** |
| Cobertura (branches / funcs / lines) | — | 12,61% / 4,60% / 9,48% |
| `as any` no código | 13 | **0** |
| `no-explicit-any` | `off` | **`error`** |
| Props MUI depreciadas (`InputProps` etc.) | 12 | **0** |
| `IconButton` sem nome acessível | 13 de 14 | **0** |
| `Dialog` sem `aria-labelledby` | 6 | **0** |
| Páginas usando casca compartilhada | 0 | **14** |
| Raízes de página distintas | 4 | **1** |
| Pesos diferentes no título de página | 2 | **1** (do tema) |
| Tabelas feitas à mão | 1 | **0** |
| `ThemeProvider` nas rotas de auth | 4 | **1** |
| Linhas em `App.tsx` | 242 | **212** |
| Linhas em `Payrolls.tsx` | 390 | **323** |
| Workflow de CI | não existia | **12 passos** |
| Configurações do Prettier | 2 (divergentes) | **1** (raiz) |

Bundle: **3.043 kB** (gzip 716 kB), praticamente inalterado — code splitting é
F6 e não foi autorizado.

---

## 2. F1 — Quality gates

- `@vitest/coverage-v8` instalado; `npm run test:coverage` deixou de falhar.
- `jsdom` declarado no `package.json` da **raiz**. O npm havia içado `vitest`
  para a raiz e mantido `jsdom` no workspace, e o lockfile fixa essas posições;
  declarar na raiz resolve sem regenerar o lockfile (o que arrastaria versões de
  todos os pacotes).
- Cobertura passou a medir `src/**/*.{ts,tsx}` — antes só os arquivos tocados
  por testes entravam na conta, o que inflava o número.
- Thresholds adicionados (`statements: 10`, `branches: 12`, `functions: 4`,
  `lines: 9`): logo abaixo do medido, para subir a cada tarefa e nunca descer.
- `tsconfig.node.json` passou a incluir `vitest.config.ts`,
  `playwright.config.ts` e `e2e/**/*.ts` — eliminou os 5 erros de parse.
- `.prettierrc` único na raiz; o do `payroll-frontend` foi removido.
- `eslint-plugin-jsx-a11y` habilitado; `coverage/`, `test-results/` e
  `playwright-report/` adicionados ao `.gitignore` e aos ignores do ESLint.
- `payroll-landing-page/eslint.config.js` ganhou o plugin do Prettier, que não
  tinha — era por isso que aquele workspace derivava para outro estilo.
- CI criado em `.github/workflows/frontend-ci.yml`: `tsc`, ESLint, Prettier,
  testes com cobertura e build nos dois apps. Cypress e Playwright ficam de
  fora de propósito (exigem navegador e backend).

### Correção de um diagnóstico errado da auditoria

A auditoria afirmava que a suíte estava quebrada e não executava nenhum teste,
apontando o entrypoint Jest do `@testing-library/jest-dom` como causa. **Isso
estava errado.** A suíte sempre funcionou: 99 testes passam com o `setup.ts`
original. A falha que observei vinha de executar o Vitest 4 a partir do Git
Bash com a letra do drive em minúscula (`/d/...`), o que quebra a associação do
grafo de módulos no Windows. O erro `expect is not defined` que usei como prova
só aparecia porque eu mesmo havia forçado `--globals=false`.

A seção F-01 do relatório de auditoria foi reescrita (CRITICAL → MEDIUM) e a
armadilha está documentada no `payroll-frontend/README.md`. A mudança para
`@testing-library/jest-dom/vitest` foi mantida como boa prática, não como
correção.

---

## 3. F2 — Rede de testes

110 testes novos, escritos **antes** de mexer na lógica que cobrem:

| Arquivo | Testes | O que trava |
| --- | --- | --- |
| `payrollCalculations.test.ts` | 23 | Matemática de dinheiro: horas, adicionais, VT, descontos |
| `validators.test.ts` | 37 | CPF/CNPJ, conferidos contra implementação de referência independente |
| `formatters.test.ts` | 19 | Moeda e data pt-BR |
| `apiError.test.ts` | 15 | Precedência do envelope de erro do backend |
| `pageShell.test.tsx` | 13 | Casca de página e estados (primeiros testes de componente) |
| `AuthLayout.test.tsx` | 3 | A *layout route* resolve as 4 rotas de auth e aplica o tema claro |

Dois testes falharam na primeira execução e **estavam certos ao falhar**:

1. **`monthly_hours = 0` produz `NaN`, não `Infinity`.** Eu assumira
   `Infinity`; com `hourlyRate = Infinity`, horas não preenchidas calculam
   `0 × Infinity = NaN`, que contamina o total. O usuário vê `R$ NaN`. O teste
   foi corrigido para documentar o comportamento real — que é pior do que o que
   eu supunha.
2. **`validateEmail('')` retorna `true`.** Há um `if (!email) return true` 
   deliberado, porque o campo é `.optional()` no schema Zod. Meu teste estava
   errado, não o código.

Para rodar os testes de componente foi necessário instalar
`@testing-library/dom@^10.4.0`: é **peer dependency obrigatória** do
`@testing-library/react@16` e nunca havia sido instalada — qualquer teste de
componente falhava no import. O install foi aditivo (115 linhas no lockfile,
nenhuma versão de pacote existente alterada).

Os testes E2E foram reescritos para seletores acessíveis (`getByRole`,
`getByLabel`) e para esperar por `getByRole('alert')` em vez de
`waitForTimeout`. **Não foi possível executá-los** (exigem backend e
navegador); `templates.spec.ts` documenta três quebras pré-existentes.

---

## 4. F3 e F4 — Correções, API e acessibilidade

- **Fábrica central de chaves de cache** (`shared/api/queryKeys.ts`), com os 21
  pontos de chave de 12 arquivos migrados. Resolve a incoerência
  `providers` vs `providers-all` (F-11) e a abstração vazada
  `['payrolls', filters, page, rowsPerPage]` (F-09). `pageSize` entra na chave
  de propósito: `Payrolls` busca 100 e `Settings` busca 1000; sem isso as duas
  telas compartilhariam a mesma entrada de cache.
- **~105 linhas duplicadas removidas de `Payrolls.tsx`**: três mutations quase
  idênticas passaram a usar uma fábrica de *options* — e não um hook, para que
  as três chamadas de `useMutation` continuem diretas e incondicionais.
- **`extractApiError(error, fallback)`** padronizado em 8 telas, com precedência
  explícita: mensagem do envelope → primeiro `field_error` → fallback do
  chamador → mensagem do axios → genérica.
- **Defaults do `QueryClient`**: `staleTime: 30s`, `gcTime: 5min`,
  `refetchOnWindowFocus: false`, sem retry em 4xx. Antes era
  `new QueryClient()` puro, refazendo request a cada mount e a cada foco.
- **`useToast` memoizado**, o que desestabilizava o timer de inatividade do
  `AuthContext`; os 4 listeners de atividade ganharam throttle de 1s e
  `{ passive: true }`.
- **`Settings.tsx`** deixou de usar `useEffect` + `setTimeout(…, 0)` para
  sincronizar estado com o servidor; agora deriva durante o render.
- **`SearchField`** não reseta mais o debounce quando o pai passa callback
  inline (callback guardado em ref); perdeu o `eslint-disable` que tinha.
- **Vazamento de blob corrigido**: o download inline de `ProviderPayments` não
  chamava `revokeObjectURL`. A chamada foi movida para a camada de API.
- **Acessibilidade:** 14 `IconButton` nomeados, 6 `Dialog` com
  `aria-labelledby`, e o menu de usuário do `MainLayout` deixou de ser um
  `<Box onClick>` (div clicável, não focável) para ser um `<button>` real com
  `aria-haspopup`, `aria-expanded` e contorno de `:focus-visible`.

---

## 5. F5 — Design system e padronização das páginas

### Tema

`payroll-design-system/src/theme.ts` foi dividido em `tokens/` (colors,
typography, shape) e `theme/` (palette, typography, components), compostos por
`getTheme(mode)`. **Todos os valores hexadecimais foram preservados** — o split
não mudou a aparência.

- `h1`–`h6` não declaram mais `color`, o que devolve o uso da prop `color`.
  `subtitle1`/`subtitle2` **mantêm** a cor secundária (23 usos conferidos),
  resolvida em hexadecimal porque declaração de variant não passa pelo `sx`.
- 8 overrides de componente novos (inputs, dialogs, alerts, chips, tooltips) +
  regra global de `:focus-visible` no `MuiCssBaseline`.
- **A fonte Inter passou a ser carregada de fato**: estava declarada no tema
  mas nenhum arquivo de fonte era servido, então o navegador caía no fallback.
  `@fontsource/inter` (4 pesos) importado; 56 arquivos de fonte emitidos no
  build, servidos por `unicode-range`. A landing page usava **Outfit**, que foi
  removida em favor da Inter — **essa escolha de família segue pendente de
  decisão de produto** (seção 6).
- `index.css` reduzido ao layout de `body`/`#root`; o boilerplate do Vite
  (`font-family: system-ui`, `h1 { font-size: 3.2em }`) competia com o tema.
  `App.css` estava vazio e sem import — removido.

### Casca de página

Criadas `PageContainer`, `PageHeader` (`shared/components/layout`) e
`LoadingState`, `ErrorState`, `EmptyState` (`shared/components/feedback`), e
aplicadas às **14 páginas**.

O que estava divergente:

| Aspecto | Antes | Depois |
| --- | --- | --- |
| Raiz da página | `<Box>`, `<Box sx={{maxWidth:'100%'}}>`, `<Container maxWidth="xl">`, `<Container maxWidth="lg">` | `<PageContainer>` |
| Padding vertical | `py: 2`, `py: 4`, `mt: 4` ou nada — somado ao `p: 3` do `MainLayout` | só o `p: 3` do layout |
| Título | `h4` + `fontWeight="bold"` (5 páginas) ou `h4` puro (4) | `h4` do tema (semibold), como `<h1>` |
| Loading de página | `CircularProgress` inline (3 páginas), texto "Carregando…" (1), `Skeleton` (3) | `LoadingState` / `Skeleton` do `GenericTable` |
| Erro de carga | `<Typography color="error">` | `ErrorState` (`role="alert"`, com "Tentar novamente") |
| Botão "Voltar" | layout próprio em cada página de detalhe | slot `onBack` do `PageHeader` |

Ganho de acessibilidade embutido: nenhuma página tinha `<h1>` (o `variant="h4"`
renderiza `<h4>`), de modo que a hierarquia de títulos começava no nível 4.
`LoadingState` anuncia o carregamento via `role="status"` e nomeia a barra de
progresso — um `CircularProgress` nu é um `<span>` sem nome acessível.

### Outras padronizações

- **`MathTemplateManager`** era a única tela com tabela montada à mão
  (`Table`/`TableBody`/`TableRow`); convertida para `GenericTable`. Com isso o
  carregamento dela deixou de ser o texto "Carregando…" e passou a usar as
  mesmas linhas de `Skeleton` das demais.
- **`GenericTable`** tinha `emptyMessage = 'No data available'` em um app
  inteiramente pt-BR → `'Nenhum registro encontrado'`.
- **`Companies.tsx`** era o único arquivo de 11 usando `enqueueSnackbar`
  direto; passou a usar `useToast`, como os outros 10.
- **`App.tsx`**: as 4 rotas de autenticação repetiam
  `<ThemeProvider><CssBaseline/>…</ThemeProvider>`; agora há uma *layout route*
  única (`shared/layouts/AuthLayout.tsx`). Além da duplicação, cada rota
  remontava o provider ao navegar entre login e registro.
- **`EmployeeView`** estava declarado inline em `App.tsx` como
  `() => <div>Employee View (Coming Soon)</div>`; movido para
  `features/providers/pages/EmployeeView.tsx`, em pt-BR e com a casca padrão.
  **Continua sendo um placeholder** — não ganhou funcionalidade.

---

## 6. Pendências e decisões que não são minhas

### 6.1 Defeito pré-existente: o botão "Excluir empresa" nunca funcionou

`Companies.tsx` chamava `api.delete('/companies/${id}/')`. Esse caminho **não
existe**: as rotas de empresa estão em `/users/companies/` (ver
`users/api/urls.py`; `site_manage/api/urls.py` registra no próprio docstring que
"companies… have moved to users/urls.py"). O endpoint correto existe e aceita
DELETE — `CompanyDetailAPIView.delete`. Ou seja: hoje o botão sempre falha com
404 e nenhuma empresa é removida.

A chamada foi movida para `superAdminApi.deleteCompany` **com o caminho
idêntico**, para não alterar comportamento, e o defeito está documentado no
código. **Não corrigi** porque a correção é de um caractere e habilitaria de
imediato uma operação destrutiva que hoje nunca ocorre. Vale notar que existe
`toggleCompanyStatus`, o que sugere que desativar — e não excluir — pode ser a
intenção de produto.

### 6.2 Inter vs Outfit

A unificação em Inter foi aplicada para que frontend e landing page não
divirjam, mas a escolha da família tipográfica é decisão de produto e segue
pendente.

### 6.3 F6 e F7 — não autorizadas

- **F6:** 1.574 linhas de código de feature ainda vivem em `shared/`;
  `React.lazy`/`manualChunks` não foram aplicados, e é por isso que o bundle
  continua em 3.043 kB (`date-holidays` 682 kB + `apexcharts` 582 kB).
- **F7:** as duas `LandingPage` divergentes continuam ambas no repositório,
  aguardando a definição de qual é a fonte da verdade.

### 6.4 Não verificado

Os testes Playwright e Cypress **não foram executados** — exigem backend
rodando e navegador. `templates.spec.ts` documenta três quebras
pré-existentes que já estavam lá.

### 6.5 Alterações de terceiros no repositório

`git status` mostra modificações em `README.md`, `docker-compose.yml`,
`ARCHITECTURE.md` e em arquivos de `payroll-backend/` que **não são desta
refatoração** e já estavam presentes no início da sessão. Vale conferir antes
de commitar.

---

## 7. Validação final

Executado em ambos os workspaces, tudo verde:

| Verificação | `payroll-frontend` | `payroll-landing-page` |
| --- | --- | --- |
| `tsc -b` | ✅ limpo | ✅ limpo |
| ESLint | ✅ 0 problemas | ✅ 0 problemas |
| `prettier --check` | ✅ conforme | ✅ conforme |
| Testes | ✅ 115 em 7 arquivos | — |
| Cobertura vs threshold | ✅ 10,53% ≥ 10% | — |
| `vite build` | ✅ 3.043 kB (gzip 716 kB) | ✅ 364 kB (gzip 116 kB) |

Nenhum erro de TypeScript foi ignorado, nenhuma regra de ESLint foi desligada
para fazer a validação passar e nenhum teste foi marcado como skip. A única
exceção de lint é de escopo e está comentada no `eslint.config.js`:
`jsx-a11y/no-autofocus` nas páginas de autenticação.
