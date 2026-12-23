import type { ReactNode } from 'react'

const STYLES = {
  error: 'border-red-200 bg-red-50 text-red-800',
  info: 'border-sky-200 bg-sky-50 text-sky-800',
  warning: 'border-amber-200 bg-amber-50 text-amber-800',
} as const

export default function Alert({
  kind = 'error',
  children,
}: {
  kind?: keyof typeof STYLES
  children: ReactNode
}) {
  return (
    <div
      role={kind === 'error' ? 'alert' : 'status'}
      className={`rounded-lg border px-4 py-3 text-sm ${STYLES[kind]}`}
    >
      {children}
    </div>
  )
}
