import type { Session } from '../shared/schema'
export type Bindings = { LOCAL_DEMO: string; INGEST_TOKEN: string; DB: D1Database; MEDIA: R2Bucket }
export type Service = { Bindings: Bindings; Variables: { role: Session['role'] } }
export class Fault extends Error {
  constructor(
    public code: string,
    public status = 422,
  ) {
    super(code)
  }
}
export async function sha(input: ArrayBuffer | string) {
  const bytes = typeof input === 'string' ? new TextEncoder().encode(input) : input
  const result = new Uint8Array(await crypto.subtle.digest('SHA-256', bytes))
  return Array.from(result, (v) => v.toString(16).padStart(2, '0')).join('')
}
export function size(request: Request, limit: number) {
  const length = Number(request.headers.get('Content-Length'))
  if (!Number.isSafeInteger(length) || length < 1 || length > limit) throw new Fault('size_limit', 413)
  return length
}
export async function bytes(request: Request, limit = 131072) {
  const length = size(request, limit)
  const data = await request.arrayBuffer()
  if (data.byteLength !== length) throw new Fault('length_mismatch', 400)
  return data
}
export async function json(request: Request, limit = 2048) {
  if (request.headers.get('Content-Type')?.split(';')[0] !== 'application/json')
    throw new Fault('json_required', 415)
  const raw = await bytes(request, limit)
  try {
    return { data: JSON.parse(new TextDecoder('utf-8', { fatal: true }).decode(raw)) as unknown, raw }
  } catch {
    throw new Fault('invalid_json', 400)
  }
}
