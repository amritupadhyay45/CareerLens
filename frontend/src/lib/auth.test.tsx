import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { AxiosError } from 'axios'
import type { AxiosAdapter, InternalAxiosRequestConfig } from 'axios'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import AuthProvider from '../context/AuthProvider'
import { useAuth } from '../hooks/useAuth'
import { LOGOUT_EVENT, api, tokenStorage } from './api'

const user = { id: 'u1', email: 'jane@example.com', full_name: 'Jane', is_active: true, created_at: '' }
type Handler = (config: InternalAxiosRequestConfig) => { status: number; data?: unknown }

const original = api.defaults.adapter
let seen: InternalAxiosRequestConfig[] = []

function respondWith(handler: Handler) {
  seen = []
  const adapter: AxiosAdapter = async (config) => {
    seen.push(config)
    const { status, data = {} } = handler(config)
    const response = { status, data, statusText: '', headers: {}, config }
    if (status >= 400) {
      throw new AxiosError('failed', String(status), config, null, response)
    }
    return response
  }
  api.defaults.adapter = adapter
}

beforeEach(() => {
  seen = []
})
afterEach(() => {
  api.defaults.adapter = original
})

describe('API client', () => {
  it('sends the saved token as a bearer header', async () => {
    tokenStorage.set('abc.def.ghi')
    respondWith(() => ({ status: 200 }))
    await api.get('/anything')
    expect(seen[0].headers.Authorization).toBe('Bearer abc.def.ghi')
  })

  it('sends no Authorization header when signed out', async () => {
    respondWith(() => ({ status: 200 }))
    await api.get('/anything')
    expect(seen[0].headers.Authorization).toBeUndefined()
  })

  it('clears the token and announces a logout when a signed-in request gets a 401', async () => {
    tokenStorage.set('expired')
    respondWith(() => ({ status: 401, data: { detail: 'Could not validate credentials' } }))
    const listener = vi.fn()
    window.addEventListener(LOGOUT_EVENT, listener)

    await expect(api.get('/auth/me')).rejects.toBeInstanceOf(AxiosError)

    expect(tokenStorage.get()).toBeNull()
    expect(listener).toHaveBeenCalledOnce()
    window.removeEventListener(LOGOUT_EVENT, listener)
  })

  it('does not treat a failed login attempt as an expired session', async () => {
    respondWith(() => ({ status: 401, data: { detail: 'Incorrect email or password' } }))
    const listener = vi.fn()
    window.addEventListener(LOGOUT_EVENT, listener)

    await expect(api.post('/auth/login', {})).rejects.toBeInstanceOf(AxiosError)

    expect(listener).not.toHaveBeenCalled()
    window.removeEventListener(LOGOUT_EVENT, listener)
  })

  it.each([403, 404, 422, 429, 500])('keeps the session on a %s', async (status) => {
    tokenStorage.set('still-good')
    respondWith(() => ({ status }))
    await expect(api.get('/x')).rejects.toBeInstanceOf(AxiosError)
    expect(tokenStorage.get()).toBe('still-good')
  })
})

function Probe() {
  const { user: current, loading, login, register, logout } = useAuth()
  return (
    <div>
      <p data-testid="state">{loading ? 'loading' : (current?.email ?? 'signed-out')}</p>
      <button onClick={() => void login('jane@example.com', 'supersecret123').catch(() => undefined)}>log in</button>
      <button onClick={() => void register('jane@example.com', 'supersecret123', 'Jane')}>register</button>
      <button onClick={logout}>log out</button>
    </div>
  )
}

const mount = () =>
  render(
    <AuthProvider>
      <Probe />
    </AuthProvider>,
  )

describe('AuthProvider', () => {
  it('starts signed out without calling the server when no token is saved', () => {
    respondWith(() => ({ status: 200, data: user }))
    mount()
    expect(screen.getByTestId('state')).toHaveTextContent('signed-out')
    expect(seen).toHaveLength(0)
  })

  it('restores the session from a saved token', async () => {
    tokenStorage.set('saved')
    respondWith(() => ({ status: 200, data: user }))
    mount()

    expect(screen.getByTestId('state')).toHaveTextContent('loading')
    await waitFor(() => expect(screen.getByTestId('state')).toHaveTextContent('jane@example.com'))
    expect(seen[0].url).toBe('/auth/me')
  })

  it('drops a saved token the server no longer accepts', async () => {
    tokenStorage.set('stale')
    respondWith(() => ({ status: 401 }))
    mount()

    await waitFor(() => expect(screen.getByTestId('state')).toHaveTextContent('signed-out'))
    expect(tokenStorage.get()).toBeNull()
  })

  it('logs in with the form-encoded fields the API expects, then loads the profile', async () => {
    respondWith((config) =>
      config.url === '/auth/login' ? { status: 200, data: { access_token: 'new-token', token_type: 'bearer' } } : { status: 200, data: user },
    )
    mount()
    await userEvent.setup().click(screen.getByRole('button', { name: 'log in' }))

    await waitFor(() => expect(screen.getByTestId('state')).toHaveTextContent('jane@example.com'))
    expect(tokenStorage.get()).toBe('new-token')
    const body = new URLSearchParams(String(seen[0].data))
    expect(body.get('username')).toBe('jane@example.com')
    expect(body.get('password')).toBe('supersecret123')
    expect(String(seen[0].headers['Content-Type'])).toContain('application/x-www-form-urlencoded')
    expect(seen[1].headers.Authorization).toBe('Bearer new-token')
  })

  it('stays signed out and keeps no token when the login is refused', async () => {
    respondWith(() => ({ status: 401, data: { detail: 'Incorrect email or password' } }))
    mount()
    await userEvent.setup().click(screen.getByRole('button', { name: 'log in' }))

    await waitFor(() => expect(seen).toHaveLength(1))
    expect(screen.getByTestId('state')).toHaveTextContent('signed-out')
    expect(tokenStorage.get()).toBeNull()
  })

  it('registers, then signs in', async () => {
    respondWith((config) => {
      if (config.url === '/auth/register') return { status: 201, data: user }
      if (config.url === '/auth/login') return { status: 200, data: { access_token: 'fresh' } }
      return { status: 200, data: user }
    })
    mount()
    await userEvent.setup().click(screen.getByRole('button', { name: 'register' }))

    await waitFor(() => expect(screen.getByTestId('state')).toHaveTextContent('jane@example.com'))
    expect(seen.map((c) => c.url)).toEqual(['/auth/register', '/auth/login', '/auth/me'])
    expect(JSON.parse(seen[0].data as string)).toEqual({ email: 'jane@example.com', password: 'supersecret123', full_name: 'Jane' })
  })

  it('logs out by clearing the token and the user', async () => {
    tokenStorage.set('saved')
    respondWith(() => ({ status: 200, data: user }))
    mount()
    await waitFor(() => expect(screen.getByTestId('state')).toHaveTextContent('jane@example.com'))

    await userEvent.setup().click(screen.getByRole('button', { name: 'log out' }))
    expect(screen.getByTestId('state')).toHaveTextContent('signed-out')
    expect(tokenStorage.get()).toBeNull()
  })

  it('signs out everywhere when any request reports an expired session', async () => {
    tokenStorage.set('saved')
    respondWith((config) => (config.url === '/auth/me' ? { status: 200, data: user } : { status: 401 }))
    mount()
    await waitFor(() => expect(screen.getByTestId('state')).toHaveTextContent('jane@example.com'))

    await act(async () => {
      await api.get('/analyses').catch(() => undefined)
    })
    expect(screen.getByTestId('state')).toHaveTextContent('signed-out')
  })
})
