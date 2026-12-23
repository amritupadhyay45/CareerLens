import fs from 'node:fs'
import path from 'node:path'
import { expect, test as base } from '@playwright/test'
import type { APIRequestContext, Page } from '@playwright/test'

export const API = 'http://localhost:8100'
export const PASSWORD = 'e2e-Password-123'
export const FIXTURES = path.join(__dirname, '..', 'fixtures')
export const RESUME_PDF = path.join(FIXTURES, 'jane-doe-resume.pdf')
export const JOB_POSTING = fs.readFileSync(path.join(FIXTURES, 'job-posting.txt'), 'utf8')

export interface Account {
  email: string
  password: string
  token: string
  auth: { Authorization: string }
}

let counter = 0
const uniqueEmail = () => `e2e-${Date.now()}-${counter++}-${Math.random().toString(36).slice(2, 8)}@example.com`

export async function createAccount(request: APIRequestContext, fullName = 'E2E Tester'): Promise<Account> {
  const email = uniqueEmail()
  const created = await request.post(`${API}/auth/register`, { data: { email, password: PASSWORD, full_name: fullName } })
  expect(created.status(), await created.text()).toBe(201)
  const login = await request.post(`${API}/auth/login`, { form: { username: email, password: PASSWORD } })
  const { access_token: token } = await login.json()
  return { email, password: PASSWORD, token, auth: { Authorization: `Bearer ${token}` } }
}

export async function deleteAccount(request: APIRequestContext, account: Account): Promise<void> {
  await request.delete(`${API}/auth/me`, { headers: account.auth, data: { password: account.password } })
}

export async function uploadResume(request: APIRequestContext, account: Account): Promise<{ id: string }> {
  const response = await request.post(`${API}/resumes/upload`, {
    headers: account.auth,
    multipart: { file: { name: 'jane-doe-resume.pdf', mimeType: 'application/pdf', buffer: fs.readFileSync(RESUME_PDF) } },
  })
  expect(response.status(), await response.text()).toBe(201)
  return response.json()
}

export async function createAnalysis(
  request: APIRequestContext,
  account: Account,
  resumeId: string,
  jobTitle = 'Backend Developer',
  jobDescription = JOB_POSTING,
) {
  const response = await request.post(`${API}/analyses`, {
    headers: account.auth,
    data: { resume_id: resumeId, job_title: jobTitle, job_description: jobDescription },
  })
  expect(response.status(), await response.text()).toBe(201)
  return response.json()
}

/** Starts the page already signed in, without going through the login form. */
export async function signIn(page: Page, account: Account, theme?: 'light' | 'dark'): Promise<void> {
  await page.addInitScript(
    ([token, chosen]) => {
      localStorage.setItem('careerlens_token', token as string)
      if (chosen) localStorage.setItem('careerlens_theme', chosen as string)
    },
    [account.token, theme ?? ''],
  )
}

/** `account` is created before the test and deleted (with all its data) afterwards. */
export const test = base.extend<{ account: Account }>({
  account: async ({ request }, use) => {
    const account = await createAccount(request)
    await use(account)
    await deleteAccount(request, account)
  },
})

export { expect }

/** Extracts text from a PDF using pypdf from the backend virtualenv (override with E2E_PYTHON). */
export function pdfText(pdf: Buffer): string {
  const python = process.env.E2E_PYTHON ?? path.join(__dirname, '..', '..', 'backend', 'venv', 'bin', 'python')
  const { execFileSync } = require('node:child_process') as typeof import('node:child_process')
  const script = "import sys, io; from pypdf import PdfReader; r = PdfReader(io.BytesIO(sys.stdin.buffer.read())); print(' '.join(' '.join(p.extract_text().split()) for p in r.pages))"
  return execFileSync(python, ['-c', script], { input: pdf, maxBuffer: 20 * 1024 * 1024 }).toString()
}
