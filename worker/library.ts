import { z } from 'zod'
import {
  type Catalog,
  type Detail,
  type Detection,
  digest,
  type Evidence,
  type Mark,
  type Recording,
  search,
  uid,
} from '../shared/schema'
import { Fault } from './platform'

async function resolve(db: D1Database, key?: string) {
  const ref = key
    ? await db
        .prepare('SELECT id batch FROM batches WHERE id=?')
        .bind(digest.parse(key))
        .first<{ batch: string }>()
    : await db.prepare('SELECT batch FROM current_batch WHERE slot=1').first<{ batch: string }>()
  if (!ref) throw new Fault(key ? 'batch_not_found' : 'empty_catalog', key ? 404 : 503)
  return ref.batch
}
const columns = 'e.detection,e.mark,e.revision,e.reviewed_at reviewedAt'
type Row = { detection: string; mark: Mark; revision: number; reviewedAt: number | null }
function data(row: Row): Evidence {
  return {
    ...(JSON.parse(row.detection) as Detection),
    mark: row.mark,
    revision: row.revision,
    reviewedAt: row.reviewedAt,
  }
}

export async function catalog(db: D1Database, key?: string): Promise<Catalog> {
  const batch = await resolve(db, key)
  const details = await db
    .prepare(
      `SELECT metrics,model,(SELECT count(*) FROM events WHERE batch=?) total FROM batches WHERE id=?`,
    )
    .bind(batch, batch)
    .first<{ metrics: string; model: string; total: number }>()
  if (!details) throw new Fault('batch_not_found', 404)
  const sources = await db
    .prepare('SELECT details FROM recordings WHERE batch=? ORDER BY starts')
    .bind(batch)
    .all<{ details: string }>()
  return {
    batch,
    model: JSON.parse(details.model),
    metrics: JSON.parse(details.metrics),
    total: details.total,
    recordings: sources.results.map((s) => JSON.parse(s.details) as Recording),
  }
}
export async function events(db: D1Database, params: unknown) {
  const { batch: key, code, kind, fromMs, toMs, mark, limit } = search.parse(params)
  const batch = await resolve(db, key)
  const clauses = ['e.batch=?'],
    values: (number | string)[] = [batch]
  if (code) {
    clauses.push('e.code=?')
    values.push(code)
  }
  if (kind) {
    clauses.push('e.kind=?')
    values.push(kind)
  }
  if (mark) {
    clauses.push('e.mark=?')
    values.push(mark)
  }
  if (fromMs !== undefined) {
    clauses.push('e.at_ms>=?')
    values.push(fromMs)
  }
  if (toMs !== undefined) {
    clauses.push('e.at_ms<?')
    values.push(toMs)
  }
  const result = await db
    .prepare(
      'SELECT ' +
        columns +
        ' FROM events e JOIN recordings r ON r.batch=e.batch AND r.code=e.code WHERE ' +
        clauses.join(' AND ') +
        ' ORDER BY r.starts,e.at_ms,e.id LIMIT ?',
    )
    .bind(...values, limit ?? 150)
    .all<Row>()
  return { batch, events: result.results.map(data) }
}
export async function detail(db: D1Database, identifier: string, key?: string): Promise<Detail> {
  const id = uid.parse(identifier)
  const batch = await resolve(db, key)
  const [event, history] = await db.batch([
    db
      .prepare(
        `SELECT ${columns},r.details FROM events e JOIN recordings r ON r.batch=e.batch AND r.code=e.code WHERE e.batch=? AND e.id=?`,
      )
      .bind(batch, id),
    db
      .prepare(
        'SELECT mark,revision,changed FROM decisions WHERE batch=? AND event_id=? ORDER BY revision',
      )
      .bind(batch, id),
  ])
  const row = event?.results[0] as (Row & { details: string }) | undefined
  if (!row) throw new Fault('event_not_found', 404)
  return {
    batch,
    event: data(row),
    source: JSON.parse(row.details),
    history: (history?.results ?? []) as Detail['history'],
  }
}
export const optBatch = z.strictObject({ batch: digest.optional() })
