/**
 * Reproducible README screenshots.
 *
 * Creates a throwaway fictional account ("Jane Doe", example.com address), fills it with the
 * fixture resume and job posting, takes light and dark screenshots of the main screens into
 * docs/screenshots, and deletes the account again (also when something fails).
 *
 * Needs a running API and web app. By default it uses the development servers:
 *   API_URL=http://localhost:8000   WEB_URL=http://localhost:5173
 * The AI screens (feedback, chat, optimizer) need GEMINI_API_KEY in the backend's environment.
 * Without it those steps are skipped and the screenshots are simply not produced.
 *
 *   cd e2e && npm run screenshots
 */
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { chromium } from '@playwright/test'

const here = path.dirname(fileURLToPath(import.meta.url))
const FIXTURES = path.join(here, '..', 'fixtures')
const OUT = path.join(here, '..', '..', 'docs', 'screenshots')
const API = process.env.API_URL ?? 'http://localhost:8000'
const WEB = process.env.WEB_URL ?? 'http://localhost:5173'
const PASSWORD = 'Demo-Password-123'
const EMAIL = `jane.doe.demo.${Date.now()}@example.com`

fs.mkdirSync(OUT, { recursive: true })

async function api(method, route, { token, json, form, body } = {}) {
  const headers = {}
  if (token) headers.Authorization = `Bearer ${token}`
  let payload = body
  if (json) {
    headers['Content-Type'] = 'application/json'
    payload = JSON.stringify(json)
  }
  if (form) payload = form
  const response = await fetch(`${API}${route}`, { method, headers, body: payload })
  const text = await response.text()
  let data = null
  try {
    data = text ? JSON.parse(text) : null
  } catch {
    data = text
  }
  return { status: response.status, data }
}

async function main() {
  const created = await api('POST', '/auth/register', { json: { email: EMAIL, password: PASSWORD, full_name: 'Jane Doe' } })
  if (created.status !== 201) throw new Error(`register failed: ${created.status} ${JSON.stringify(created.data)}`)
  let token = null
  try {
    const login = await fetch(`${API}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body: new URLSearchParams({ username: EMAIL, password: PASSWORD }),
    })
    token = (await login.json()).access_token

    const upload = new FormData()
    upload.append('file', new Blob([fs.readFileSync(path.join(FIXTURES, 'jane-doe-resume.pdf'))], { type: 'application/pdf' }), 'jane-doe-resume.pdf')
    const resume = (await api('POST', '/resumes/upload', { token, body: upload })).data

    const mainPosting = fs.readFileSync(path.join(FIXTURES, 'demo-job-posting.txt'), 'utf8')
    const shortPosting = fs.readFileSync(path.join(FIXTURES, 'job-posting.txt'), 'utf8')
    const analysis = (await api('POST', '/analyses', { token, json: { resume_id: resume.id, job_title: 'Backend Engineer', job_description: mainPosting } })).data
    const second = (await api('POST', '/analyses', { token, json: { resume_id: resume.id, job_title: 'Backend Developer', job_description: shortPosting } })).data

    const jobs = [
      ['Northwind Example Ltd', 'Backend Engineer', 'interview', analysis.id],
      ['Contoso Example Inc', 'Backend Developer', 'applied', second.id],
      ['Fabrikam Example', 'Python Developer', 'saved', null],
      ['Litware Example', 'API Engineer', 'applied', null],
      ['Adventure Example Co', 'Software Engineer', 'rejected', null],
    ]
    for (const [company, role_title, status, analysis_id] of jobs) {
      await api('POST', '/applications', { token, json: { company, role_title, status, analysis_id, notes: '' } })
    }

    // AI screens use the real Gemini API; skip quietly when the backend has no key.
    const ai = await api('POST', `/analyses/${analysis.id}/recommendations`, { token })
    const aiWorks = ai.status === 200
    let optimizerWorks = false
    if (!aiWorks) console.log(`AI feedback unavailable (HTTP ${ai.status}); AI screenshots will be skipped`)
    if (aiWorks) {
      const chat = await api('POST', `/analyses/${analysis.id}/chat`, { token, json: { message: 'Which missing skill should I learn first for this role?' } })
      if (chat.status !== 200) console.log(`chat unavailable (HTTP ${chat.status})`)
      // The model occasionally returns a draft the verifier rejects or is briefly overloaded.
      for (let attempt = 1; attempt <= 3 && !optimizerWorks; attempt++) {
        const optimized = await api('POST', `/analyses/${analysis.id}/optimized`, { token })
        optimizerWorks = optimized.status === 200
        if (!optimizerWorks) console.log(`optimizer attempt ${attempt} failed (HTTP ${optimized.status}): ${JSON.stringify(optimized.data)}`)
      }
    }

    // channel 'chromium' is the full browser in new headless mode; it has the built-in PDF viewer
    // that the optimizer preview needs (the default headless shell would show a blank panel).
    const browser = await chromium.launch({ channel: 'chromium' })
    const shots = []
    for (const theme of ['light', 'dark']) {
      const context = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1, colorScheme: theme })
      await context.addInitScript(([t, chosen]) => {
        localStorage.setItem('careerlens_token', t)
        localStorage.setItem('careerlens_theme', chosen)
      }, [token, theme])
      const page = await context.newPage()
      const capture = async (name, route, { fullPage = false, ready, before, settle = 1500 } = {}) => {
        await page.goto(`${WEB}${route}`)
        await page.waitForLoadState('networkidle')
        if (ready) await page.locator(ready).first().waitFor({ timeout: 20000 })
        if (before) await before()
        await page.waitForTimeout(settle) // let chart animations and the PDF viewer finish
        const file = path.join(OUT, `${name}-${theme}.png`)
        await page.screenshot({ path: file, fullPage })
        shots.push(file)
        console.log('saved', path.relative(path.join(here, '..', '..'), file))
      }
      await capture('dashboard', '/')
      await capture('analysis', `/analyses/${analysis.id}`)
      await capture('analysis-full', `/analyses/${analysis.id}`, { fullPage: true })
      await capture('applications', '/applications')
      await capture('resume-quality', `/resumes/${resume.id}/report`)
      await capture('resumes', '/resumes')
      if (optimizerWorks) await capture('optimizer', `/analyses/${analysis.id}/optimize`, {
        ready: 'iframe',
        settle: 4000,
        before: () => page.getByRole('tab', { name: 'Experience' }).click(),
      })
      await context.close()
    }
    await browser.close()
  } finally {
    if (token) {
      const removed = await api('DELETE', '/auth/me', { token, json: { password: PASSWORD } })
      console.log(removed.status === 204 ? 'demo account deleted' : `WARNING: demo account NOT deleted (HTTP ${removed.status}): ${EMAIL}`)
    }
  }
}

main().catch((error) => {
  console.error(error)
  process.exit(1)
})
