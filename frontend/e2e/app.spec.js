import { test, expect } from '@playwright/test'
import { mockApi, collectErrors } from './mock.js'

test('home renders and the upload zone works from the keyboard', async ({ page }) => {
  await mockApi(page)
  const errors = collectErrors(page)
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  const zone = page.getByRole('button', { name: /Upload documents/ })
  for (const key of ['Enter', 'Space']) {
    await zone.focus()
    const chooser = page.waitForEvent('filechooser')
    await page.keyboard.press(key)
    await chooser
  }
  const chooser = page.waitForEvent('filechooser')
  await zone.press('Enter')
  await (await chooser).setFiles([
    { name: 'seed.txt', mimeType: 'text/plain', buffer: Buffer.from('hello') },
    { name: 'photo.png', mimeType: 'image/png', buffer: Buffer.from('x') },
    { name: 'big.pdf', mimeType: 'application/pdf', buffer: Buffer.alloc(20 * 1024 * 1024 + 1) }
  ])
  await expect(page.locator('.file-item')).toHaveCount(1)
  await expect(page.getByText('photo.png: unsupported file type')).toBeVisible()
  await expect(page.getByText('big.pdf: larger than 20 MB')).toBeVisible()
  expect(errors).toEqual([])
})

test('history card opens a dialog by keyboard and Escape returns focus', async ({ page }) => {
  await mockApi(page, { overrides: { 'GET /api/simulation/history': [{ simulation_id: 'sim_e2e', project_id: 'proj_e2e', simulation_requirement: 'Predict the reaction', files: [], created_at: '2026-01-01T10:00:00' }] } })
  await page.goto('/')
  const card = page.locator('.project-card')
  await card.focus()
  await page.keyboard.press('Enter')
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Close' })).toBeFocused()
  await page.keyboard.press('Escape')
  await expect(dialog).toBeHidden()
  await expect(card).toBeFocused()
})

test('full workflow with a mocked API has no console errors', async ({ page }) => {
  const calls = await mockApi(page)
  const errors = collectErrors(page)
  await page.goto('/process/proj_e2e')
  await expect(page.locator('.graph-svg circle')).toHaveCount(3)
  await page.getByRole('button', { name: /Enter environment setup/i }).click()
  await expect(page).toHaveURL(/\/simulation\/sim_e2e$/)
  await page.locator('.action-btn.primary').last().click()
  await expect(page).toHaveURL(/\/simulation\/sim_e2e\/start/)
  await expect(page.getByText('Fares are too high')).toBeVisible()
  await page.getByRole('button', { name: /report/i }).click()
  await expect(page).toHaveURL(/\/report\/report_e2e$/)
  await expect(page.getByText('to the fare rise')).toBeVisible()
  await page.locator('.next-step-btn').click()
  await expect(page).toHaveURL(/\/interaction\/report_e2e$/)
  await expect(page.getByText('1 agents', { exact: false }).first()).toBeVisible()
  await page.getByRole('textbox', { name: 'Chat message' }).fill('What happens next?')
  await page.getByRole('button', { name: 'Send message' }).click()
  await expect(page.getByText('Riders will complain.')).toBeVisible()
  expect(errors).toEqual([])
  // Step 5 loads its data once
  const after = calls.map(c => c.key)
  expect(after.filter(k => k === 'POST /api/report/chat')).toHaveLength(1)
})

test('interaction page loads each resource once per consumer', async ({ page }) => {
  const calls = await mockApi(page)
  await page.goto('/interaction/report_e2e')
  await expect(page.getByText('to the fare rise')).toBeVisible()
  await page.waitForTimeout(1000)
  const count = key => calls.filter(c => c.key === key).length
  expect(count('GET /api/report/report_e2e/agent-log')).toBe(1)
  expect(count('GET /api/simulation/sim_e2e/profiles/realtime')).toBe(1)
})

test('report and chat content cannot inject scripts', async ({ page }) => {
  const payload = '<img src=x onerror="window.__pwned=1">'
  await mockApi(page, { section: `Section ${payload}`, chat: `Answer ${payload}` })
  for (const path of ['/report/report_e2e', '/interaction/report_e2e']) {
    await page.goto(path)
    await expect(page.getByText('Section <img')).toBeVisible()
    if (path.startsWith('/interaction')) {
      await page.getByRole('textbox', { name: 'Chat message' }).fill(payload)
      await page.getByRole('button', { name: 'Send message' }).click()
      await expect(page.getByText('Answer <img')).toBeVisible()
    }
    await page.waitForTimeout(500)
    expect(await page.evaluate(() => window.__pwned)).toBeUndefined()
    await expect(page.locator('img[src="x"]')).toHaveCount(0)
  }
})

