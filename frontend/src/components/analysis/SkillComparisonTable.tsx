import { useState } from 'react'
import type { SkillRow, SkillStatus } from '../../lib/types'

type Filter = 'all' | SkillStatus

const FILTERS: { key: Filter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'missing', label: 'Missing' },
  { key: 'matched', label: 'Matched' },
  { key: 'unrequired', label: 'Not required' },
]

const STATUS_STYLE: Record<SkillStatus, string> = {
  matched: 'bg-green-50 text-green-800 ring-green-200',
  missing: 'bg-red-50 text-red-800 ring-red-200',
  unrequired: 'bg-slate-100 text-slate-700 ring-slate-200',
}

const STATUS_LABEL: Record<SkillStatus, string> = {
  matched: 'Matched',
  missing: 'Missing',
  unrequired: 'Not required',
}

const INITIAL_ROWS = 12

export default function SkillComparisonTable({ rows }: { rows: SkillRow[] }) {
  const [filter, setFilter] = useState<Filter>('all')
  const [copied, setCopied] = useState(false)
  const [showAll, setShowAll] = useState(false)

  const filtered = rows.filter((row) => filter === 'all' || row.status === filter)
  const visible = showAll ? filtered : filtered.slice(0, INITIAL_ROWS)
  const missing = rows.filter((row) => row.status === 'missing').map((row) => row.skill)

  const copyMissing = async () => {
    try {
      await navigator.clipboard.writeText(missing.join(', '))
      setCopied(true)
      window.setTimeout(() => setCopied(false), 2000)
    } catch {
      setCopied(false)
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1" role="tablist" aria-label="Filter skills">
          {FILTERS.map(({ key, label }) => (
            <button
              key={key}
              type="button"
              role="tab"
              aria-selected={filter === key}
              onClick={() => {
                setFilter(key)
                setShowAll(false)
              }}
              className={`rounded-md px-3 py-1.5 text-sm font-medium ${
                filter === key
                  ? 'bg-indigo-50 text-indigo-700'
                  : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={copyMissing}
          disabled={missing.length === 0}
          className="rounded-md border border-slate-300 px-3 py-1.5 text-sm text-slate-700 hover:bg-slate-100 disabled:opacity-50"
        >
          {copied ? 'Copied' : 'Copy missing skills'}
        </button>
      </div>

      {visible.length === 0 ? (
        <p className="py-4 text-center text-sm text-slate-500">No skills in this group.</p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[480px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="py-2 pr-4 font-medium">Skill</th>
                <th className="py-2 pr-4 font-medium">Category</th>
                <th className="py-2 pr-4 text-center font-medium">In resume</th>
                <th className="py-2 pr-4 text-center font-medium">In job</th>
                <th className="py-2 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {visible.map((row) => (
                <tr key={`${row.status}-${row.skill}`}>
                  <td className="py-2.5 pr-4 font-medium text-slate-800">{row.skill}</td>
                  <td className="py-2.5 pr-4 text-slate-600">{row.category}</td>
                  <td className="py-2.5 pr-4 text-center text-slate-700">
                    {row.resume_count === 0 && row.job_count > 0 ? (
                      <span aria-label="not in resume" className="font-semibold text-red-600">
                        ✕
                      </span>
                    ) : (
                      row.resume_count
                    )}
                  </td>
                  <td className="py-2.5 pr-4 text-center text-slate-700">{row.job_count}</td>
                  <td className="py-2.5">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-medium ring-1 ring-inset ${STATUS_STYLE[row.status]}`}
                    >
                      {STATUS_LABEL[row.status]}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {filtered.length > INITIAL_ROWS && (
        <div className="text-center">
          <button
            type="button"
            onClick={() => setShowAll((value) => !value)}
            className="rounded-md border border-slate-300 px-4 py-1.5 text-sm text-slate-700 hover:bg-slate-100"
          >
            {showAll ? 'Show fewer' : `Show all ${filtered.length}`}
          </button>
        </div>
      )}
    </div>
  )
}
