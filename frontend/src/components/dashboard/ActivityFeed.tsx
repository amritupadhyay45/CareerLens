import { useState } from 'react'
import { formatRelative } from '../../lib/format'
import type { ActivityItem } from '../../lib/types'

const KIND_STYLE = {
  analysis: { label: 'Analysis', dot: 'bg-indigo-500' },
  resume: { label: 'Resume', dot: 'bg-emerald-500' },
} as const

export default function ActivityFeed({ items }: { items: ActivityItem[] }) {
  const [now] = useState(() => Date.now())

  if (items.length === 0) {
    return <p className="text-sm text-slate-500">No activity yet.</p>
  }

  return (
    <ol className="space-y-4">
      {items.map((item, index) => (
        <li key={`${item.kind}-${item.at}-${index}`} className="flex gap-3">
          <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${KIND_STYLE[item.kind].dot}`} />
          <div className="min-w-0">
            <p className="truncate text-sm font-medium text-slate-800">{item.title}</p>
            <p className="text-xs text-slate-500">
              {KIND_STYLE[item.kind].label}
              {item.detail ? ` · ${item.detail}` : ''} · {formatRelative(item.at, now)}
            </p>
          </div>
        </li>
      ))}
    </ol>
  )
}
