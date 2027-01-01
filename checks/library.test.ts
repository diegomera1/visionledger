/// <reference types="node" />
import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'
import { manifest, search } from '../shared/schema'
import { byteRange } from '../worker/media'

const sample = () => JSON.parse(readFileSync('results/manifest.json', 'utf8'))
it('validates the recorded batch and rejects unbound time windows', () => {
  const data = sample()
  expect(manifest.safeParse(data).success).toBe(true)
  data.events[0].fromMs = data.events[0].atMs + 50
  expect(manifest.safeParse(data).success).toBe(false)
})
it('rejects unknown classes, misreported counts, invalid bounding boxes and repeated event ids', () => {
  const first = sample()
  first.events[0].kind = 'face'
  expect(manifest.safeParse(first).success).toBe(false)
  const second = sample()
  second.metrics[1].crossings.recall = 1
  expect(manifest.safeParse(second).success).toBe(false)
  const third = sample()
  third.events[2].box = [959, 150, 90, 90]
  expect(manifest.safeParse(third).success).toBe(false)
  const last = sample()
  last.events[2].id = last.events[1].id
  expect(manifest.safeParse(last).success).toBe(false)
})
it('parses single byte, open, clamped and suffix ranges', () => {
  expect(byteRange('bytes=4-4', 200)).toEqual({ offset: 4, length: 1 })
  expect(byteRange('bytes=198-', 200)).toEqual({ offset: 198, length: 2 })
  expect(byteRange('bytes=95-250', 200)).toEqual({ offset: 95, length: 105 })
  expect(byteRange('bytes=-23', 200)).toEqual({ offset: 177, length: 23 })
  expect(byteRange('bytes=-800', 200)).toEqual({ offset: 0, length: 200 })
  expect(byteRange(undefined, 200)).toBeNull()
})
it('refuses empty, multipart and impossible byte ranges', () => {
  for (const str of [
    'bytes=-0',
    'bytes=-',
    'bytes=0-5,10-20',
    'bytes=4-1',
    'bytes=123-',
    'items=0-200',
  ]) {
    expect(() => byteRange(str, 123)).toThrow('invalid_range')
  }
})
it('bounds API filters and rejects unsupported identities or URL parameters', () => {
  expect(search.parse({ fromMs: '0', toMs: '40' })).toEqual({ fromMs: 0, toMs: 40 })
  expect(search.safeParse({ fromMs: '4', toMs: '4' }).success).toBe(false)
  expect(search.safeParse({ code: '../private' }).success).toBe(false)
  expect(search.safeParse({ url: 'https://invalid.example' }).success).toBe(false)
  expect(search.safeParse({ limit: '0' }).success).toBe(false)
})
