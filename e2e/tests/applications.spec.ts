import { API, createAnalysis, expect, signIn, test, uploadResume } from './helpers'
import type { Page } from '@playwright/test'

const column = (page: Page, label: string) => page.getByRole('region', { name: `${label} applications` })

test.describe('application tracker', () => {
  test('adding, moving, editing and deleting an application', async ({ page, account }) => {
    await signIn(page, account)
    await page.goto('/applications')
    await expect(page.getByText('No applications yet.')).toBeVisible()

    await page.getByRole('button', { name: 'Add application' }).click()
    await page.getByLabel('Company').fill('Acme Corp')
    await page.getByLabel('Role', { exact: true }).fill('Backend Intern')
    await page.getByLabel(/Job posting link/).fill('https://example.com/jobs/42')
    await page.getByRole('button', { name: 'Add application' }).last().click()
    await expect(column(page, 'Saved').getByRole('heading', { name: 'Acme Corp' })).toBeVisible()

    await page.getByLabel(/Status for/).selectOption('applied')
    await expect(column(page, 'Applied').getByRole('heading', { name: 'Acme Corp' })).toBeVisible()
    await expect(column(page, 'Applied').getByText(/Applied \w{3} \d/)).toBeVisible()

    await column(page, 'Applied').getByRole('button', { name: 'Edit' }).click()
    await page.getByLabel('Notes').fill('Phone screen on Friday')
    await page.getByRole('button', { name: 'Save changes' }).click()
    await page.reload()
    await expect(column(page, 'Applied').getByText('Phone screen on Friday')).toBeVisible()

    page.once('dialog', (dialog) => dialog.accept())
    await column(page, 'Applied').getByRole('button', { name: 'Delete' }).click()
    await expect(page.getByText('No applications yet.')).toBeVisible()
  })

  test('a javascript: link is refused by the server and never becomes a clickable link', async ({ page, request, account }) => {
    await signIn(page, account)
    await page.goto('/applications')
    await page.getByRole('button', { name: 'Add application' }).click()
    await page.getByLabel('Company').fill('Evil Corp')
    await page.getByLabel('Role', { exact: true }).fill('Dev')
    await page.getByLabel(/Job posting link/).fill('javascript:alert(document.domain)')
    await page.getByRole('button', { name: 'Add application' }).last().click()
    await expect(page.getByRole('alert')).toContainText('must start with http')

    const list = await request.get(`${API}/applications`, { headers: account.auth })
    expect(await list.json()).toEqual([])
  })

  test('"Track application" opens the form with the role and analysis filled in', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    const analysis = await createAnalysis(request, account, resume.id, 'Platform Engineer')
    await signIn(page, account)
    await page.goto(`/analyses/${analysis.id}`)

    await page.getByRole('link', { name: 'Track application' }).click()
    await expect(page.getByRole('form', { name: 'New application' })).toBeVisible()
    await expect(page.getByLabel('Role', { exact: true })).toHaveValue('Platform Engineer')
    await expect(page.getByLabel(/Linked analysis/)).toHaveValue(analysis.id)
    expect(page.url()).not.toContain('new=1')

    await page.getByLabel('Company').fill('Globex')
    await page.getByRole('button', { name: 'Add application' }).last().click()
    const card = column(page, 'Saved').locator('article', { hasText: 'Globex' })
    const badge = card.getByRole('link', { name: /^Match \d+/ })
    await expect(badge).toHaveText(`Match ${Math.round(analysis.overall_score)}`)
    await badge.click()
    await expect(page).toHaveURL(new RegExp(`/analyses/${analysis.id}$`))
  })

  test('the dashboard shows how many applications are at each stage', async ({ page, request, account }) => {
    for (const [company, status] of [['A', 'saved'], ['B', 'applied'], ['C', 'applied'], ['D', 'offer']]) {
      await request.post(`${API}/applications`, { headers: account.auth, data: { company, role_title: 'Dev', status } })
    }
    await signIn(page, account)
    await page.goto('/')

    const strip = page.getByRole('region', { name: 'Application pipeline' })
    await expect(strip).toContainText('Applications (4)')
    const stages = await strip.locator('li').evaluateAll((items) =>
      items.map((item) => ({
        count: item.querySelector('span.text-2xl')?.textContent?.trim(),
        label: item.querySelector('span.rounded-full')?.textContent?.trim(),
      })),
    )
    expect(stages).toEqual([
      { count: '1', label: 'Saved' },
      { count: '2', label: 'Applied' },
      { count: '0', label: 'Interview' },
      { count: '1', label: 'Offer' },
      { count: '0', label: 'Rejected' },
    ])
  })

  test('long unbroken text stays inside its card', async ({ page, request, account }) => {
    await request.post(`${API}/applications`, {
      headers: account.auth,
      data: { company: 'C'.repeat(140), role_title: 'R'.repeat(140), notes: 'https://example.com/' + 'x'.repeat(300) },
    })
    await signIn(page, account)
    await page.goto('/applications')
    await expect(page.locator('article')).toHaveCount(1)
    const overflowing = await page.locator('article').evaluateAll((cards) => cards.filter((c) => c.scrollWidth > c.clientWidth + 1).length)
    expect(overflowing).toBe(0)
  })
})
