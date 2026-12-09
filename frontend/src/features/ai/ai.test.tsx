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

  describe('assistant, review and activity', () => {
    const proposal = (over: object = {}) => ({
      id: 'a1',
      kind: 'set_goal',
      summary: 'Set your daily goal to 45 minutes',
      status: 'pending',
      result: null,
      created_at: new Date().toISOString(),
      resolved_at: null,
      ...over,
    })
    const OPTED = { ...BASE, 'GET /api/v1/ai/status': status({ opted_in: true }) }

    async function openTab(name: string) {
      await userEvent.click(await screen.findByRole('tab', { name }))
    }

    it('shows a suggestion and changes nothing until Confirm is pressed', async () => {
      const { calls } = mockApi({
        ...OPTED,
        'POST /api/v1/ai/agent': {
          body: { reply: 'I suggest 45 minutes a day.', proposals: [proposal()] },
        },
        'POST /api/v1/ai/actions/a1/confirm': {
          body: proposal({ status: 'confirmed', result: 'Your daily goal is now 45 minutes.' }),
        },
      })
      renderApp({ route: '/ask' })
      await openTab('Assistant')
      await userEvent.type(screen.getByLabelText('Message the assistant'), 'set my goal to 45')
      await userEvent.click(screen.getByRole('button', { name: 'Send' }))
      expect(await screen.findByText('Set your daily goal to 45 minutes')).toBeInTheDocument()
      expect(calls.some((c) => c.url.includes('/confirm'))).toBe(false)

      await userEvent.click(screen.getByRole('button', { name: 'Confirm' }))
      expect(await screen.findByText(/Your daily goal is now 45 minutes/)).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Confirm' })).not.toBeInTheDocument()
    })

    it('lets the student dismiss a suggestion', async () => {
      mockApi({
        ...OPTED,
        'POST /api/v1/ai/agent': { body: { reply: 'Try this.', proposals: [proposal()] } },
        'POST /api/v1/ai/actions/a1/reject': { body: proposal({ status: 'rejected' }) },
      })
      renderApp({ route: '/ask' })
      await openTab('Assistant')
      await userEvent.type(screen.getByLabelText('Message the assistant'), 'goal')
      await userEvent.click(screen.getByRole('button', { name: 'Send' }))
      await userEvent.click(await screen.findByRole('button', { name: 'Dismiss' }))
      expect(await screen.findByText(/Dismissed/)).toBeInTheDocument()
    })

    it('shows the weekly review and explains when there is nothing to quiz', async () => {
      mockApi({
        ...OPTED,
        'POST /api/v1/ai/weekly-review': {
          body: {
            summary: 'A steady week.',
            wins: ['Finished sorting'],
            gaps: [],
            next_steps: ['Write one more note'],
            had_activity: true,
          },
        },
        'POST /api/v1/ai/revision-coach': {
          status: 404,
          body: { error: { code: 'NOTHING_TO_REVISE', message: 'Nothing to quiz you on.' } },
        },
      })
      renderApp({ route: '/ask' })
      await openTab('Review')
      await userEvent.click(screen.getByRole('button', { name: 'Review my week' }))
      expect(await screen.findByText('A steady week.')).toBeInTheDocument()
      expect(screen.getByText('Write one more note')).toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Quiz me on a revision' }))
      expect(await screen.findByRole('alert')).toHaveTextContent('Nothing to quiz you on.')
    })

    it('lists memories and lets the student forget one', async () => {
      const { calls } = mockApi({
        ...OPTED,
        'GET /api/v1/ai/actions': { body: [proposal({ status: 'confirmed', result: 'Saved.' })] },
        'GET /api/v1/ai/memories': {
          body: [{ id: 'm1', text: 'Prefers short videos', created_at: new Date().toISOString() }],
        },
        'DELETE /api/v1/ai/memories/m1': { status: 204 },
      })
      renderApp({ route: '/ask' })
      await openTab('Activity')
      expect(await screen.findByText('Prefers short videos')).toBeInTheDocument()
      expect(screen.getByText('Set your daily goal to 45 minutes')).toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Forget: Prefers short videos' }))
      await waitFor(() =>
        expect(calls.some((c) => c.method === 'DELETE' && c.url.includes('/memories/m1'))).toBe(
          true,
        ),
      )
    })
  })
})
