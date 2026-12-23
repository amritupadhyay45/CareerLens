import { API, createAnalysis, expect, JOB_POSTING, signIn, test, uploadResume } from './helpers'

test.describe('what the browser does with bad tokens', () => {
  test('a tampered token signs the user out instead of showing an error page', async ({ page, account }) => {
    await page.addInitScript((token) => localStorage.setItem('careerlens_token', token + 'tampered'), account.token)
    await page.goto('/')
    await expect(page).toHaveURL(/\/login$/)
    expect(await page.evaluate(() => localStorage.getItem('careerlens_token'))).toBeNull()
  })

  test('a session that expires mid-use sends the user to the login page', async ({ page, account }) => {
    await signIn(page, account)
    await page.goto('/')
    await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()

    await page.evaluate(() => localStorage.setItem('careerlens_token', 'expired.or.invalid'))
    await page.getByRole('link', { name: 'My resumes' }).click()
    await expect(page).toHaveURL(/\/login$/)
  })
})

test.describe('hostile text is displayed, never executed', () => {
  const payload = '<img src=x onerror="window.__pwned=1"><script>window.__pwned=2</script>'

  test('in job titles, company names and notes', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    const analysis = await createAnalysis(request, account, resume.id, `Dev ${payload}`)
    await request.post(`${API}/applications`, {
      headers: account.auth,
      data: { company: payload, role_title: payload, notes: payload, analysis_id: analysis.id },
    })

    await signIn(page, account)
    for (const path of ['/', `/analyses/${analysis.id}`, '/applications']) {
      await page.goto(path)
      await page.waitForLoadState('networkidle')
      expect(await page.evaluate(() => (window as unknown as { __pwned?: number }).__pwned), path).toBeUndefined()
      await expect(page.locator('main img, main script')).toHaveCount(0)
    }
    await page.goto('/applications')
    await expect(page.getByRole('heading', { name: payload })).toBeVisible()
  })

  test('in the job description shown with highlights', async ({ page, request, account }) => {
    const resume = await uploadResume(request, account)
    const analysis = await createAnalysis(request, account, resume.id, 'Backend', `${JOB_POSTING}\n${payload} Python`)
    await signIn(page, account)
    await page.goto(`/analyses/${analysis.id}`)
    await expect(page.getByText('Job description with your skills highlighted')).toBeVisible()
    expect(await page.evaluate(() => (window as unknown as { __pwned?: number }).__pwned)).toBeUndefined()
    await expect(page.locator('main img')).toHaveCount(0)
  })
})

test.describe('API hardening visible from outside', () => {
  test('API responses carry the security headers', async ({ request }) => {
    const response = await request.get(`${API}/health`)
    expect(response.headers()['x-content-type-options']).toBe('nosniff')
    expect(response.headers()['x-frame-options']).toBe('DENY')
    expect(response.headers()['content-security-policy']).toContain("default-src 'none'")
    expect(response.headers()['cache-control']).toBe('no-store')
  })

  test('another origin gets no CORS permission', async ({ request }) => {
    const response = await request.get(`${API}/health`, { headers: { Origin: 'https://evil.example.net' } })
    expect(response.headers()['access-control-allow-origin']).toBeUndefined()
  })

  test('a user cannot read another user\'s analysis', async ({ request, account }) => {
    const resume = await uploadResume(request, account)
    const analysis = await createAnalysis(request, account, resume.id)
    const intruder = await request.post(`${API}/auth/register`, { data: { email: `intruder-${Date.now()}@example.com`, password: 'e2e-Password-123' } })
    expect(intruder.status()).toBe(201)
    const login = await request.post(`${API}/auth/login`, { form: { username: (await intruder.json()).email, password: 'e2e-Password-123' } })
    const headers = { Authorization: `Bearer ${(await login.json()).access_token}` }

    for (const path of [`/analyses/${analysis.id}`, `/analyses/${analysis.id}/report.pdf`, `/analyses/${analysis.id}/chat`, `/resumes/${resume.id}`]) {
      expect((await request.get(`${API}${path}`, { headers })).status(), path).toBe(404)
    }
    await request.delete(`${API}/auth/me`, { headers, data: { password: 'e2e-Password-123' } })
  })
})
