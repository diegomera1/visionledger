import { digest } from '../shared/schema'
import { type Bindings, Fault } from './platform'

export function byteRange(value: string | undefined, length: number) {
  if (!value) return null
  const match = /^bytes=(\d*)-(\d*)$/.exec(value)
  if (!match || (!match[1] && !match[2])) throw new Fault('invalid_range', 416)
  const first = match[1] ? Number(match[1]) : Math.max(0, length - Number(match[2]))
  const last = match[1] && match[2] ? Math.min(length - 1, Number(match[2])) : length - 1
  if (
    !Number.isSafeInteger(first) ||
    !Number.isSafeInteger(last) ||
    first > last ||
    first < 0 ||
    first >= length
  )
    throw new Fault('invalid_range', 416)
  return { offset: first, length: last - first + 1 }
}

export async function serve(env: Bindings, request: Request, key: string) {
  digest.parse(key)
  // Staging an asset alone is insufficient to make it readable.
  const meta = await env.DB.prepare(`SELECT size,mime FROM assets a WHERE hash=? AND (
  EXISTS(SELECT 1 FROM recordings WHERE source=a.hash)
  OR EXISTS(SELECT 1 FROM events WHERE clip=a.hash OR still=a.hash))`)
    .bind(key)
    .first<{ size: number; mime: string }>()
  if (!meta) throw new Fault('not_found', 404)
  const etag = `"${key}"`
  const headers = new Headers({
    'Content-Type': meta.mime,
    'Accept-Ranges': 'bytes',
    'Cache-Control': 'private, no-store',
    'X-Content-Type-Options': 'nosniff',
    'Cross-Origin-Resource-Policy': 'same-origin',
    ETag: etag,
  })
  if (request.headers.get('If-None-Match') === etag) return new Response(null, { status: 304, headers })
  const ifRange = request.headers.get('If-Range')
  let range: ReturnType<typeof byteRange>
  try {
    range = byteRange(
      ifRange && ifRange !== etag ? undefined : (request.headers.get('Range') ?? undefined),
      meta.size,
    )
  } catch (error) {
    if (!(error instanceof Fault && error.status === 416)) throw error
    headers.set('Content-Range', `bytes */${meta.size}`)
    return new Response(null, { status: 416, headers })
  }
  const object = await env.MEDIA.get(key, range ? { range } : undefined)
  if (!object || object.size !== meta.size) throw new Fault('evidence_unavailable', 503)
  if (range)
    headers.set('Content-Range', `bytes ${range.offset}-${range.offset + range.length - 1}/${meta.size}`)
  headers.set('Content-Length', String(range?.length ?? meta.size))
  return new Response(object.body, { status: range ? 206 : 200, headers })
}
