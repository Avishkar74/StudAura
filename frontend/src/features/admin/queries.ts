import { keepPreviousData, useQuery } from '@tanstack/react-query'
import { getAdminOverview, listAdminUsers } from '@/api/admin'
import { useAuth } from '@/features/auth/useAuth'

export const USERS_PAGE_SIZE = 20

/**
 * Whether to show admin UI. This only hides things: the API checks the same claim on the signed
 * token for every request. Only `app_metadata` counts, which users can't edit themselves.
 */
export function useIsAdmin(): boolean {
  return useAuth().user?.app_metadata?.role === 'admin'
}

export function useAdminOverview() {
  return useQuery({ queryKey: ['admin', 'overview'], queryFn: getAdminOverview })
}

export function useAdminUsers(q: string, offset: number) {
  return useQuery({
    queryKey: ['admin', 'users', q, offset],
    queryFn: () => listAdminUsers({ q, offset, limit: USERS_PAGE_SIZE }),
    placeholderData: keepPreviousData,
  })
}
