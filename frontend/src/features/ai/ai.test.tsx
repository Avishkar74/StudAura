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

  describe('learning agent, review and activity', () => {
    const action = (over: object = {}) => ({
      id: 'a1',
      kind: 'set_goal',
      summary: 'Set your daily goal to 45 minutes',
      status: 'pending',
      result: null,
      reason: null,
      undoable: false,
      created_at: new Date().toISOString(),
      resolved_at: null,
      ...over,
    })
    const sse = (...events: object[]) =>
      events.map((e) => `data: ${JSON.stringify(e)}\n\n`).join('')
    const done = (over: object) => ({
      type: 'done',
      reply: 'ok',
      proposals: [],
      conversation_id: 'c1',
      sources: [],
      quiz: null,
      ...over,
    })
    const OPTED = {
      ...BASE,
      'GET /api/v1/ai/status': status({ opted_in: true }),
      'GET /api/v1/ai/conversations': { body: [] },
    }

    async function openTab(name: string) {
      await userEvent.click(await screen.findByRole('tab', { name }))
    }

    async function send(message: string) {
      await userEvent.type(screen.getByLabelText('Message the agent'), message)
      await userEvent.click(screen.getByRole('button', { name: 'Send' }))
    }

    it('streams the reply and changes nothing until Confirm is pressed', async () => {
      const { calls } = mockApi({
        ...OPTED,
        'POST /api/v1/ai/agent/stream': {
          body: sse(
            { type: 'conversation', id: 'c1' },
            { type: 'tool', name: 'propose_daily_goal' },
            { type: 'delta', text: 'I suggest ' },
            done({ reply: 'I suggest 45 minutes a day.', proposals: [action()] }),
          ),
        },
        'POST /api/v1/ai/actions/a1/confirm': {
          body: action({ status: 'confirmed', result: 'Your daily goal is now 45 minutes.' }),
        },
      })
      renderApp({ route: '/ask' })
      await openTab('Assistant')
      await send('set my goal to 45')
      expect(await screen.findByText('I suggest 45 minutes a day.')).toBeInTheDocument()
      expect(screen.getByText('Set your daily goal to 45 minutes')).toBeInTheDocument()
      expect(calls.some((c) => c.url.includes('/confirm'))).toBe(false)
      expect(calls.find((c) => c.url.endsWith('/agent/stream'))?.body).toMatchObject({
        message: 'set my goal to 45',
        conversation_id: null,
      })

      await userEvent.click(screen.getByRole('button', { name: 'Confirm' }))
      expect(await screen.findByText(/Your daily goal is now 45 minutes/)).toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Confirm' })).not.toBeInTheDocument()
    })

    it('continues the same conversation and shows citations', async () => {
      const { calls } = mockApi({
        ...OPTED,
        'POST /api/v1/ai/agent/stream': {
          body: sse(
            { type: 'conversation', id: 'c1' },
            done({
              reply: 'A mutex protects shared state.',
              sources: [{ video_id: 'v9', title: 'Threads 101', snippet: 'A mutex…', score: 0.8 }],
            }),
          ),
        },
      })
      renderApp({ route: '/ask' })
      await openTab('Assistant')
      await send('what is a mutex')
      expect(await screen.findByRole('link', { name: 'Threads 101' })).toBeInTheDocument()
      await send('and a semaphore?')
      await waitFor(() =>
        expect(calls.filter((c) => c.url.endsWith('/agent/stream'))[1]?.body).toMatchObject({
          conversation_id: 'c1',
        }),
      )
    })

    it('shows an agent error and keeps the typed conversation', async () => {
      mockApi({
        ...OPTED,
        'POST /api/v1/ai/agent/stream': {
          body: sse({ type: 'error', code: 'AI_UNAVAILABLE', message: 'The AI service failed.' }),
        },
      })
      renderApp({ route: '/ask' })
      await openTab('Assistant')
      await send('hello there')
      expect(await screen.findByRole('alert')).toHaveTextContent('The AI service failed.')
      expect(screen.getByText('hello there')).toBeInTheDocument()
    })

    it('runs a revision quiz scored by the server', async () => {
      const quiz = {
        id: 'q1',
        topic: 'mutexes',
        questions: [
          {
            question: 'What does a mutex protect?',
            options: ['State', 'Disk', 'GPU', 'Net'],
            source: 1,
          },
        ],
        sources: [{ n: 1, video_id: 'v9', title: 'Threads 101', snippet: '…' }],
        answered: false,
      }
      const { calls } = mockApi({
        ...OPTED,
        'POST /api/v1/ai/agent/stream': {
          body: sse({ type: 'conversation', id: 'c1' }, done({ reply: 'Quiz ready.', quiz })),
        },
        'POST /api/v1/ai/quizzes/q1/answers': {
          body: {
            id: 'q1',
            score: 1,
            total: 1,
            results: [
              { correct: true, chosen: 0, answer_index: 0, explanation: 'One holder.', source: 1 },
            ],
            weak_points: [],
            sources: quiz.sources,
          },
        },
      })
      renderApp({ route: '/ask' })
      await openTab('Assistant')
      await send('quiz me on mutexes')
      await userEvent.click(await screen.findByRole('button', { name: /Take the quiz/ }))
      await userEvent.click(screen.getByLabelText('State'))
      await userEvent.click(screen.getByRole('button', { name: 'Submit answers' }))
      expect(await screen.findByText('You got 1 of 1.')).toBeInTheDocument()
      expect(screen.getByText(/from your note on “Threads 101”/)).toBeInTheDocument()
      expect(calls.find((c) => c.url.endsWith('/answers'))?.body).toEqual({ answers: [0] })
    })

    it('reopens a saved conversation', async () => {
      mockApi({
        ...OPTED,
        'GET /api/v1/ai/conversations': {
          body: [{ id: 'c7', title: 'sorting plan', created_at: '', updated_at: '' }],
        },
        'GET /api/v1/ai/conversations/c7': {
          body: [
            { id: 'm1', role: 'user', content: 'plan sorting', extra: null, created_at: '' },
            {
              id: 'm2',
              role: 'assistant',
              content: 'Here is a roadmap.',
              extra: { proposals: [], sources: [], quiz: null },
              created_at: '',
            },
          ],
        },
      })
      renderApp({ route: '/ask' })
      await openTab('Assistant')
      await userEvent.click(await screen.findByRole('button', { name: 'sorting plan' }))
      expect(await screen.findByText('Here is a roadmap.')).toBeInTheDocument()
    })

    it('shows this week’s review without asking, and explains when there is nothing to quiz', async () => {
      const { calls } = mockApi({
        ...OPTED,
        'GET /api/v1/ai/weekly-review': {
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
      expect(await screen.findByText('A steady week.')).toBeInTheDocument()
      expect(screen.getByText('Write one more note')).toBeInTheDocument()
      expect(calls.some((c) => c.method === 'POST' && c.url.includes('weekly-review'))).toBe(false)
      await userEvent.click(screen.getByRole('button', { name: 'Quiz me on a revision' }))
      expect(await screen.findByRole('alert')).toHaveTextContent('Nothing to quiz you on.')
    })

    it('lists memories with their kind, and undoes an applied change', async () => {
      const { calls } = mockApi({
        ...OPTED,
        'GET /api/v1/ai/actions': {
          body: [
            action({
              kind: 'plan_revision',
              status: 'applied',
              undoable: true,
              summary: "Added 1 video(s) to today's revision queue: Heaps",
              reason: 'Spaced repetition.',
            }),
          ],
        },
        'POST /api/v1/ai/actions/a1/undo': {
          body: action({ kind: 'plan_revision', status: 'undone', summary: 'Added…' }),
        },
        'GET /api/v1/ai/memories': {
          body: [
            {
              id: 'm1',
              kind: 'weak_topic',
              text: 'mutexes: Threads 101',
              created_at: new Date().toISOString(),
            },
          ],
        },
        'DELETE /api/v1/ai/memories/m1': { status: 204 },
      })
      renderApp({ route: '/ask' })
      await openTab('Activity')
      expect(await screen.findByText('mutexes: Threads 101')).toBeInTheDocument()
      expect(screen.getByText('Weak topic')).toBeInTheDocument()
      expect(screen.getByText('Why: Spaced repetition.')).toBeInTheDocument()
      await userEvent.click(screen.getByRole('button', { name: 'Undo' }))
      await waitFor(() => expect(calls.some((c) => c.url.endsWith('/a1/undo'))).toBe(true))
      await userEvent.click(screen.getByRole('button', { name: 'Forget: mutexes: Threads 101' }))
      await waitFor(() =>
        expect(calls.some((c) => c.method === 'DELETE' && c.url.includes('/memories/m1'))).toBe(
          true,
        ),
      )
    })

    it('shows agent activity on the dashboard for students who use AI', async () => {
      mockApi({
        ...OPTED,
        'GET /api/v1/learning-paths': {
          body: {
            total: 1,
            limit: 100,
            offset: 0,
            items: [
              {
                id: 'p1',
                title: 'Algorithms',
                description: null,
                target_date: null,
                created_at: '',
                updated_at: '',
                total_videos: 0,
                completed_videos: 0,
                in_progress_videos: 0,
                needs_revision_videos: 0,
                completion_pct: 0,
                last_activity_at: null,
              },
            ],
          },
        },
        'GET /api/v1/ai/actions': {
          body: [
            action({ status: 'applied', kind: 'remember', summary: 'Remembered: “mornings”' }),
          ],
        },
      })
      renderApp({ route: '/' })
      expect(await screen.findByRole('heading', { name: 'Agent activity' })).toBeInTheDocument()
      expect(await screen.findByText('Remembered: “mornings”')).toBeInTheDocument()
    })
  })
})
