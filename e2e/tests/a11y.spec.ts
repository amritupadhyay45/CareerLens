import AxeBuilder from '@axe-core/playwright'
import type { Page } from '@playwright/test'
import { API, createAnalysis, expect, signIn, test, uploadResume } from './helpers'
import type { Account } from './helpers'

const WCAG = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa']
type Theme = 'light' | 'dark'

async function violationsOn(page: Page) {
  const results = await new AxeBuilder({ page }).withTags(WCAG).analyze()
  return results.violations.map((violation) => ({
    rule: violation.id,
    impact: violation.impact,
    help: violation.help,
    nodes: violation.nodes.slice(0, 3).map((node) => `${node.target.join(' ')} :: ${(node.failureSummary ?? '').split('\n')[1] ?? ''}`),
  }))
}

async function seed(request: Parameters<typeof uploadResume>[0], account: Account) {
  const resume = await uploadResume(request, account)
  const analysis = await createAnalysis(request, account, resume.id)
  await request.post(`${API}/applications`, {
    headers: account.auth,
    data: { company: 'Acme Corp', role_title: 'Backend Intern', status: 'applied', notes: 'Phone screen', analysis_id: analysis.id },
  })
  return { resume, analysis }
}

for (const theme of ['light', 'dark'] as Theme[]) {
  test.describe(`accessibility (${theme} theme)`, () => {
    test.use({ colorScheme: theme })

    test('login and register pages', async ({ page }) => {
      await page.addInitScript((chosen) => localStorage.setItem('careerlens_theme', chosen), theme)
      for (const path of ['/login', '/register']) {
        await page.goto(path)
        await expect(page.getByRole('button').first()).toBeVisible()
        expect(await violationsOn(page), path).toEqual([])
      }
    })

    test('signed-in pages', async ({ page, request, account }) => {
      const { resume, analysis } = await seed(request, account)
      await signIn(page, account, theme)

      const pages: [string, string][] = [
        ['/', 'Average score'],
        ['/resumes', 'jane-doe-resume.pdf'],
        ['/analyses/new', 'Job description'],
        [`/analyses/${analysis.id}`, 'How the ATS-style score is built'],
        ['/applications', 'Acme Corp'],
        [`/resumes/${resume.id}/report`, 'Career timeline'],
      ]
      const found: Record<string, unknown> = {}
      for (const [path, ready] of pages) {
        await page.goto(path)
        await expect(page.getByText(ready, { exact: false }).first()).toBeVisible()
        await page.waitForTimeout(900) // let chart animations settle before measuring colours
        const violations = await violationsOn(page)
        if (violations.length) found[path] = violations
      }
      expect(found).toEqual({})
    })
  })
}
