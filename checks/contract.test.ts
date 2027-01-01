/// <reference types="node" />
import { readFileSync } from 'node:fs'
import SwaggerParser from '@apidevtools/swagger-parser'
import { expect, it } from 'vitest'

it('validates OpenAPI and covers all HTTP methods and paths', async () => {
  const spec = await SwaggerParser.validate('contract/openapi.json')
  const paths = Object.entries(spec.paths ?? {}).flatMap(([url, op]) =>
    Object.keys(op ?? {}).map((method) => `${method} /api${url}`),
  )
  const code = readFileSync('worker/index.ts', 'utf8')
  const actual = Array.from(
    code.matchAll(/app\.(get|put|post|delete|patch)\(\s*['"]([^'"]+)['"]/g),
    (m) => `${m[1]} ${m[2]?.replace(/:(\w+)/g, '{$1}')}`,
  )
  expect(actual).toHaveLength(11)
  expect(paths.sort()).toEqual(actual.sort())
})
