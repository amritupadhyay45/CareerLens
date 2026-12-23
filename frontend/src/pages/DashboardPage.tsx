import { Link } from 'react-router-dom'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import Alert from '../components/Alert'
import Spinner from '../components/Spinner'
import { useFetch } from '../hooks/useFetch'
import { formatDate } from '../lib/format'
import { scoreColor } from '../lib/score'
import type { AnalysisSummary } from '../lib/types'

const CHART_LIMIT = 10

export default function DashboardPage() {
  const { data: analyses, error, loading } = useFetch<AnalysisSummary[]>('/analyses')

  if (loading) return <Spinner label="Loading your analyses" />
  if (error) return <Alert>{error}</Alert>

  const items = analyses ?? []
  const average =
    items.length > 0
      ? items.reduce((sum, item) => sum + item.overall_score, 0) / items.length
      : null
  const chartData = items
    .slice(0, CHART_LIMIT)
    .reverse()
    .map((item) => ({
      label: item.job_title || formatDate(item.created_at),
      score: item.overall_score,
    }))

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500">Your resume–job analyses</p>
        </div>
        <Link
          to="/analyses/new"
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          New analysis
        </Link>
      </div>

      {items.length === 0 ? (
        <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
          <p className="text-slate-700">No analyses yet.</p>
          <p className="mt-1 text-sm text-slate-500">
            Upload a resume, then compare it with a job description.
          </p>
          <div className="mt-4 flex justify-center gap-3 text-sm">
            <Link to="/resumes" className="font-medium text-indigo-600 hover:underline">
              Upload resume
            </Link>
            <Link to="/analyses/new" className="font-medium text-indigo-600 hover:underline">
              Start analysis
            </Link>
          </div>
        </div>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-xs text-slate-500">Analyses</p>
              <p className="text-3xl font-semibold text-slate-900">{items.length}</p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-xs text-slate-500">Average score</p>
              <p className="text-3xl font-semibold text-slate-900">
                {average?.toFixed(1)}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-white p-5">
              <p className="text-xs text-slate-500">Best score</p>
              <p className="text-3xl font-semibold text-slate-900">
                {Math.max(...items.map((item) => item.overall_score)).toFixed(1)}
              </p>
            </div>
          </div>

          <section className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="mb-4 text-sm font-medium text-slate-700">
              Recent scores (oldest to newest)
            </h2>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" vertical={false} />
                  <XAxis dataKey="label" tick={{ fontSize: 11 }} interval={0} />
                  <YAxis domain={[0, 100]} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="score" radius={[4, 4, 0, 0]} maxBarSize={64}>
                    {chartData.map((entry, index) => (
                      <Cell key={index} fill={scoreColor(entry.score)} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section>
            <h2 className="mb-3 text-sm font-medium text-slate-700">History</h2>
            <ul className="divide-y divide-slate-100 rounded-xl border border-slate-200 bg-white">
              {items.map((item) => (
                <li key={item.id}>
                  <Link
                    to={`/analyses/${item.id}`}
                    className="flex items-center justify-between px-5 py-4 hover:bg-slate-50"
                  >
                    <div>
                      <p className="font-medium text-slate-900">
                        {item.job_title || 'Untitled role'}
                      </p>
                      <p className="text-xs text-slate-500">{formatDate(item.created_at)}</p>
                    </div>
                    <span
                      className="rounded-full px-3 py-1 text-sm font-semibold text-white"
                      style={{ backgroundColor: scoreColor(item.overall_score) }}
                    >
                      {item.overall_score.toFixed(1)}
                    </span>
                  </Link>
                </li>
              ))}
            </ul>
          </section>
        </>
      )}
    </div>
  )
}
