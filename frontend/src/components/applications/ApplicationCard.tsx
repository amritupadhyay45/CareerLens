import { Link } from 'react-router-dom'
import { STATUSES, safeHttpUrl } from '../../lib/applications'
import { formatDate } from '../../lib/format'
import { scoreColor } from '../../lib/score'
import type { Application, ApplicationStatus } from '../../lib/types'

export default function ApplicationCard({
  application,
  busy,
  onStatusChange,
  onEdit,
  onDelete,
}: {
  application: Application
  busy: boolean
  onStatusChange: (status: ApplicationStatus) => void
  onEdit: () => void
  onDelete: () => void
}) {
  const link = safeHttpUrl(application.job_url)

  return (
    <article className="min-w-0 space-y-2 break-words rounded-lg border border-slate-200 bg-white p-3 text-sm [overflow-wrap:anywhere]">
      <div>
        <h3 className="font-semibold text-slate-900">{application.company}</h3>
        <p className="text-slate-700">{application.role_title}</p>
      </div>

      <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-600">
        {application.applied_on && <span>Applied {formatDate(application.applied_on)}</span>}
        {application.analysis_id && application.analysis_score !== null && (
          <Link
            to={`/analyses/${application.analysis_id}`}
            title={application.analysis_title ?? 'Linked analysis'}
            className="rounded-full px-2 py-0.5 font-semibold text-white"
            style={{ backgroundColor: scoreColor(application.analysis_score) }}
          >
            Match {application.analysis_score.toFixed(0)}
          </Link>
        )}
        {link && (
          <a href={link} target="_blank" rel="noopener noreferrer" className="text-indigo-600 hover:underline">
            Job posting ↗
          </a>
        )}
      </p>

      {application.notes && (
        <p className="line-clamp-3 whitespace-pre-wrap text-xs text-slate-600">{application.notes}</p>
      )}

      <div className="flex flex-wrap items-center gap-2 pt-1">
        <label className="sr-only" htmlFor={`status-${application.id}`}>
          Status for {application.company}
        </label>
        <select
          id={`status-${application.id}`}
          value={application.status}
          disabled={busy}
          onChange={(event) => onStatusChange(event.target.value as ApplicationStatus)}
          className="rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-700"
        >
          {STATUSES.map((status) => (
            <option key={status.key} value={status.key}>
              {status.label}
            </option>
          ))}
        </select>
        <button type="button" onClick={onEdit} className="text-xs text-indigo-600 hover:underline">
          Edit
        </button>
        <button type="button" onClick={onDelete} className="text-xs text-red-600 hover:underline">
          Delete
        </button>
      </div>
    </article>
  )
}
