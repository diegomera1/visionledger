import { type Dataset, digest, manifest } from '../shared/schema'
import { type Bindings, bytes, Fault, json, sha } from './platform'

function privateImport(env: Bindings, request: Request) {
  if (!env.INGEST_TOKEN || env.INGEST_TOKEN.length < 32) throw new Fault('unconfigured', 503)
  if (
    request.headers.has('Origin') ||
    request.headers.get('Authorization') !== `Bearer ${env.INGEST_TOKEN}`
  )
    throw new Fault('unauthorized_import', 401)
}
export async function stage(env: Bindings, request: Request, key: string) {
  privateImport(env, request)
  digest.parse(key)
  const data = await bytes(request, 8 * 1024 * 1024)
  const mime = request.headers.get('Content-Type')
  const header = new Uint8Array(data)
  if (
    !(
      (mime === 'video/mp4' && new TextDecoder().decode(header.slice(4, 8)) === 'ftyp') ||
      (mime === 'image/jpeg' && header[0] === 255 && header[1] === 216 && header[2] === 255)
    )
  )
    throw new Fault('invalid_media', 415)
  if ((await sha(data)) !== key) throw new Fault('digest_mismatch', 409)
  await env.MEDIA.put(key, data, { sha256: key, httpMetadata: { contentType: mime } })
  await env.DB.prepare('INSERT INTO assets VALUES (?,?,?,?) ON CONFLICT(hash) DO NOTHING')
    .bind(key, data.byteLength, mime, Date.now())
    .run()
  return { key, bytes: data.byteLength }
}

async function checkAssets(env: Bindings, data: Dataset) {
  const wanted: Array<[string, string]> = []
  for (const r of data.recordings) wanted.push([r.source, 'video/mp4'])
  for (const e of data.events) wanted.push([e.clip, 'video/mp4'], [e.still, 'image/jpeg'])
  const row = await env.DB.prepare(`SELECT COUNT(*) n FROM json_each(?) j LEFT JOIN assets a
    ON a.hash=json_extract(j.value,'$[0]') AND a.mime=json_extract(j.value,'$[1]')
    WHERE a.hash IS NULL`)
    .bind(JSON.stringify(wanted))
    .first<{ n: number }>()
  if (row?.n !== 0) throw new Fault('missing_asset', 409)
}

export async function ingest(env: Bindings, request: Request) {
  privateImport(env, request)
  const input = await json(request, 131072)
  const data = manifest.parse(input.data)
  const id = await sha(input.raw)
  await checkAssets(env, data)
  // No half-imported catalog can become visible. Replaying the exact manifest
  // reuses the review rows instead of resetting a human decision.
  const written = await env.DB.batch([
    env.DB.prepare('INSERT INTO batches VALUES (?,?,?,?) ON CONFLICT(id) DO NOTHING').bind(
      id,
      JSON.stringify(data.model),
      JSON.stringify(data.metrics),
      Date.now(),
    ),
    env.DB.prepare(`INSERT INTO recordings
       SELECT ?,json_extract(value,'$.code'),json_extract(value,'$.source'),value,json_extract(value,'$.startUtc')
       FROM json_each(?) WHERE 1 ON CONFLICT(batch,code) DO NOTHING`).bind(
      id,
      JSON.stringify(data.recordings),
    ),
    env.DB.prepare(`INSERT INTO events(batch,id,code,kind,at_ms,clip,still,detection)
       SELECT ?,json_extract(value,'$.id'),json_extract(value,'$.code'),json_extract(value,'$.kind'),json_extract(value,'$.atMs'),
        json_extract(value,'$.clip'),json_extract(value,'$.still'),value
       FROM json_each(?) WHERE 1 ON CONFLICT(batch,id) DO NOTHING`).bind(
      id,
      JSON.stringify(data.events),
    ),
    env.DB.prepare(
      'INSERT INTO current_batch VALUES(1,?) ON CONFLICT(slot) DO UPDATE SET batch=excluded.batch',
    ).bind(id),
  ])
  return { batch: id, events: data.events.length, replay: written[0]?.meta.changes === 0 }
}
