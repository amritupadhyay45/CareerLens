import { Link } from 'react-router-dom'
import { scoreColor } from '../../lib/score'
import type { ResumePerformance } from '../../lib/types'

export default function ResumePerformanceList({ items }: { items: ResumePerformance[] }) {
  if (items.length === 0) {
    return <p className="text-sm text-slate-500">No resumes uploaded.</p>
  }

  return (
    <ul className="space-y-3">
      {items.map((item) => (
        <li key={item.resume_id} className="space-y-1">
          <div className="flex items-center justify-between gap-2 text-sm">
            <Link
              to={`/analyses/new?resume=${item.resume_id}`}
              className="truncate font-medium text-slate-800 hover:text-indigo-600"
              title="Start an analysis with this resume"
            >
              {item.filename}
            </Link>
            <span className="shrink-0 text-xs text-slate-500">
              {item.average_score === null
                ? 'No analyses'
                : `avg ${item.average_score.toFixed(1)} · ${item.analyses_count} run${
                    item.analyses_count === 1 ? '' : 's'
                  }`}
            </span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-slate-100">
            <div
              className="h-full rounded-full"
              style={{
                width: `${item.average_score ?? 0}%`,
                backgroundColor: scoreColor(item.average_score ?? 0),
              }}
            />
          </div>
        </li>
      ))}
    </ul>
  )
}
