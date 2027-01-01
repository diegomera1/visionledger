import { createHash } from 'node:crypto'
import { readFileSync } from 'node:fs'
import { AxeBuilder } from '@axe-core/playwright'
import { expect, type Page, test } from '@playwright/test'

const button = (p: Page, name: string) => p.getByRole('button', { name, exact: true })
const player = (p: Page) => p.locator('video')
const offset = (p: Page) => player(p).evaluate((v: HTMLVideoElement) => v.currentTime)
async function scan(page: Page) {
  const result = await new AxeBuilder({ page })
    .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'])
    .analyze()
  expect(
    result.violations.map((v) => [v.id, v.nodes.slice(0, 3).map((n) => [n.target, n.failureSummary])]),
  ).toEqual([])
}
async function aligned(page: Page, t: number) {
  await expect(page.locator('.detection')).toBeVisible()
  await expect.poll(() => offset(page)).toBeCloseTo(t, 2)
}
const fits = async (page: Page) =>
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true)

test('a keyboard user can open a result, switch videos and verify the downloaded file', async ({
  page: p,
}) => {
  const violations: string[] = []
  p.on('pageerror', (err) => violations.push(err.message))
  await p.addInitScript(() =>
    document.addEventListener('securitypolicyviolation', (e) =>
      console.warn(`policy ${e.violatedDirective}`),
    ),
  )
  p.on('console', (msg) => {
    if (msg.type() === 'error' || msg.text().startsWith('policy ')) violations.push(msg.text())
  })
  await p.goto('/')
  await aligned(p, 1.5)
  await p.keyboard.press('Tab')
  await expect(p.getByText('Skip to evidence')).toBeFocused()
  await p.locator('.event').nth(1).focus()
  await p.keyboard.press('Enter')
  await expect(p.getByRole('heading', { name: 'Tote crossing' })).toBeVisible()
  await aligned(p, 1.5)
  await scan(p)
  const link = p.url()
  expect(link).toMatch(/batch=[a-f0-9]{64}&event=[a-f0-9]{16}/)
  await button(p, 'Full recording').click()
  await aligned(p, 5.35)
  await button(p, 'Play').click()
  await expect(button(p, 'Pause')).toBeVisible()
  await expect(p.locator('.detection')).toHaveCount(0)
  await button(p, 'Pause').click()
  await button(p, 'Jump to event frame').click()
  await aligned(p, 5.35)
  await button(p, 'Show box on event frame').click()
  await expect(p.locator('.detection')).toHaveCount(0)
  await button(p, 'Show box on event frame').click()
  await aligned(p, 5.35)
  await button(p, 'File details & history').click()
  await button(p, 'Verify clip').click()
  await expect(p.getByText(/Hash matches/)).toBeVisible()
  const key = await p.locator('.digest code').innerText()
  const done = p.waitForEvent('download')
  await p.getByRole('link', { name: 'Clip' }).click()
  const download = await done
  expect(
    createHash('sha256')
      .update(readFileSync(await download.path()))
      .digest('hex'),
  ).toBe(key)
  await download.delete()
  await p.reload()
  await aligned(p, 1.5)
  expect(p.url()).toBe(link)
  expect(await p.getByRole('heading', { name: 'Tote crossing' }).isVisible()).toBe(true)
  expect(violations).toEqual([])
})

test('time filter, role change, persistent review and history on a phone', async ({ page: p }) => {
  await p.setViewportSize({ width: 375, height: 830 })
  await p.goto('/')
  await aligned(p, 1.5)
  await fits(p)
  await p.getByLabel('Recording', { exact: true }).selectOption('dispatch')
  await p.getByLabel('Object type').selectOption('carton')
  await p.getByLabel('Time window').selectOption('5')
  await expect(p.locator('.event')).toHaveCount(2)
  await p.locator('.event').last().click()
  await expect(p.locator('.timecode')).toHaveText('00:09.20')
  await aligned(p, 1.5)
  await expect(button(p, 'Confirm')).toHaveCount(0)
  await button(p, 'Switch to reviewer').click()
  await button(p, 'Confirm').click()
  await expect(p.locator('.mark')).toHaveText('Confirmed')
  await button(p, 'File details & history').click()
  await expect(p.getByText(/v1 · Confirmed/)).toBeVisible()
  await scan(p)
  await fits(p)
  await p.reload()
  await expect(p.locator('.mark')).toHaveText('Confirmed')
  await p.getByLabel('Object type').selectOption('drum')
  await p.getByLabel('Time window').selectOption('15')
  await expect(p.getByText('No matching crossings')).toBeVisible()
  await button(p, 'Show all events').click()
  await aligned(p, 1.5)
  await fits(p)
})
test('evaluation shows held-out failures at the source time and separates tuning', async ({
  page: p,
}) => {
  await p.goto('/?view=evaluation')
  await aligned(p, 11.6)
  await expect(p.locator('.detection.annotation')).toBeVisible()
  await expect(p.locator('.scoreboard')).toContainText('86.7%')
  await p.getByRole('button', { name: /Frame 248/ }).click()
  await aligned(p, 12.4)
  await scan(p)
  await p.setViewportSize({ width: 320, height: 720 })
  await fits(p)
  await button(p, 'Tuning clips').click()
  await expect(p.getByText('No unmatched crossings in this set')).toBeVisible()
  await fits(p)
  await button(p, 'Events').click()
  await aligned(p, 1.5)
  await fits(p)
})
test('a missing deep link cannot silently fall back to another event', async ({ page: p }) => {
  await p.goto('/?event=ffffffffffffffff')
  await expect(p.getByText('Event outside this selection')).toBeVisible()
  await expect(p.locator('video')).toHaveCount(0)
  await button(p, 'Show all events').click()
  await aligned(p, 1.5)
})
