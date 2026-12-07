import { useCallback, useState } from 'react'
import { useQuery } from '@tanstack/react-query'

export interface PaginatedQueryParams {
  /** 1-based page number, ready to send to the API. */
  page: number
  /** Page size (rows per page). */
  pageSize: number
}

interface UsePaginatedListQueryArgs<TData> {
  /**
   * Base query key WITHOUT page/pageSize — the hook appends the current page
   * and rowsPerPage so the cache entry (and refetch) tracks them. Invalidation
   * by a prefix of this base key still matches.
   */
  queryKey: readonly unknown[]
  /** Fetcher receiving 1-based page and current pageSize. */
  queryFn: (params: PaginatedQueryParams) => Promise<TData>
  initialRowsPerPage?: number
  enabled?: boolean
}

/**
 * DRYs the page / rowsPerPage state and the paginated useQuery wiring shared by
 * the list pages. Changing the page size resets to the first page. Pagination
 * params are part of the query key, so each page/size combination is cached and
 * refetched independently.
 */
export function usePaginatedListQuery<TData>({
  queryKey,
  queryFn,
  initialRowsPerPage = 10,
  enabled,
}: UsePaginatedListQueryArgs<TData>) {
  const [page, setPage] = useState(0)
  const [rowsPerPage, setRowsPerPage] = useState(initialRowsPerPage)

  const query = useQuery({
    queryKey: [...queryKey, page, rowsPerPage],
    queryFn: () => queryFn({ page: page + 1, pageSize: rowsPerPage }),
    enabled,
  })

  const handlePageChange = useCallback((newPage: number) => {
    setPage(newPage)
  }, [])

  const handleRowsPerPageChange = useCallback((newRowsPerPage: number) => {
    setRowsPerPage(newRowsPerPage)
    setPage(0)
  }, [])

  /** Reset to the first page (e.g. after changing a filter or search term). */
  const resetPage = useCallback(() => {
    setPage(0)
  }, [])

  return {
    ...query,
    page,
    rowsPerPage,
    setPage,
    resetPage,
    handlePageChange,
    handleRowsPerPageChange,
  }
}
