import { useEffect, useState } from 'react'
import { api } from './lib/api'

type HealthStatus = 'checking' | 'online' | 'offline'

function App() {
  const [status, setStatus] = useState<HealthStatus>('checking')

  useEffect(() => {
    let isMounted = true

    api
      .get('/health')
      .then(() => {
        if (isMounted) setStatus('online')
      })
      .catch(() => {
        if (isMounted) setStatus('offline')
      })

    return () => {
      isMounted = false
    }
  }, [])

  return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50">
      <div className="rounded-xl border border-slate-200 bg-white p-8 shadow-sm text-center space-y-4">
        <h1 className="text-2xl font-semibold text-slate-900">CareerLens</h1>
        <p className="text-slate-500">AI-Powered Resume Intelligence Platform</p>
        <div className="flex items-center justify-center gap-2">
          <span
            className={`h-2.5 w-2.5 rounded-full ${
              status === 'online'
                ? 'bg-green-500'
                : status === 'offline'
                  ? 'bg-red-500'
                  : 'bg-yellow-400 animate-pulse'
            }`}
          />
          <span className="text-sm font-medium text-slate-700">
            Backend status: {status}
          </span>
        </div>
      </div>
    </div>
  )
}

export default App
