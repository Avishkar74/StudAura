import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { mockApi, renderApp } from '@/test/renderApp'

vi.mock('@/app/supabase', async () => (await import('@/test/supabaseMock')).supabaseModule)

const BASE = {
  'GET /api/v1/me': {
    body: { id: 'u1', email: 'ada@example.test', display_name: 'Ada', created_at: '' },
  },
  'GET /api/v1/learning-paths': { body: { total: 0, limit: 100, offset: 0, items: [] } },
}
const status = (over: object) => ({
  body: {
    available: true,
    opted_in: false,
    indexed_notes: 2,
    pending_notes: 0,
    chat_model: 'qwen2.5:7b',
    embed_model: 'nomic-embed-text',
    ...over,
  },
})

describe('Ask Your Notes', () => {
  it('says so when the server has AI switched off', async () => {
    mockApi({ ...BASE, 'GET /api/v1/ai/status': status({ available: false }) })
    renderApp({ route: '/ask' })
    expect(await screen.findByText(/aren.t switched on/)).toBeInTheDocument()
    expect(screen.queryByLabelText('Ask a question about your notes')).not.toBeInTheDocument()
  })

  it('asks for consent first, and sends nothing until the student agrees', async () => {
    const { calls } = mockApi({
      ...BASE,
      'GET /api/v1/ai/status': status({ opted_in: false }),
      'PUT /api/v1/ai/consent': { body: { opted_in: true } },
    })
    renderApp({ route: '/ask' })
    await userEvent.click(await screen.findByRole('button', { name: 'Turn on AI features' }))
    await waitFor(() =>
      expect(calls.some((c) => c.method === 'PUT' && c.url.includes('/ai/consent'))).toBe(true),
    )
    expect(calls.some((c) => c.url.includes('/ai/ask'))).toBe(false)
  })

  it('shows the answer with a link to the video it came from', async () => {
    mockApi({
      ...BASE,
      'GET /api/v1/ai/status': status({ opted_in: true }),
      'POST /api/v1/ai/ask': {
        body: {
          answer: 'A mutex protects shared state.',
          sources: [{ video_id: 'v9', title: 'Threads 101', snippet: 'A mutex …', score: 0.8 }],
        },
      },
    })
    renderApp({ route: '/ask' })
    await userEvent.type(
      await screen.findByLabelText('Ask a question about your notes'),
      'what is a mutex',
    )
    await userEvent.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByText('A mutex protects shared state.')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Threads 101' })).toHaveAttribute(
      'href',
      '/learn/saved/v9',
    )
  })

  it('shows a friendly message when the AI service fails', async () => {
    mockApi({
      ...BASE,
      'GET /api/v1/ai/status': status({ opted_in: true }),
      'POST /api/v1/ai/ask': {
        status: 502,
        body: { error: { code: 'AI_UNAVAILABLE', message: "The AI service didn't respond." } },
      },
    })
    renderApp({ route: '/ask' })
    await userEvent.type(await screen.findByLabelText('Ask a question about your notes'), 'mutex?')
    await userEvent.click(screen.getByRole('button', { name: 'Ask' }))
    expect(await screen.findByRole('alert')).toHaveTextContent("didn't respond")
  })
})
