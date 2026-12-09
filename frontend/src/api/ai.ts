import { apiFetch } from './client'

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

export interface AiAction {
  id: string
  kind: string
  summary: string
  status: 'pending' | 'confirmed' | 'rejected' | 'failed'
  result: string | null
  created_at: string
  resolved_at: string | null
}

export interface AgentReply {
  reply: string
  proposals: AiAction[]
}

export interface AiMemory {
  id: string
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

export const chatAgent = (message: string, history: ChatTurn[], timezone: string) =>
  apiFetch<AgentReply>('/api/v1/ai/agent', json('POST', { message, history, timezone }))

export const listActions = () => apiFetch<AiAction[]>('/api/v1/ai/actions')

export const confirmAction = (id: string) =>
  apiFetch<AiAction>(`/api/v1/ai/actions/${id}/confirm`, { method: 'POST' })

export const rejectAction = (id: string) =>
  apiFetch<AiAction>(`/api/v1/ai/actions/${id}/reject`, { method: 'POST' })

export const listMemories = () => apiFetch<AiMemory[]>('/api/v1/ai/memories')

export const deleteMemory = (id: string) =>
  apiFetch<void>(`/api/v1/ai/memories/${id}`, { method: 'DELETE' })

export const weeklyReview = (timezone: string) =>
  apiFetch<WeeklyReview>(`/api/v1/ai/weekly-review?timezone=${encodeURIComponent(timezone)}`, {
    method: 'POST',
  })

export const revisionCoach = () =>
  apiFetch<CoachQuiz>('/api/v1/ai/revision-coach', { method: 'POST' })
