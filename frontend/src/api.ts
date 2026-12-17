import type { Card, Coverage, Detail, Filters, RecallResponse, SearchResponse } from './types'

export class ApiError extends Error {
  code: string
  status: number
  constructor(status: number, code: string, message: string) { super(message); this.code = code; this.status = status }
}

async function req<T>(path: string, body?: unknown): Promise<T> {
  let r: Response
  try {
    r = await fetch(path, body === undefined ? undefined : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'network', 'Cannot reach the Drishti server.')
  }
  const data = await r.json().catch(() => ({}))
  if (!r.ok) {
    const d = data?.detail
    if (Array.isArray(d)) throw new ApiError(r.status, 'invalid_request', d.map((x: { msg: string }) => x.msg).join('; '))
    throw new ApiError(r.status, d?.code ?? 'error', d?.message ?? (typeof d === 'string' ? d : `Request failed (${r.status})`))
  }
  return data as T
}

export const api = {
  health: () => req<{ index: { loaded: boolean; vectors: number; error: string | null; version: string | null }; param2: { configured: boolean; model: string }; calibrated: boolean; features?: Record<string, boolean> }>('/api/health'),
  coverage: () => req<Coverage>('/api/coverage'),
  audit: () => req<{ model: string; summary: { purpose: string; status: string; calls: number; texts: number; tokens: number; avg_latency_ms: number }[]; note: string }>('/api/audit/model-calls'),
  lookup: (q: string, richOnly = false) => req<{ results: Card[] }>(`/api/places?q=${encodeURIComponent(q)}&limit=8&rich_only=${richOnly}`),
  browse: (scope: string, category = '') => req<{ total: number; order: string; results: Card[] }>(`/api/browse?scope=${scope}&category=${encodeURIComponent(category)}&limit=120`),
  place: (id: string) => req<Detail>(`/api/places/${encodeURIComponent(id)}`),
  discover: (query: string, filters: Filters, lang: string, force = false) => req<SearchResponse>('/api/search/discover', { query, filters, lang, top_k: 12, force }),
  recall: (query: string, filters: Filters, region: string | null, region_certainty: string, lang: string, force = false) =>
    req<RecallResponse>('/api/search/recall', { query, filters, region, region_certainty, lang, top_k: 10, force }),
  refine: (session_id: string, answers: { key: string; answer: string; strict: boolean }[], view: string, lang: string) =>
    req<RecallResponse>('/api/search/refine', { session_id, answers, view, lang, top_k: 10 }),
  similar: (place_id: string, filters: Filters, same_category: boolean) =>
    req<SearchResponse & { reference: Card; note: string }>('/api/search/similar', { place_id, filters, same_category, top_k: 12 }),
  feedback: (mode: string, place_id: string | null, verdict: string) => req<{ ok: boolean; note: string }>('/api/feedback', { mode, place_id, verdict }),
}

export function safeUrl(u: string | null | undefined): string | undefined {
  if (!u) return undefined
  try { const x = new URL(u); return x.protocol === 'https:' || x.protocol === 'http:' ? x.href : undefined } catch { return undefined }
}
