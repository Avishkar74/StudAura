import { ApiError, apiFetch, apiRaw } from './client'

export interface AiStatus {
  available: boolean
  opted_in: boolean
  indexed_notes: number
  pending_notes: number
  chat_model: string
  embed_model: string
}

export interface AiSource {
  video_id: string
  title: string
  snippet: string
  score: number
}

export interface AskResult {
  answer: string
  sources: AiSource[]
}

export interface QuizQuestion {
  question: string
  options: string[]
  answer_index: number
  explanation: string
}

const json = (method: 'PUT' | 'POST', body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const getAiStatus = () => apiFetch<AiStatus>('/api/v1/ai/status')

export const setAiConsent = (opted_in: boolean) =>
  apiFetch<{ opted_in: boolean }>('/api/v1/ai/consent', json('PUT', { opted_in }))

export const askNotes = (question: string) =>
  apiFetch<AskResult>('/api/v1/ai/ask', json('POST', { question }))

export const quizVideo = (video_id: string, count = 5) =>
  apiFetch<{ questions: QuizQuestion[] }>('/api/v1/ai/quiz', json('POST', { video_id, count }))

export type ActionStatus = 'pending' | 'confirmed' | 'rejected' | 'failed' | 'applied' | 'undone'

export interface AiAction {
  id: string
  kind: string
  summary: string
  status: ActionStatus
  result: string | null
  /** Why the agent did it (written by the server). */
  reason: string | null
  /** An applied change the student can reverse from the activity feed. */
  undoable: boolean
  created_at: string
  resolved_at: string | null
}

export interface AgentSource {
  video_id: string
  title: string
  snippet: string
  score: number | null
}

export interface QuizSource {
  n: number
  video_id: string
  title: string
  snippet: string
}

/** A revision quiz before answering: the correct answers stay on the server. */
export interface RevisionQuiz {
  id: string
  topic: string
  questions: { question: string; options: string[]; source: number }[]
  sources: QuizSource[]
  answered: boolean
}

export interface QuizResult {
  id: string
  score: number
  total: number
  results: {
    correct: boolean
    chosen: number
    answer_index: number
    explanation: string
    source: number
  }[]
  weak_points: string[]
  sources: QuizSource[]
}

export interface AgentReply {
  reply: string
  proposals: AiAction[]
  conversation_id: string | null
  sources: AgentSource[]
  quiz: RevisionQuiz | null
}

export interface AiMemory {
  id: string
  kind: 'goal' | 'weak_topic' | 'session' | 'pace' | 'preference'
  text: string
  created_at: string
}

export interface WeeklyReview {
  summary: string
  wins: string[]
  gaps: string[]
  next_steps: string[]
  had_activity: boolean
}

export interface CoachQuiz {
  video_id: string
  title: string
  questions: QuizQuestion[]
}

export interface ChatTurn {
  role: 'user' | 'assistant'
  content: string
}

export interface Conversation {
  id: string
  title: string
  created_at: string
  updated_at: string
}

export interface SavedMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  extra: Pick<AgentReply, 'proposals' | 'sources' | 'quiz'> | null
  created_at: string
}

export type AgentEvent =
  | { type: 'conversation'; id: string }
  | { type: 'tool'; name: string }
  | { type: 'delta'; text: string }
  | ({ type: 'done' } & AgentReply)
  | { type: 'error'; code: string; message: string }

interface ChatInput {
  message: string
  timezone: string
  conversation_id?: string | null
}

export const chatAgent = (input: ChatInput) =>
  apiFetch<AgentReply>('/api/v1/ai/agent', json('POST', input))

function parseEvents(buffer: string): { events: AgentEvent[]; rest: string } {
  const blocks = buffer.split('\n\n')
  const rest = blocks.pop() ?? ''
  const events = blocks
    .map((block) => block.split('\n').find((line) => line.startsWith('data: ')))
    .filter((line): line is string => Boolean(line))
    .map((line) => JSON.parse(line.slice(6)) as AgentEvent)
  return { events, rest }
}

/**
 * One agent turn as it happens: tool use, the reply word by word, then the full reply.
 * Resolves with the final reply; an `error` event becomes a thrown ApiError.
 */
export async function streamAgent(
  input: ChatInput,
  onEvent: (event: AgentEvent) => void,
): Promise<AgentReply> {
  const res = await apiRaw('/api/v1/ai/agent/stream', json('POST', input))
  let done: AgentReply | null = null
  const handle = (events: AgentEvent[]) => {
    for (const event of events) {
      if (event.type === 'error') throw new ApiError(502, event.code, event.message)
      if (event.type === 'done') done = event
      onEvent(event)
    }
  }
  const reader = res.body?.getReader()
  if (reader) {
    const decoder = new TextDecoder()
    let buffer = ''
    for (;;) {
      const { value, done: finished } = await reader.read()
      if (finished) break
      const parsed = parseEvents(buffer + decoder.decode(value, { stream: true }))
      buffer = parsed.rest
      handle(parsed.events)
    }
    handle(parseEvents(buffer + '\n\n').events)
  } else {
    handle(parseEvents((await res.text()) + '\n\n').events)
  }
  if (!done) throw new ApiError(502, 'AI_UNAVAILABLE', 'The reply was cut off. Try again.')
  return done
}

export const listConversations = () => apiFetch<Conversation[]>('/api/v1/ai/conversations')

export const getConversation = (id: string) =>
  apiFetch<SavedMessage[]>(`/api/v1/ai/conversations/${id}`)

export const deleteConversation = (id: string) =>
  apiFetch<void>(`/api/v1/ai/conversations/${id}`, { method: 'DELETE' })

export const listActions = (limit = 50) => apiFetch<AiAction[]>(`/api/v1/ai/actions?limit=${limit}`)

export const confirmAction = (id: string) =>
  apiFetch<AiAction>(`/api/v1/ai/actions/${id}/confirm`, { method: 'POST' })

export const rejectAction = (id: string) =>
  apiFetch<AiAction>(`/api/v1/ai/actions/${id}/reject`, { method: 'POST' })

export const undoAction = (id: string) =>
  apiFetch<AiAction>(`/api/v1/ai/actions/${id}/undo`, { method: 'POST' })

export const listMemories = () => apiFetch<AiMemory[]>('/api/v1/ai/memories')

export const deleteMemory = (id: string) =>
  apiFetch<void>(`/api/v1/ai/memories/${id}`, { method: 'DELETE' })

/** This week's review: made once a week on first request, then reused. */
export const getWeeklyReview = (timezone: string) =>
  apiFetch<WeeklyReview>(`/api/v1/ai/weekly-review?timezone=${encodeURIComponent(timezone)}`)

/** Write this week's review again. */
export const weeklyReview = (timezone: string) =>
  apiFetch<WeeklyReview>(`/api/v1/ai/weekly-review?timezone=${encodeURIComponent(timezone)}`, {
    method: 'POST',
  })

export const revisionCoach = () =>
  apiFetch<CoachQuiz>('/api/v1/ai/revision-coach', { method: 'POST' })

export const answerQuiz = (id: string, answers: number[]) =>
  apiFetch<QuizResult>(`/api/v1/ai/quizzes/${id}/answers`, json('POST', { answers }))

/** Read a photo of notes into plain text. The image is not stored. */
export const scanNotes = (image: Blob) =>
  apiFetch<{ text: string }>('/api/v1/ai/scan-notes', {
    method: 'POST',
    headers: { 'Content-Type': image.type || 'image/jpeg' },
    body: image,
  })
