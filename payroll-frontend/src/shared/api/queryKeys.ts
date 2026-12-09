/**
 * queryKeys.ts — single source of truth for TanStack Query cache keys.
 *
 * Previously, keys were string literals scattered across 21 distinct patterns,
 * with three naming conventions coexisting (`mathTemplates`, `payroll-detail`,
 * `providers`). This caused two real issues, documented in
 * docs/audit/FRONTEND_AUDIT.md:
 *
 *  • F-11 — `['providers']` and `['providers-all']` were distinct resources in
 *    the cache. Invalidating one did not reach the other, and mutations in
 *    Providers.tsx only invalidated the first: editing a provider's VT rate
 *    left the Settings screen with stale data.
 *
 *  • F-09 — `setQueryData(['payrolls', filters, page, rowsPerPage])` manually
 *    replicated the internal composition of `usePaginatedListQuery`. Changing
 *    the hook would silently break the cache without a type error.
 *
 * Rule: **every** key originates here. Lists derive from the resource key, so
 * invalidating the resource reaches all of its lists by prefix.
 */

/**
 * List filters. Deliberately `unknown`: the shape varies by screen (a search
 * string, a filters object) and the key factory only needs the value to be
 * serializable, without knowing its shape.
 */
type Filters = unknown

export const queryKeys = {
  providers: {
    /** Resource root: invalidating this reaches ALL queries below. */
    all: ['providers'] as const,
    /** Paginated/filtered list. */
    list: (filters?: Filters) => ['providers', 'list', filters] as const,
    /**
     * Full list (high page_size) used by screens that need all providers.
     * Derives from `all`, so it is now reached when invalidating the resource
     * — fixing bug F-11.
     *
     * `pageSize` is included intentionally: Payrolls fetches 100 and Settings
     * fetches 1000. Without it, both screens would share the same cache entry
     * and whichever loaded first would define the data for the other.
     */
    full: (pageSize: number) => ['providers', 'full', pageSize] as const,
    detail: (id: number | null) => ['providers', 'detail', id] as const,
    /** Payrolls of a provider (PROVIDER view). */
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
