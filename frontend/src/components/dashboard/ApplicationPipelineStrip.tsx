import { Link } from 'react-router-dom'
import { STATUSES } from '../../lib/applications'
import type { ApplicationPipeline } from '../../lib/types'

export default function ApplicationPipelineStrip({ pipeline }: { pipeline: ApplicationPipeline }) {
  return (
    <section
      aria-label="Application pipeline"
      className="rounded-xl border border-slate-200 bg-white p-5"
    >
      <div className="mb-3 flex items-center justify-between">
        <h2 className="text-sm font-semibold text-slate-800">
          Applications <span className="font-normal text-slate-500">({pipeline.total})</span>
        </h2>
        <Link to="/applications" className="text-sm text-indigo-600 hover:underline">
          Open tracker
        </Link>
      </div>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-5">
        {STATUSES.map((status) => (
          <li key={status.key}>
            <Link
              to="/applications"
              className="block rounded-lg border border-slate-200 p-3 hover:bg-slate-50"
            >
              <span className="block text-2xl font-semibold text-slate-900">
                {pipeline.by_status[status.key]}
              </span>
              <span
                className={`mt-1 inline-block rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${status.badge}`}
              >
                {status.label}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </section>
  )
}
