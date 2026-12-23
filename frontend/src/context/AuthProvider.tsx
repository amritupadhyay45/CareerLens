import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { LOGOUT_EVENT, api, tokenStorage } from '../lib/api'
import { AuthContext } from '../lib/auth-context'
import type { AuthContextValue } from '../lib/auth-context'
import type { User } from '../lib/types'

export default function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(() => tokenStorage.get() !== null)

  useEffect(() => {
    if (tokenStorage.get() === null) return

    let active = true
    api
      .get<User>('/auth/me')
      .then((response) => {
        if (active) setUser(response.data)
      })
      .catch(() => tokenStorage.clear())
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const handleLogout = () => setUser(null)
    window.addEventListener(LOGOUT_EVENT, handleLogout)
    return () => window.removeEventListener(LOGOUT_EVENT, handleLogout)
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const form = new URLSearchParams({ username: email, password })
    const { data } = await api.post<{ access_token: string }>('/auth/login', form)
    tokenStorage.set(data.access_token)
    const me = await api.get<User>('/auth/me')
    setUser(me.data)
  }, [])

  const register = useCallback(
    async (email: string, password: string, fullName: string) => {
      await api.post('/auth/register', {
        email,
        password,
        full_name: fullName || null,
      })
      await login(email, password)
    },
    [login],
  )

  const logout = useCallback(() => {
    tokenStorage.clear()
    setUser(null)
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({ user, loading, login, register, logout }),
    [user, loading, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
