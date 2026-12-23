import { createAccount, deleteAccount, expect, PASSWORD, test } from './helpers'
import type { Page } from '@playwright/test'

const freshEmail = () => `e2e-ui-${Date.now()}-${Math.random().toString(36).slice(2, 7)}@example.com`

async function register(page: Page, email: string, name = 'UI Tester') {
  await page.goto('/register')
  await page.getByLabel(/Full name/).fill(name)
  await page.getByLabel('Email').fill(email)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign up' }).click()
}

test.describe('signing up and in', () => {
  test('a visitor is sent to the login page', async ({ page }) => {
    await page.goto('/')
    await expect(page).toHaveURL(/\/login$/)
    await page.goto('/applications')
    await expect(page).toHaveURL(/\/login$/)
  })

  test('registering signs the user in, and logging out and in again works', async ({ page, request }) => {
    const email = freshEmail()
    await register(page, email)

    await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
    await expect(page.getByText('No analyses yet.')).toBeVisible()
    await expect(page.getByText('UI Tester')).toBeVisible()

    await page.getByRole('button', { name: 'Log out' }).click()
    await expect(page).toHaveURL(/\/login$/)

    await page.getByLabel('Email').fill(email.toUpperCase())
    await page.getByLabel('Password').fill(PASSWORD)
    await page.getByRole('button', { name: 'Log in' }).click()
    await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()

    const token = await page.evaluate(() => localStorage.getItem('careerlens_token'))
    await request.delete('http://localhost:8100/auth/me', {
      headers: { Authorization: `Bearer ${token}` },
      data: { password: PASSWORD },
    })
  })

  test('the session survives a reload and ends on logout', async ({ page, account }) => {
    await page.goto('/login')
    await page.getByLabel('Email').fill(account.email)
    await page.getByLabel('Password').fill(account.password)
    await page.getByRole('button', { name: 'Log in' }).click()
    await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()

    await page.reload()
    await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()

    await page.getByRole('button', { name: 'Log out' }).click()
    await page.goto('/resumes')
    await expect(page).toHaveURL(/\/login$/)
    expect(await page.evaluate(() => localStorage.getItem('careerlens_token'))).toBeNull()
  })

  test('a wrong password shows the server message without revealing whether the email exists', async ({ page, account }) => {
    await page.goto('/login')
    await page.getByLabel('Email').fill(account.email)
    await page.getByLabel('Password').fill('not-the-password')
    await page.getByRole('button', { name: 'Log in' }).click()
    const wrong = await page.getByRole('alert').innerText()

    await page.getByLabel('Email').fill('nobody-here@example.com')
    await page.getByRole('button', { name: 'Log in' }).click()
    await expect(page.getByRole('alert')).toHaveText(wrong)
    expect(wrong).toMatch(/incorrect email or password/i)
  })

  test('short passwords and duplicate emails are explained', async ({ page, account }) => {
    await page.goto('/register')
    await page.getByLabel('Email').fill(freshEmail())
    await page.getByLabel('Password').fill('short')
    await page.getByRole('button', { name: 'Sign up' }).click()
    // the browser's own minlength validation stops the form before it is sent
    await expect(page).toHaveURL(/\/register$/)

    await page.getByLabel('Email').fill(account.email)
    await page.getByLabel('Password').fill(PASSWORD)
    await page.getByRole('button', { name: 'Sign up' }).click()
    await expect(page.getByRole('alert')).toContainText('already exists')
  })
})

test.describe('account deletion', () => {
  test('deleting an account removes access and every token stops working', async ({ request }) => {
    const account = await createAccount(request)
    const me = await request.get('http://localhost:8100/auth/me', { headers: account.auth })
    expect(me.status()).toBe(200)

    const refused = await request.delete('http://localhost:8100/auth/me', { headers: account.auth, data: { password: 'wrong-password' } })
    expect(refused.status()).toBe(403)
    expect((await request.get('http://localhost:8100/auth/me', { headers: account.auth })).status()).toBe(200)

    await deleteAccount(request, account)
    expect((await request.get('http://localhost:8100/auth/me', { headers: account.auth })).status()).toBe(401)
    const login = await request.post('http://localhost:8100/auth/login', { form: { username: account.email, password: account.password } })
    expect(login.status()).toBe(401)
  })
})
