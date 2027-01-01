import { execFileSync } from 'node:child_process'
import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { type APIRequestContext, expect, test } from '@playwright/test'
import type { Catalog, Collection, Detail, Session } from '../shared/schema'

const origin = 'http://127.0.0.1:6416'
const sha = (input: Buffer) => createHash('sha256').update(input).digest('hex')
const read = async <T>(client: APIRequestContext, path: string): Promise<T> => {
  const response = await client.get(`/api/${path}`)
  expect(response.status()).toBe(200)
  return response.json()
}
const roleHeaders = (session: Session) => ({ Origin: origin, 'X-CSRF-Token': session.csrf })
const token = /^INGEST_TOKEN=(.+)$/m.exec(readFileSync('.dev.vars', 'utf8'))?.[1]?.trim()
if (!token) throw Error('Private local ingest settings missing')
const ingestHeaders = { Authorization: `Bearer ${token}` }
test('catalog, downloads and importer require the intended access', async ({ request: c }) => {
  expect((await c.get('/api/catalog')).status()).toBe(401)
  expect((await c.get(`/api/media/${'a'.repeat(64)}`)).status()).toBe(401)
  expect((await c.post('/api/ingest/batch', { data: {} })).status()).toBe(401)
  const session = await read<Session>(c, 'session')
  expect(session.role).toBe('viewer')
  expect(
    (
      await c.post('/api/ingest/batch', { headers: { ...ingestHeaders, Origin: origin }, data: {} })
    ).status(),
  ).toBe(401)
  expect((await c.post('/api/session', { data: { role: 'reviewer' } })).status()).toBe(403)
  expect((await c.get('/api/events?fromMs=500&toMs=500')).status()).toBe(422)
  expect((await c.get('/api/events?code=invalid%2Fpath')).status()).toBe(422)
  expect((await c.get(`/api/events/${'f'.repeat(16)}`)).status()).toBe(404)
  expect((await c.get(`/api/events?batch=${'e'.repeat(64)}`)).status()).toBe(404)
})
test('filtered searches use inclusive start, exclusive end and a stable batch', async ({
  request: c,
}) => {
  await read<Session>(c, 'session')
  const catalog = await read<Catalog>(c, 'catalog')
  expect(catalog.recordings).toHaveLength(5)
  const full = await read<Collection>(c, 'events')
  expect(full.events).toHaveLength(catalog.total)
  const event = full.events[0]
  if (!event) throw Error('Missing sample')
  const found = await read<Collection>(
    c,
    `events?fromMs=${event.atMs}&toMs=${event.atMs + 1}&kind=${event.kind}&code=${event.code}&batch=${full.batch}`,
  )
  expect(found.events).toEqual([event])
  const before = await read<Collection>(c, `events?toMs=${event.atMs}&code=${event.code}`)
  expect(before.events).toHaveLength(0)
  const missing = await read<Collection>(c, 'events?code=nowhere')
  expect(missing.events).toHaveLength(0)
})
test('downloaded R2 assets match their hashes and ranges can be reconstructed', async ({
  request: c,
}) => {
  await read<Session>(c, 'session')
  const catalog = await read<Catalog>(c, 'catalog')
  const rows = await read<Collection>(c, 'events')
  const assets = [
    ...catalog.recordings.map((r) => r.source),
    ...rows.events.flatMap((r) => [r.still, r.clip]),
  ]
  for (const key of assets) {
    const item = await c.get(`/api/media/${key}`)
    expect(item.status()).toBe(200)
    expect(sha(await item.body())).toBe(key)
    await item.dispose()
  }
  const url = `/api/media/${assets[0]}`
  const range = (h: string) => c.get(url, { headers: { Range: h } })
  const a = await range('bytes=0-1023'),
    b = await range('bytes=1024-')
  expect(a.status()).toBe(206)
  expect(b.status()).toBe(206)
  expect(a.headers()['content-length']).toBe('1024')
  expect(sha(Buffer.concat([await a.body(), await b.body()]))).toBe(assets[0])
  expect((await (await range('bytes=-24')).body()).length).toBe(24)
  expect((await range('bytes=90000000-')).status()).toBe(416)
  expect((await range('bytes=1-2,4-8')).status()).toBe(416)
  expect((await c.get(url, { headers: { 'If-None-Match': a.headers().etag ?? '' } })).status()).toBe(304)
})
test('failed staging and incomplete imports leave the active catalog intact', async ({ request: c }) => {
  await read<Session>(c, 'session')
  const prior = await read<Catalog>(c, 'catalog')
  const bytes = Buffer.from([255, 216, 255, 224, 0, 1, 2, 3, 4])
  const key = sha(bytes)
  const put = (hash: string) =>
    c.put(`/api/ingest/media/${hash}`, {
      headers: { ...ingestHeaders, 'Content-Type': 'image/jpeg' },
      data: bytes,
    })
  expect((await put('b'.repeat(64))).status()).toBe(409)
  expect((await put(key)).status()).toBe(201)
  expect((await c.get(`/api/media/${key}`)).status()).toBe(404)
  const manifest = JSON.parse(readFileSync('results/manifest.json', 'utf8'))
  manifest.events[0].still = 'c'.repeat(64)
  expect((await c.post('/api/ingest/batch', { headers: ingestHeaders, data: manifest })).status()).toBe(
    409,
  )
  manifest.events[0].toMs = manifest.events[0].atMs
  expect((await c.post('/api/ingest/batch', { headers: ingestHeaders, data: manifest })).status()).toBe(
    422,
  )
  expect((await read<Catalog>(c, 'catalog')).batch).toBe(prior.batch)
})
test('only the active reviewer can change one revision and ingest replay keeps the journal', async ({
  request: c,
}) => {
  const viewer = await read<Session>(c, 'session')
  const { events, batch } = await read<Collection>(c, 'events')
  const event = events.at(-1)
  if (!event) throw Error('No test crossing')
  const path = `events/${event.id}`
  const submit = (s: Session, mark: string) =>
    c.post(`/api/${path}/review`, {
      headers: roleHeaders(s),
      data: { batch, revision: event.revision, mark },
    })
  expect((await submit(viewer, 'confirmed')).status()).toBe(403)
  const switchTo = await c.post('/api/session', {
    headers: roleHeaders(viewer),
    data: { role: 'reviewer' },
  })
  const reviewer = await switchTo.json()
  expect((await submit(viewer, 'flagged')).status()).toBe(403)
  const result = await Promise.all([submit(reviewer, 'flagged'), submit(reviewer, 'confirmed')])
  expect(result.map((r) => r.status()).sort()).toEqual([200, 409])
  const fresh: Buffer = execFileSync('uv', [
    'run',
    '--frozen',
    'python',
    '-c',
    "from vision.build import bundle;import sys;sys.stdout.buffer.write((bundle()/'manifest.json').read_bytes())",
  ])
  expect(sha(fresh)).toBe(batch)
  const repeat = await c.post('/api/ingest/batch', {
    headers: { ...ingestHeaders, 'Content-Type': 'application/json' },
    data: fresh,
  })
  expect(repeat.status()).toBe(200)
  expect((await repeat.json()).replay).toBe(true)
  const detail = await read<Detail>(c, path)
  expect(detail.event.revision).toBe(1)
  expect(detail.history).toHaveLength(1)
  expect(detail.history[0]?.mark).toBe(detail.event.mark)
  expect(detail.event.clip).toEqual(event.clip)
})
test('the stdio MCP client resolves every event to a verified clip on the isolated Worker', async ({
  request: c,
}) => {
  await read<Session>(c, 'session')
  const catalog = await read<Catalog>(c, 'catalog')
  const output = execFileSync(
    'uv',
    ['run', '--frozen', 'python', '-m', 'vision.client', '--test', '--all'],
    { encoding: 'utf8', timeout: 30000 },
  )
  expect(output).toContain(`Verified ${catalog.total} clip references via MCP`)
})
