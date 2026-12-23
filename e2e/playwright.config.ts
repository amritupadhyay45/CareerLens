import path from 'node:path'
import { defineConfig, devices } from '@playwright/test'

const API_PORT = 8100
const WEB_PORT = 5174
const root = path.resolve(__dirname, '..')

/**
 * Starts its own backend (port 8100, dedicated `careerlens_e2e` database, no Gemini key,
 * generous rate limits) and frontend (port 5174), so it never touches development data
 * or spends AI quota. Set CI=true to always start fresh servers.
 */
export default defineConfig({
  testDir: './tests',
  timeout: 90_000,
  expect: { timeout: 15_000 },
  workers: 1,
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['github'], ['html', { open: 'never' }]] : [['list']],
  use: {
    baseURL: `http://localhost:${WEB_PORT}`,
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  webServer: [
    {
      command:
        '${E2E_PYTHON:-./venv/bin/python} -m alembic upgrade head && ' +
        `\${E2E_PYTHON:-./venv/bin/python} -m uvicorn app.main:app --port ${API_PORT}`,
      cwd: path.join(root, 'backend'),
      url: `http://localhost:${API_PORT}/health`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: {
        DATABASE_URL:
          process.env.E2E_DATABASE_URL ??
          'postgresql+psycopg://careerlens:careerlens@localhost:5432/careerlens_e2e',
        SECRET_KEY: 'e2e-only-secret-key-not-for-real-use-0123456789',
        ENVIRONMENT: 'development',
        CORS_ORIGINS: JSON.stringify([`http://localhost:${WEB_PORT}`]),
        UPLOAD_DIR: path.join(__dirname, '.e2e-uploads'),
        GEMINI_API_KEY: '',
        REGISTER_PER_IP_PER_HOUR: '1000',
        LOGIN_ATTEMPTS_PER_IP: '1000',
        LOGIN_FAILURES_PER_EMAIL_AND_IP: '1000',
        LOGIN_FAILURES_PER_EMAIL: '1000',
        UPLOAD_PER_USER_PER_HOUR: '1000',
        ANALYSIS_PER_USER_PER_HOUR: '1000',
      },
    },
    {
      command: `npm run dev -- --port ${WEB_PORT} --strictPort`,
      cwd: path.join(root, 'frontend'),
      url: `http://localhost:${WEB_PORT}`,
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
      env: { VITE_API_URL: `http://localhost:${API_PORT}` },
    },
  ],
})
