import { apiFetch, apiRaw } from './client'

export interface Me {
  id: string
  email: string
  display_name: string | null
  created_at: string
}

export function getMe(): Promise<Me> {
  return apiFetch<Me>('/api/v1/me')
}

export function updateMe(input: { display_name: string | null }): Promise<Me> {
  return apiFetch<Me>('/api/v1/me', {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

/** Everything the user has stored, as a JSON file. */
export async function exportMe(): Promise<Blob> {
  return (await apiRaw('/api/v1/me/export')).blob()
}

/** Erase all of the user's data on the server. The sign-in account is removed separately. */
export function deleteMe(): Promise<void> {
  return apiFetch<void>('/api/v1/me', { method: 'DELETE' })
}
