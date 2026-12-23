import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { formatDate } from '../../lib/format'
import { scoreColor } from '../../lib/score'
import type { AnalysisRow } from '../../lib/types'
import SkillChips from '../SkillChips'

type ScoreRange = 'all' | 'high' | 'mid' | 'low'
type SortKey = 'newest' | 'oldest' | 'highest' | 'lowest'

const PAGE_SIZE = 8

const RANGE_TEST: Record<ScoreRange, (score: number) => boolean> = {
  all: () => true,
  high: (score) => score >= 70,
  mid: (score) => score >= 45 && score < 70,
  low: (score) => score < 45,
}

const SORTERS: Record<SortKey, (a: AnalysisRow, b: AnalysisRow) => number> = {
  newest: (a, b) => b.created_at.localeCompare(a.created_at),
  oldest: (a, b) => a.created_at.localeCompare(b.created_at),
  highest: (a, b) => b.overall_score - a.overall_score,
  lowest: (a, b) => a.overall_score - b.overall_score,
}

const selectClass =
  'rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm text-slate-700'

export default function AnalysesTable({
  rows,
  onDelete,
}: {
  rows: AnalysisRow[]
  onDelete: (row: AnalysisRow) => void
}) {
  const [query, setQuery] = useState('')
  const [resumeId, setResumeId] = useState('all')
  const [range, setRange] = useState<ScoreRange>('all')
  const [sort, setSort] = useState<SortKey>('newest')
  const [visible, setVisible] = useState(PAGE_SIZE)

  const resumes = useMemo(() => {
    const seen = new Map<string, string>()
    rows.forEach((row) => seen.set(row.resume_id, row.resume_filename))
    return [...seen.entries()]
  }, [rows])

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return rows
      .filter((row) => RANGE_TEST[range](row.overall_score))
      .filter((row) => resumeId === 'all' || row.resume_id === resumeId)
      .filter((row) => needle === '' || (row.job_title ?? '').toLowerCase().includes(needle))
      .sort(SORTERS[sort])
  }, [rows, query, resumeId, range, sort])

  const resetPaging = () => setVisible(PAGE_SIZE)

  return (
    <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-sm font-semibold text-slate-800">
          All analyses <span className="font-normal text-slate-500">({filtered.length})</span>
        </h2>
        <div className="flex flex-wrap items-center gap-2">
          <input
            type="search"
            aria-label="Search by job title"
            placeholder="Search job title"
            value={query}
            onChange={(event) => {
              setQuery(event.target.value)
              resetPaging()
            }}
            className="w-44 rounded-md border border-slate-300 px-3 py-1.5 text-sm"
          />
          <select
            aria-label="Filter by resume"
            value={resumeId}
            onChange={(event) => {
              setResumeId(event.target.value)
              resetPaging()
            }}
            className={selectClass}
          >
            <option value="all">All resumes</option>
            {resumes.map(([id, name]) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by score"
            value={range}
            onChange={(event) => {
              setRange(event.target.value as ScoreRange)
              resetPaging()
            }}
            className={selectClass}
          >
            <option value="all">Any score</option>
            <option value="high">70 and above</option>
            <option value="mid">45 to 69</option>
            <option value="low">Below 45</option>
          </select>
          <select
            aria-label="Sort analyses"
            value={sort}
            onChange={(event) => setSort(event.target.value as SortKey)}
            className={selectClass}
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="highest">Highest score</option>
            <option value="lowest">Lowest score</option>
          </select>
        </div>
      </div>

      {filtered.length === 0 ? (
        <p className="py-6 text-center text-sm text-slate-500">
          No analyses match these filters.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[600px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="py-2 pr-4 font-medium">Role</th>
                <th className="py-2 pr-4 font-medium">Score</th>
                <th className="py-2 pr-4 font-medium">Skills</th>
                <th className="py-2 pr-4 font-medium">Matched skills</th>
                <th className="py-2 text-right font-medium">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.slice(0, visible).map((row) => (
                <tr key={row.id} className="align-top">
                  <td className="py-3 pr-4">
                    <Link
                      to={`/analyses/${row.id}`}
                      className="font-medium text-slate-900 hover:text-indigo-600"
                    >
                      {row.job_title || 'Untitled role'}
                    </Link>
                    <p className="text-xs text-slate-500">
                      {row.resume_filename} · {formatDate(row.created_at)}
                      {row.has_recommendations && (
                        <span className="ml-2 whitespace-nowrap rounded bg-indigo-50 px-1.5 py-0.5 text-indigo-700">
                          AI tips
                        </span>
                      )}
                    </p>
                  </td>
                  <td className="py-3 pr-4">
                    <span
                      className="rounded-full px-3 py-1 text-xs font-semibold text-white"
                      style={{ backgroundColor: scoreColor(row.overall_score) }}
                    >
                      {row.overall_score.toFixed(1)}
                    </span>
                  </td>
                  <td className="whitespace-nowrap py-3 pr-4 text-slate-600">
                    {row.required_count === 0
                      ? 'n/a'
                      : `${row.matched_count}/${row.required_count}`}
                  </td>
                  <td className="py-3 pr-4">
                    <SkillChips skills={row.matched_skills} tone="good" emptyText="None" />
                  </td>
                  <td className="whitespace-nowrap py-3 text-right">
                    <Link
                      to={`/analyses/${row.id}`}
                      className="rounded-md px-2 py-1 text-indigo-600 hover:bg-indigo-50"
                    >
                      View
                    </Link>
                    <button
                      type="button"
                      onClick={() => onDelete(row)}
                      className="ml-1 rounded-md px-2 py-1 text-red-600 hover:bg-red-50"
                    >
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {filtered.length > visible && (
        <div className="text-center">
          <button
            type="button"
            onClick={() => setVisible((count) => count + PAGE_SIZE)}
            className="rounded-md border border-slate-300 px-4 py-1.5 text-sm text-slate-700 hover:bg-slate-50"
          >
            Show more
          </button>
        </div>
      )}
    </section>
  )
}
