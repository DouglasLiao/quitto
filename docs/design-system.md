# Design System — `@payroll/design-system`

Referência de uso do tema e dos componentes de casca compartilhados do
frontend. Documenta **o que existe hoje**, não um alvo futuro.

- Pacote do tema: `payroll-design-system/`
- Casca de página e estados: `payroll-frontend/src/shared/components/`

---

## 1. Como o tema é montado

```
tokens/              valores crus, sem dependência de MUI
  colors.ts          slate, indigo, common
  typography.ts      fontFamily, fontWeight, fontSize
  shape.ts           radius, shadow, transition
       │
       ▼
theme/               traduz tokens para a linguagem do MUI
  palette.ts         buildPalette(mode)
  typography.ts      buildTypography(mode)
  components.ts      buildComponents(mode)   ← 14 overrides
  index.ts           getTheme(mode) compõe os três
```

Consumo:

```tsx
import { getTheme, tokens } from '@payroll/design-system'

const theme = getTheme('dark') // 'light' | 'dark'
```

**Regra:** componentes de aplicação consomem o **tema** (`sx`, props, variants),
nunca os tokens diretamente. `tokens` é exportado para quem constrói o tema e
para casos em que um valor cru é inevitável — por exemplo um `box-shadow`
customizado que o tema não cobre.

> Antes desta organização havia um único `src/theme.ts` com cores, tipografia e
> overrides misturados. Os valores foram preservados hexadecimal por
> hexadecimal no split: a aparência não mudou.

---

## 2. Cor

Não há cor literal em componente de aplicação. Use as chaves semânticas do
tema, que já respondem a claro/escuro:

| Em vez de | Use |
| --- | --- |
| `color: '#64748B'` | `color: 'text.secondary'` |
| `color: '#4F46E5'` | `color: 'primary.main'` |
| `bgcolor: '#FFFFFF'` | `bgcolor: 'background.paper'` |
| `borderColor: '#E2E8F0'` | `borderColor: 'divider'` |

Paleta base: **Slate** (neutros) e **Indigo** (primária), de `tokens/colors.ts`.

### A armadilha do `color` fora do `sx`

Chaves de caminho (`'text.secondary'`) só são resolvidas pelo sistema `sx`.

```tsx
<Typography sx={{ color: 'text.secondary' }}>ok</Typography>
<Typography color="text.secondary">ok — Typography aceita</Typography>
<Box style={{ color: 'text.secondary' }}>❌ vira CSS inválido</Box>
```

Em `theme/typography.ts` os variants `subtitle1`/`subtitle2` carregam a cor
secundária **já resolvida em hexadecimal**, justamente porque uma declaração de
variant não passa pelo `sx`.

---

## 3. Tipografia

Fonte: **Inter**, auto-hospedada via `@fontsource/inter` (pesos 400/500/600/700),
importada em `payroll-frontend/src/main.tsx`.

| Variant | Tamanho | Peso | Uso |
| --- | --- | --- | --- |
| `h1`–`h2` | 2.5 / 2rem | 700 | Landing page |
| `h3` | 1.75rem | 600 | Seção de destaque |
| `h4` | 1.5rem | 600 | **Título de página** (via `PageHeader`) |
| `h5` | 1.25rem | 600 | Título de card grande |
| `h6` | 1rem | 600 | Título de card / seção |
| `subtitle1` | 0.875rem | 500 | Apoio (cor secundária embutida) |
| `subtitle2` | 0.75rem | 500 | Apoio menor (idem) |
| `button` | — | 600 | `textTransform: 'none'` global |

**Não passe `fontWeight` em título de página.** O peso vem do variant. Antes da
padronização cinco páginas passavam `fontWeight="bold"` (700) e quatro não
passavam nada (600) — o mesmo título em dois pesos diferentes.

`h1`–`h6` **não declaram `color`**: isso devolve o uso da prop `color`
(`<Typography variant="h6" color="error">`), que antes era vencida pela cor do
variant.

---

## 4. Forma, elevação e movimento

| Token | Valor | Onde se aplica |
| --- | --- | --- |
| `radius.base` | `8px` | Botões, inputs, itens de lista |
| `radius.card` | `16px` | `MuiCard` |
| `shadow.card` | por modo | Cards em repouso |
| `shadow.cardHover` | por modo | Cards em hover |
| `transition.card` | `0.2s ease-in-out` | `transform` + `box-shadow` |

---

## 5. Overrides de componente

`buildComponents(mode)` padroniza 14 componentes, de modo que telas não
precisem repetir `sx`:

`MuiButton` · `MuiCard` · `MuiPaper` · `MuiListItemButton` · `MuiTableCell` ·
`MuiTextField` · `MuiOutlinedInput` · `MuiSelect` · `MuiDialog` ·
`MuiDialogTitle` · `MuiAlert` · `MuiChip` · `MuiTooltip` · `MuiCssBaseline`

Em `MuiCssBaseline` há uma regra global de `:focus-visible`: o contorno de foco
do teclado é do design system, não de cada componente.

