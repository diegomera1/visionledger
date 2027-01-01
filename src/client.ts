import { QueryClient } from '@tanstack/react-query'
import type { Session } from '../shared/schema'

export const cache = new QueryClient({
  defaultOptions: {
    queries: { retry: false, staleTime: 12000, refetchOnWindowFocus: false },
    mutations: { retry: false },
  },
})
const faults: Record<string, string> = {
  session_required: 'The viewing session expired. Reload to continue.',
  invalid_csrf: 'Your active session changed. Reload before reviewing.',
  event_not_found: 'The referenced crossing is not in this dataset.',
  batch_not_found: 'This batch is unavailable in the local catalog.',
  invalid_input: 'Check the evidence reference and time window.',
  reviewer_required: 'Only the reviewer role can record a decision.',
  review_conflict:
    'This review changed or belongs to an older batch. Check the current revision before trying again.',
  empty_catalog: 'The local dataset is still being indexed.',
}
export async function read<T>(route: string, opts: RequestInit = {}): Promise<T> {
  const response = await fetch(`/api/${route}`, {
    cache: 'no-store',
    credentials: 'same-origin',
    signal: AbortSignal.timeout(18000),
    ...opts,
  })
  const data = await response.json().catch(() => null)
  if (!response.ok || !data)
    throw Error(faults[data?.error] ?? 'The local catalog could not complete the request.')
  return data
}
export function submit<T>(path: string, session: Session, body: object) {
  return read<T>(path, {
    method: 'POST',
    body: JSON.stringify(body),
    headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': session.csrf },
  })
}
export const media = (key: string) => `/api/media/${key}`
export const stamp = (ms: number) => new Date(ms).toISOString().slice(11, 23)
export const day = (ms: number) =>
  new Date(ms).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    timeZone: 'UTC',
  })
export function seconds(ms: number) {
  const minutes = Math.floor(ms / 60000)
  const sec = ((ms % 60000) / 1000).toFixed(2)
  return `${String(minutes).padStart(2, '0')}:${sec.padStart(5, '0')}`
}
export function evidenceUrl(batch: string, id: string) {
  const next = new URL('/', window.location.href)
  next.searchParams.set('batch', batch)
  next.searchParams.set('event', id)
  return next.toString()
}
export async function verifyMedia(key: string) {
  const req = await fetch(media(key), { cache: 'no-store', signal: AbortSignal.timeout(15000) })
  if (req.status !== 200) throw Error('Clip unavailable')
  const bytes = await req.arrayBuffer()
  const digest = await crypto.subtle.digest('SHA-256', bytes)
  const value = Array.from(new Uint8Array(digest), (x) => x.toString(16).padStart(2, '0')).join('')
  if (value !== key) throw Error('Clip integrity check failed')
  return bytes.byteLength
}
