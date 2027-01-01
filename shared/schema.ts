import { z } from 'zod'
export const kinds = ['carton', 'tote', 'drum'] as const
export const marks = ['pending', 'confirmed', 'flagged'] as const
export const labels = { carton: 'Carton', tote: 'Tote', drum: 'Drum' } as const
export const statuses = { pending: 'Unreviewed', confirmed: 'Confirmed', flagged: 'Flagged' } as const
export const digest = z.string().regex(/^[a-f0-9]{64}$/)
export const uid = z.string().regex(/^[a-f0-9]{16}$/)
const line = z.string().regex(/^[a-z][a-z0-9-]{1,24}$/)
const positive = z.number().int().positive()
const time = z.number().int().min(0).max(3_600_000)
const box = z
  .tuple([time, time, positive, positive])
  .refine(([x, y, w, h]) => x + w <= 960 && y + h <= 540)
const group = z.enum(['tuning', 'holdout'])
const score = z
  .strictObject({
    truePositives: time,
    falsePositives: time,
    falseNegatives: time,
    precision: z.number().min(0).max(1).nullable(),
    recall: z.number().min(0).max(1).nullable(),
  })
  .refine((data) => {
    const { truePositives: hit, falsePositives: fp, falseNegatives: fn, precision, recall } = data
    function valid(value: number | null, total: number) {
      return total > 0 ? value !== null && Math.abs(value - hit / total) <= 0.00001 : value === null
    }
    return valid(precision, hit + fp) && valid(recall, hit + fn)
  })
const recording = z
  .strictObject({
    code: line,
    title: z.string().min(1).max(60),
    condition: z.string().min(1).max(120),
    split: group,
    startUtc: z.number().int().positive().max(8_640_000_000_000_000),
    durationMs: positive,
    fps: z.literal(20),
    width: z.literal(960),
    height: z.literal(540),
    frames: positive.max(7200),
    source: digest,
  })
  .refine((v) => v.frames * 1000 === v.durationMs * v.fps)
const miss = z.strictObject({ code: line, ms: time, kind: z.enum(kinds), frame: time, box })
const metrics = z
  .strictObject({
    split: group,
    frames: positive,
    p50ms: z.number().nonnegative(),
    p95ms: z.number().nonnegative(),
    pipelineMs: z.number().nonnegative(),
    crossings: score,
    frameDetection: score,
    missed: z.array(miss).max(150),
  })
  .refine((v) => v.p50ms <= v.p95ms && v.crossings.falseNegatives === v.missed.length)
const result = z
  .strictObject({
    id: uid,
    kind: z.enum(kinds),
    code: line,
    frame: time,
    atMs: time,
    fromMs: time,
    toMs: time,
    samples: positive.max(9),
    votes: positive.max(9),
    box,
    clip: digest,
    still: digest,
  })
  .refine((r) => r.votes <= r.samples && r.samples >= 5 && r.votes / r.samples >= 0.7)
export const manifest = z
  .strictObject({
    schema: z.literal('visionledger.v1'),
    model: z.strictObject({
      name: z.string().min(1).max(60),
      license: z.literal('MIT'),
      hash: digest,
      trainingCrops: positive,
      opencv: z.string().regex(/^\d+\.\d+\.\d+$/),
    }),
    recordings: z.array(recording).min(1).max(12),
    events: z.array(result).max(150),
    metrics: z.array(metrics).length(2),
  })
  .refine((v) => {
    const videos = new Map(v.recordings.map((r) => [r.code, r]))
    if (
      videos.size !== v.recordings.length ||
      new Set(v.events.map((e) => e.id)).size !== v.events.length
    )
      return false
    if (new Set(v.metrics.map((m) => m.split)).size !== 2) return false
    const slots = new Set<string>()
    for (const event of v.events) {
      const source = videos.get(event.code)
      const slot = `${event.code}-${event.atMs}-${event.kind}`
      if (
        !source ||
        slots.has(slot) ||
        event.frame * 1000 !== event.atMs * source.fps ||
        event.fromMs > event.atMs ||
        event.atMs >= event.toMs ||
        event.toMs > source.durationMs ||
        event.toMs - event.fromMs > 5000 ||
        event.fromMs % 50 ||
        event.toMs % 50
      )
        return false
      slots.add(slot)
    }
    return v.metrics.every((m) => {
      const frames = v.recordings
        .filter((r) => r.split === m.split)
        .reduce((sum, r) => sum + r.frames, 0)
      const count = v.events.filter((e) => videos.get(e.code)?.split === m.split).length
      return (
        frames === m.frames &&
        m.crossings.truePositives + m.crossings.falsePositives === count &&
        m.missed.every((e) => {
          const source = videos.get(e.code)
          return (
            source?.split === m.split && e.ms < source.durationMs && e.frame * 1000 === e.ms * source.fps
          )
        })
      )
    })
  })
const numeric = z
  .string()
  .regex(/^\d{1,7}$/)
  .transform(Number)
  .pipe(time)
export const search = z
  .strictObject({
    batch: digest.optional(),
    code: line.optional(),
    kind: z.enum(kinds).optional(),
    mark: z.enum(marks).optional(),
    fromMs: numeric.optional(),
    toMs: numeric.optional(),
    limit: z
      .string()
      .regex(/^\d{1,3}$/)
      .transform(Number)
      .pipe(positive.max(150))
      .optional(),
  })
  .refine((v) => v.toMs === undefined || v.toMs > (v.fromMs ?? 0))
export const review = z.strictObject({
  batch: digest,
  revision: time,
  mark: z.enum(['confirmed', 'flagged']),
})
export type Dataset = z.infer<typeof manifest>
export type Recording = z.infer<typeof recording>
export type Detection = z.infer<typeof result>
export type Mark = (typeof marks)[number]
export type Evidence = Detection & { mark: Mark; revision: number; reviewedAt: number | null }
export type Catalog = Omit<Dataset, 'schema' | 'events'> & { batch: string; total: number }
export type Session = { role: 'viewer' | 'reviewer'; csrf: string }
export type Collection = { batch: string; events: Evidence[] }
export type Detail = {
  batch: string
  event: Evidence
  source: Recording
  history: { mark: Mark; revision: number; changed: number }[]
}
