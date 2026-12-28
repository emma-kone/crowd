import type { Answer, Catalog, Criterion, Outcome, Phrase, Report } from '../types/api'

async function request<T>(path: string, body?: unknown, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`/api/${path}`, {
    signal,
    ...(body !== undefined && { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }),
  })
  if (!response.ok) throw new Error(`${path}: HTTP ${response.status}`)
  return response.json() as Promise<T>
}

export const getCatalog = () => request<Catalog>('catalog')
export const getExample = () => request<{ criteria: Criterion[] }>('example')
export const getReport = () => request<Report>('report')
export const countPatients = (criteria: Criterion[], signal?: AbortSignal) => request<Answer>('count', { criteria }, signal)
export const readPhrase = (text: string) => request<Phrase>('phrase', { text })
export const getAssistant = () => request<{ available: boolean }>('assistant')
export const suggestCriteria = (text: string) => request<Criterion[]>('assistant/suggest', { text })
export const simulateArrival = () => request<{ newcomers: number }>('demo/arrival', {})
export const runAttack = (id: string) => request<Outcome>(`demo/attacks/${id}`, {})
