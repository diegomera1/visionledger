import { type Context, Hono } from 'hono'
import { getCookie, setCookie } from 'hono/cookie'
import { z } from 'zod'
import { review, type Session, uid } from '../shared/schema'
import { ingest, stage } from './ingest'
import { catalog, detail, events, optBatch } from './library'
import { serve } from './media'
import { Fault, json, type Service, sha } from './platform'

const app = new Hono<Service>()
function failure(error: string, status: number) {
  return Response.json({ error }, { status, headers: { 'Cache-Control': 'no-store' } })
}
app.onError((error) => {
  if (error instanceof Fault) return failure(error.code, error.status)
  if (error instanceof z.ZodError) return failure('invalid_input', 422)
  console.warn(JSON.stringify({ kind: error.name, message: 'request_failed' }))
  return failure('storage_unavailable', 503)
})
app.use('/api/*', async (c, next) => {
  if (
    c.env.LOCAL_DEMO !== 'enabled' ||
    !['127.0.0.1', 'localhost'].includes(new URL(c.req.url).hostname)
  )
    return failure('local_only', 403)
  if (c.req.header('Sec-Fetch-Site') === 'cross-site') return failure('cross_site', 403)
  c.header('Cache-Control', 'no-store')
  c.header('X-Content-Type-Options', 'nosniff')
  await next()
})
app.get('/api/health', (c) => c.json({ service: 'visionledger', mode: 'local' }))
app.get('/api/ready', async (c) => {
  const ready = !!(await c.env.DB.prepare('SELECT batch FROM current_batch WHERE slot=1').first())
  return c.json({ ready }, ready ? 200 : 503)
})
app.put('/api/ingest/media/:key', async (c) =>
  c.json(await stage(c.env, c.req.raw, c.req.param('key')), 201),
)
app.post('/api/ingest/batch', async (c) => {
  const result = await ingest(c.env, c.req.raw)
  return c.json(result, result.replay ? 200 : 201)
})
async function session(c: Context<Service>) {
  return c.env.DB.prepare('SELECT role,csrf FROM sessions WHERE sid=? AND expires>?')
    .bind(await sha(getCookie(c, 'vl') ?? ''), Date.now())
    .first<Session>()
}
async function rotate(c: Context<Service>, role: Session['role']) {
  const token = crypto.randomUUID() + crypto.randomUUID()
  const csrf = crypto.randomUUID()
  await c.env.DB.batch([
    c.env.DB.prepare('DELETE FROM sessions WHERE expires<=? OR sid=?').bind(
      Date.now(),
      await sha(getCookie(c, 'vl') ?? ''),
    ),
    c.env.DB.prepare('INSERT INTO sessions VALUES(?,?,?,?)').bind(
      await sha(token),
      csrf,
      role,
      Date.now() + 4 * 3600000,
    ),
  ])
  setCookie(c, 'vl', token, { httpOnly: true, path: '/', sameSite: 'Strict', maxAge: 4 * 3600 })
  return { role, csrf }
}
app.get('/api/session', async (c) => c.json((await session(c)) ?? (await rotate(c, 'viewer'))))
app.use('/api/*', async (c, next) => {
  const auth = await session(c)
  if (!auth) return failure('session_required', 401)
  if (
    !['GET', 'HEAD'].includes(c.req.method) &&
    (c.req.header('Origin') !== new URL(c.req.url).origin || c.req.header('X-CSRF-Token') !== auth.csrf)
  )
    return failure('invalid_csrf', 403)
  c.set('role', auth.role)
  await next()
})
app.post('/api/session', async (c) => {
  const { role } = z
    .strictObject({ role: z.enum(['viewer', 'reviewer']) })
    .parse((await json(c.req.raw)).data)
  return c.json(await rotate(c, role))
})
app.get('/api/catalog', async (c) =>
  c.json(await catalog(c.env.DB, optBatch.parse(c.req.query()).batch)),
)
app.get('/api/events', async (c) => c.json(await events(c.env.DB, c.req.query())))
app.get('/api/events/:id', async (c) =>
  c.json(await detail(c.env.DB, c.req.param('id'), optBatch.parse(c.req.query()).batch)),
)
app.get('/api/media/:key', async (c) => serve(c.env, c.req.raw, c.req.param('key')))
app.post('/api/events/:id/review', async (c) => {
  if (c.get('role') !== 'reviewer') throw new Fault('reviewer_required', 403)
  const id = uid.parse(c.req.param('id'))
  const value = review.parse((await json(c.req.raw)).data)
  const result = await c.env.DB.prepare(`UPDATE events SET mark=?,reviewed_at=?,revision=revision+1
  WHERE batch=? AND id=? AND revision=? AND mark<>? AND batch=(SELECT batch FROM current_batch WHERE slot=1)
  RETURNING revision,mark`)
    .bind(value.mark, Date.now(), value.batch, id, value.revision, value.mark)
    .first()
  if (!result) throw new Fault('review_conflict', 409)
  return c.json(result)
})
app.notFound(() => failure('not_found', 404))
export default app
