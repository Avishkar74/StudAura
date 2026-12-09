import { apiFetch } from './client'
import type { AdminOverview, AdminUser, Page } from './types'

export function getAdminOverview() {
  return apiFetch<AdminOverview>('/api/v1/admin/overview')
}

export function listAdminUsers(params: { q: string; limit: number; offset: number }) {
  const search = new URLSearchParams({
    limit: String(params.limit),
    offset: String(params.offset),
  })
  if (params.q) search.set('q', params.q)
  return apiFetch<Page<AdminUser>>(`/api/v1/admin/users?${search}`)
}
