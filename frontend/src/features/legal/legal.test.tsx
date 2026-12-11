import { screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { mockApi, renderApp } from '@/test/renderApp'

vi.mock('@/app/supabase', async () => (await import('@/test/supabaseMock')).supabaseModule)

describe('legal pages', () => {
  it('serve the privacy policy and terms to signed-out visitors', async () => {
    mockApi({})
    renderApp({ route: '/privacy', signedIn: false })
    expect(await screen.findByRole('heading', { name: 'Privacy Policy' })).toBeInTheDocument()
    expect(screen.getByText(/We never store the photo/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Terms of Service' })).toHaveAttribute('href', '/terms')
  })

  it('are linked from the sign-in page', async () => {
    mockApi({})
    renderApp({ route: '/login', signedIn: false })
    expect(await screen.findByRole('link', { name: 'Privacy Policy' })).toHaveAttribute(
      'href',
      '/privacy',
    )
  })
})