test.describe('API down', () => {
  for (const path of ['/', '/process/proj_e2e', '/simulation/sim_e2e', '/simulation/sim_e2e/start', '/report/report_e2e', '/interaction/report_e2e']) {
    test(`${path} shows an error with a retry button`, async ({ page }) => {
      await page.route(url => url.pathname.startsWith('/api/'), route => route.abort('connectionrefused'))
      await page.goto(path)
      const alert = page.getByRole('alert').first()
      await expect(alert).toBeVisible({ timeout: 30000 })
      await expect(alert.getByRole('button', { name: 'Retry' })).toBeVisible()
    })
  }

  test('retry recovers once the API is back', async ({ page }) => {
    let down = true
    await mockApi(page, { overrides: { 'GET /api/graph/project/proj_e2e': () => down ? { status: 500, body: { success: false, error: 'boom' } } : { status: 200, body: { success: true, data: { project_id: 'proj_e2e', status: 'graph_completed', graph_id: 'graph_e2e' } } } } })
    await page.goto('/process/proj_e2e')
    await expect(page.getByRole('alert')).toContainText('boom')
    down = false
    await page.getByRole('button', { name: 'Retry' }).click()
    await expect(page.locator('.graph-svg circle')).toHaveCount(3)
    await expect(page.getByRole('alert')).toHaveCount(0)
  })

  test('a report marked failed stops polling and offers retry', async ({ page }) => {
    const calls = await mockApi(page, {
      overrides: {
        'GET /api/report/report_e2e': { report_id: 'report_e2e', simulation_id: 'sim_e2e', status: 'failed', error: 'Interrupted by a restart' },
        'GET /api/report/report_e2e/agent-log': { logs: [], total_lines: 0, from_line: 0 }
      }
    })
    await page.goto('/report/report_e2e')
    await expect(page.getByRole('alert')).toContainText('Interrupted by a restart')
    const polls = () => calls.filter(c => c.key.endsWith('/agent-log')).length
    const before = polls()
    await page.waitForTimeout(5000)
    expect(polls()).toBe(before)
  })

  test('a refresh before the upload finished links back home', async ({ page }) => {
    await mockApi(page)
    await page.goto('/process/new')
    await expect(page.getByRole('alert')).toContainText('add them again')
    await page.getByRole('alert').getByRole('link', { name: 'Back to home' }).click()
    await expect(page).toHaveURL(/\/$/)
  })
})

test('refreshing step 3 never force-restarts the simulation', async ({ page }) => {
  const calls = await mockApi(page, { overrides: { 'GET /api/simulation/sim_e2e/run-status': { simulation_id: 'sim_e2e', runner_status: 'completed' } } })
  await page.goto('/simulation/sim_e2e/start')
  await expect(page.getByText('Fares are too high')).toBeVisible()
  await page.reload()
  await expect(page.getByText('Fares are too high')).toBeVisible()
  expect(calls.filter(c => c.key === 'POST /api/simulation/start')).toEqual([])
})

test.describe('responsive header', () => {
  for (const width of [390, 834, 1440]) {
    for (const path of ['/process/proj_e2e', '/simulation/sim_e2e', '/simulation/sim_e2e/start', '/report/report_e2e', '/interaction/report_e2e']) {
      test(`${path} at ${width}px`, async ({ page }) => {
        await page.setViewportSize({ width, height: 900 })
        await mockApi(page)
        await page.goto(path)
        await expect(page.locator('.app-header')).toBeVisible()
        const boxes = []
        for (const selector of ['.brand', '.view-switcher', '.language-switcher', '.workflow-step', '.status-indicator']) {
          const box = await page.locator(`.app-header ${selector}`).boundingBox()
          expect(box.x, `${selector} left edge`).toBeGreaterThanOrEqual(0)
          expect(box.x + box.width, `${selector} right edge`).toBeLessThanOrEqual(width)
          boxes.push({ selector, ...box })
        }
        for (const [i, a] of boxes.entries()) {
          for (const b of boxes.slice(i + 1)) {
            const overlap = a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height
            expect(overlap, `${a.selector} overlaps ${b.selector}`).toBe(false)
          }
        }
        expect((await page.locator('.brand img').boundingBox()).width).toBeGreaterThan(80)
        if (path.startsWith('/interaction')) {
          await expect(page.locator('.survey-pill')).toBeVisible()
          const pill = await page.locator('.survey-pill').boundingBox()
          expect(pill.x + pill.width).toBeLessThanOrEqual(width)
        }
      })
    }
  }
})

test('sandbox demo runs a scenario on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  const errors = collectErrors(page)
  await page.goto('/demo/')
  await page.getByRole('button', { name: 'Run comparison' }).click()
  await expect(page.locator('#status')).toHaveText('Completed · 5 rounds')
  await expect(page.locator('#history caption')).toBeVisible()
  await expect(page.locator('#history thead th[scope=col]')).toHaveCount(5)
  const fits = await page.locator('#history').evaluate(el => el.scrollWidth <= el.clientWidth)
  expect(fits).toBe(true)
  expect(errors).toEqual([])
})

test('unknown routes show the 404 page', async ({ page }) => {
  await mockApi(page)
  await page.goto('/nope/at/all')
  await expect(page.getByRole('heading', { name: 'Page not found' })).toBeVisible()
  await page.getByRole('link', { name: 'Back to home' }).last().click()
  await expect(page).toHaveURL(/\/$/)
})