**Ao mudar um override:** ele atinge todas as telas de uma vez. Verifique os
consumidores antes (`grep` pelo componente) — é intencionalmente um ponto de
alavancagem, e por isso também um ponto de risco.

---

## 6. Casca de página

Toda página autenticada de conteúdo segue a mesma casca.

```tsx
import { PageContainer, PageHeader } from 'src/shared/components/layout'
import { LoadingState, ErrorState } from 'src/shared/components/feedback'

export default function MinhaPagina() {
  const { data, isLoading, error, refetch } = useQuery(/* … */)

  if (isLoading) return <LoadingState label="Carregando folhas" />
  if (error)
    return (
      <ErrorState
        message={extractApiError(error, 'Erro ao carregar folhas.')}
        onRetry={refetch}
      />
    )

  return (
    <PageContainer>
      <PageHeader
        title="Folhas de Pagamento"
        subtitle="Emissão, fechamento e pagamento"
        actions={<Button variant="contained">Nova Folha</Button>}
      />
      {/* conteúdo */}
    </PageContainer>
  )
}
```

### `PageContainer`

| Prop | Default | Observação |
| --- | --- | --- |
| `maxWidth` | `'xl'` | `'lg'` em páginas de formulário; `false` para largura total |

**Não aplique padding vertical próprio.** O `<main>` de `MainLayout` já define
`p: 3`, e `PageContainer` usa `disableGutters` para que esse seja o único recuo.
Antes, páginas somavam `py: 2`, `py: 4` ou `mt: 4` por conta própria — o
espaçamento ficava duplicado e diferente em cada tela.

### `PageHeader`

| Prop | Uso |
| --- | --- |
| `title` | Renderizado como `<h1>` com tamanho visual de `h4` |
| `subtitle` | Uma linha; o que a tela faz, não o que ela é |
| `actions` | Botões, busca, filtros — alinhados à direita |
| `onBack` / `backLabel` | Páginas de detalhe; renderiza "Voltar" acima do título |

O título é o **único `<h1>` da página**. `variant="h4"` renderiza `<h4>` por
padrão, de modo que nenhuma página tinha `<h1>` e a hierarquia de títulos
começava no nível 4.

### Estados

| Componente | Papel ARIA | Quando usar |
| --- | --- | --- |
| `LoadingState` | `status` + `progressbar` nomeado | Página/seção carregando |
| `ErrorState` | `alert` | Falha de carga; aceita `onRetry` |
| `EmptyState` | — | Listagem vazia, com uma saída sugerida |

Sempre descreva o que está carregando: `label="Carregando assinatura da
empresa"`, não o default genérico. Um `CircularProgress` nu é um `<span>` sem
nome acessível.

Dentro de botões, `CircularProgress size={16..20}` continua sendo o certo —
`LoadingState` é para página e seção.

### Tabelas

Use `GenericTable` (`src/shared/components/table`); ela já traz paginação
opcional, `Skeleton` no carregamento e estado vazio. A paginação só é
renderizada quando `totalCount`, `onPageChange` e `onRowsPerPageChange` são
passados — listas sem paginação simplesmente os omitem.

`emptyMessage` tem default pt-BR, mas prefira a voz do domínio:
`"Nenhum template encontrado."`.

---

## 7. Convenções de escrita de tela

| Assunto | Regra |
| --- | --- |
| Idioma | pt-BR em tudo que o usuário lê, inclusive defaults de componente |
| Toasts | `useToast()` (`.success`/`.error`/`.warning`/`.info`) — nunca `enqueueSnackbar` direto |
| Erros de API | `extractApiError(error, 'fallback contextual')` |
| Chaves de cache | `queryKeys` (`src/shared/api/queryKeys.ts`) — nunca array literal |
| Chamadas HTTP | Camada `api/` da feature — nunca `axios`/`api` dentro de página |
| Props de slot MUI | `slotProps.input` / `slotProps.htmlInput`; `InputProps`/`inputProps` estão depreciados |
| Grid | API do MUI 7: `size={{ xs: 12, md: 6 }}` |
| Ícone clicável | `IconButton` com `aria-label` descrevendo a ação **e o alvo** |
| `Dialog` | `aria-labelledby` apontando para o `id` do `DialogTitle` |

---

## 8. Decisão pendente

**Inter vs Outfit.** `tokens/typography.ts` declara Inter, que é o que o
frontend sempre pretendeu usar (a família estava no tema, mas o arquivo da
fonte nunca era carregado — o navegador caía no fallback). A landing page, por
sua vez, carregava **Outfit**. A unificação em Inter foi aplicada para que as
duas superfícies não divirjam, mas **a escolha da família é decisão de produto**
e segue pendente de confirmação. Trocar significa: mudar `fontFamily` em
`tokens/typography.ts` e o `@fontsource/*` importado em
`payroll-frontend/src/main.tsx` e `payroll-landing-page/src/App.tsx`.
