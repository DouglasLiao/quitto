/**
 * queryKeys.ts — fonte única das chaves de cache do TanStack Query.
 *
 * Antes disto as chaves eram literais espalhados por 21 padrões distintos, com
 * três convenções de nome convivendo (`mathTemplates`, `payroll-detail`,
 * `providers`). Isso produziu dois problemas reais, documentados em
 * docs/audit/FRONTEND_AUDIT.md:
 *
 *  • F-11 — `['providers']` e `['providers-all']` eram recursos distintos para
 *    o cache. Invalidar um não alcançava o outro, e as mutations de
 *    Providers.tsx invalidavam só o primeiro: editar a tarifa de VT de um
 *    prestador deixava a tela de Configurações com o valor antigo.
 *
 *  • F-09 — `setQueryData(['payrolls', filters, page, rowsPerPage])` replicava
 *    à mão a composição interna de `usePaginatedListQuery`. Mudar o hook
 *    quebraria o cache silenciosamente, sem erro de tipo.
 *
 * Regra: **toda** chave nasce aqui. Listas derivam da chave do recurso, então
 * invalidar o recurso alcança todas as suas listas por prefixo.
 */

/**
 * Filtros de lista. Deliberadamente `unknown`: o formato varia por tela (uma
 * string de busca, um objeto de filtros) e a fábrica de chaves só precisa que
 * o valor seja serializável, não conhecer sua forma.
 */
type Filters = unknown

export const queryKeys = {
  providers: {
    /** Raiz do recurso: invalidar isto alcança TODAS as consultas abaixo. */
    all: ['providers'] as const,
    /** Lista paginada/filtrada. */
    list: (filters?: Filters) => ['providers', 'list', filters] as const,
    /**
     * Lista completa (page_size alto) usada por telas que precisam de todos os
     * prestadores. Deriva de `all`, então agora é alcançada ao invalidar o
     * recurso — era o bug F-11.
     *
     * `pageSize` entra na chave de propósito: Payrolls busca 100 e Settings
     * busca 1000. Sem ele as duas telas compartilhariam a mesma entrada de
     * cache e a primeira a carregar definiria os dados da outra.
     */
    full: (pageSize: number) => ['providers', 'full', pageSize] as const,
    detail: (id: number | null) => ['providers', 'detail', id] as const,
    /** Folhas de um prestador (visão PROVIDER). */
    payrolls: (filters?: Filters) =>
      ['providers', 'payrolls', filters] as const,
  },

  payrolls: {
    all: ['payrolls'] as const,
    list: (filters?: Filters) => ['payrolls', 'list', filters] as const,
    detail: (id: number | null) => ['payrolls', 'detail', id] as const,
    stats: () => ['payrolls', 'stats'] as const,
  },

  dashboard: {
    all: ['dashboard'] as const,
    stats: (filters?: Filters) => ['dashboard', 'stats', filters] as const,
  },

  companies: {
    all: ['companies'] as const,
    list: (search?: Filters) => ['companies', 'list', search] as const,
    detail: (id: string | number | undefined) =>
      ['companies', 'detail', id] as const,
    pending: (search?: Filters) => ['companies', 'pending', search] as const,
    payrollConfig: (id: string | number | undefined) =>
      ['companies', 'payrollConfig', id] as const,
  },

  subscriptions: {
    all: ['subscriptions'] as const,
    list: () => ['subscriptions', 'list'] as const,
    detail: (companyId: string | number | undefined) =>
      ['subscriptions', 'detail', companyId] as const,
  },

  mathTemplates: {
    all: ['mathTemplates'] as const,
    list: () => ['mathTemplates', 'list'] as const,
  },

  superAdmin: {
    all: ['superAdmin'] as const,
    stats: () => ['superAdmin', 'stats'] as const,
  },
} as const
