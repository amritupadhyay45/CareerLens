import { API, createAnalysis, expect, JOB_POSTING, pdfText, RESUME_PDF, signIn, test, uploadResume } from './helpers'

test.describe('from PDF to analysis', () => {
  test('uploading a resume shows what was extracted', async ({ page, account }) => {
    await signIn(page, account)
    await page.goto('/resumes')
    await expect(page.getByText('No resumes yet.')).toBeVisible()

    await page.getByLabel('Resume PDF').setInputFiles(RESUME_PDF)
    await page.getByRole('button', { name: 'Upload' }).click()
    await expect(page.getByText('jane-doe-resume.pdf')).toBeVisible()

    await page.getByRole('button', { name: 'Details' }).click()
    await expect(page.getByText('JANE DOE')).toBeVisible()
    for (const skill of ['Python', 'FastAPI', 'PostgreSQL', 'MongoDB']) {
      await expect(page.getByRole('listitem').filter({ hasText: new RegExp(`^${skill}$`) })).toBeVisible()
    }
  })

  test('files that are not PDFs are refused with a clear message', async ({ page, account }) => {
    await signIn(page, account)
    await page.goto('/resumes')
    await page.getByLabel('Resume PDF').setInputFiles({ name: 'resume.pdf', mimeType: 'application/pdf', buffer: Buffer.from('this is not a pdf') })
    await page.getByRole('button', { name: 'Upload' }).click()
    await expect(page.getByRole('alert')).toContainText('does not look like a real PDF')
  })

  test('the analysis explains its score component by component', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    await signIn(page, account)

    await page.goto(`/analyses/new?resume=${resume.id}`)
    await page.getByLabel('Job title').fill('Backend Developer')
    await expect(page.getByRole('button', { name: 'Analyse match' })).toBeDisabled()
    await page.getByLabel('Job description').fill(JOB_POSTING)
    await page.getByRole('button', { name: 'Analyse match' }).click()

    await expect(page.getByText('How the ATS-style score is built')).toBeVisible()
    const table = page.locator('table', { hasText: 'Points' }).first()
    await expect(table.locator('tbody tr')).toHaveCount(6)
    await expect(table.locator('tbody tr td:first-child p.font-medium')).toHaveText([
      'Required keywords', 'Skills', 'Experience relevance', 'Education relevance', 'Resume structure', 'Semantic similarity',
    ])

    const total = Number(await table.locator('tfoot td').last().innerText())
    const points = (await table.locator('tbody tr td:last-child').allInnerTexts()).map(Number)
    expect(points.reduce((a, b) => a + b, 0)).toBeCloseTo(total, 0)
    await expect(page.getByRole('img', { name: new RegExp(`^ATS-style match score: ${Math.round(total)} out of 100`) })).toBeVisible()
    await expect(page.getByText(/not the score of any real applicant tracking system/)).toBeVisible()

    // The posting names a degree, and the fixture resume has a completed bachelor's degree.
    await expect(table.getByText(/bachelor's degree/i)).toBeVisible()
    // Kubernetes and AWS sit under "Nice to have" and must be weighted as optional.
    await expect(page.getByText(/nice-to-have skill\(s\) count at half weight/)).toBeVisible()
  })

  test('the skill table filters and the job description is highlighted', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    const analysis = await createAnalysis(request, account, resume.id)
    await signIn(page, account)
    await page.goto(`/analyses/${analysis.id}`)

    await page.getByRole('tab', { name: 'Missing' }).click()
    const missing = analysis.breakdown.missing_skills as string[]
    await expect(page.locator('table', { hasText: 'In resume' }).locator('tbody tr')).toHaveCount(missing.length)
    expect(missing).toEqual(expect.arrayContaining(['Kubernetes', 'AWS']))

    const highlighted = await page.locator('section', { hasText: 'Job description with your skills highlighted' }).locator('mark').allInnerTexts()
    expect(highlighted.length).toBeGreaterThan(5)
    expect(highlighted.join(' ')).toContain('Python')
  })

  test('the PDF report matches what is on screen', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    const analysis = await createAnalysis(request, account, resume.id)
    await signIn(page, account)
    await page.goto(`/analyses/${analysis.id}`)

    const [download] = await Promise.all([page.waitForEvent('download'), page.getByRole('button', { name: 'Download report' }).click()])
    expect(download.suggestedFilename()).toBe('careerlens-report-Backend-Developer.pdf')
    const chunks: Buffer[] = []
    for await (const chunk of await download.createReadStream()) chunks.push(chunk as Buffer)
    const text = pdfText(Buffer.concat(chunks))

    expect(text).toContain(analysis.overall_score.toFixed(1))
    for (const part of ['ATS-style match score', 'Required keywords', 'Education relevance', 'Resume: jane-doe-resume.pdf']) {
      expect(text).toContain(part)
    }
    for (const skill of analysis.breakdown.missing_skills as string[]) expect(text).toContain(skill)
  })

  test('re-running and deleting an analysis', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    const analysis = await createAnalysis(request, account, resume.id)
    await signIn(page, account)
    await page.goto(`/analyses/${analysis.id}`)

    await page.getByRole('button', { name: 'Re-run' }).click()
    await expect(page.getByRole('img', { name: new RegExp(`^ATS-style match score: ${Math.round(analysis.overall_score)}`) })).toBeVisible()

    page.once('dialog', (dialog) => dialog.accept())
    await page.getByRole('button', { name: 'Delete' }).click()
    await expect(page).toHaveURL(/\/$/)
    await expect(page.getByText('No analyses yet.')).toBeVisible()
    expect((await request.get(`${API}/analyses/${analysis.id}`, { headers: account.auth })).status()).toBe(404)
  })
})

test.describe('when the AI is not available', () => {
  // The e2e backend runs without a Gemini key, so every AI feature must fail politely.
  test('recommendations, chat and the optimizer explain the problem and the page keeps working', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    const analysis = await createAnalysis(request, account, resume.id)
    await signIn(page, account)
    await page.goto(`/analyses/${analysis.id}`)

    await page.getByRole('button', { name: 'Generate recommendations' }).click()
    await expect(page.getByRole('alert')).toContainText('AI features are not configured')

    await page.getByRole('button', { name: 'What should I learn first for this job?' }).click()
    await expect(page.getByRole('alert').last()).toContainText('AI features are not configured')
    await expect(page.getByLabel('Your question')).toHaveValue('')

    await page.goto(`/analyses/${analysis.id}/optimize`)
    await page.getByRole('button', { name: 'Generate optimized resume' }).click()
    await expect(page.getByRole('alert')).toContainText('AI features are not configured')

    await page.goto(`/analyses/${analysis.id}`)
    await expect(page.getByText('How the ATS-style score is built')).toBeVisible()
  })
})

test.describe('resume quality check', () => {
  test('shows a checklist score and a timeline', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    await signIn(page, account)
    await page.goto(`/resumes/${resume.id}/report`)

    await expect(page.getByRole('heading', { name: 'Resume quality check' })).toBeVisible()
    await expect(page.getByText(/not a real ATS score/)).toBeVisible()
    await expect(page.locator('article')).toHaveCount(9)
    await expect(page.getByRole('heading', { name: 'Career timeline' })).toBeVisible()
    await expect(page.locator('div[title$="months"], div[title$="month"]')).not.toHaveCount(0)
  })
})
