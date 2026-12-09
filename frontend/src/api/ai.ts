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
