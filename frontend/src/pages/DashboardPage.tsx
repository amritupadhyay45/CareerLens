import { useState } from 'react'
import { Link } from 'react-router-dom'
import Alert from '../components/Alert'
import SkillChips from '../components/SkillChips'
import Spinner from '../components/Spinner'
import ActivityFeed from '../components/dashboard/ActivityFeed'
import ApplicationPipelineStrip from '../components/dashboard/ApplicationPipelineStrip'
import AnalysesTable from '../components/dashboard/AnalysesTable'
import Card from '../components/dashboard/Card'
import LatestAnalysisCard from '../components/dashboard/LatestAnalysisCard'
import ResumePerformanceList from '../components/dashboard/ResumePerformanceList'
import SkillDemandChart from '../components/dashboard/SkillDemandChart'
import TrendChart from '../components/dashboard/TrendChart'
import { useFetch } from '../hooks/useFetch'
import { api } from '../lib/api'
import { getErrorMessage } from '../lib/errors'
import type { AnalysisRow, Dashboard } from '../lib/types'

function StatCard({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5">
      <p className="text-xs text-slate-500">{label}</p>
      <p className="text-3xl font-semibold text-slate-900">{value}</p>
      {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  )
}

function EmptyState() {
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center">
      <p className="text-slate-700">No analyses yet.</p>
      <p className="mt-1 text-sm text-slate-500">
        Upload a resume, then compare it with a job description to fill this dashboard.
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
  )
}

export default function DashboardPage() {
  const { data, error, loading, reload } = useFetch<Dashboard>('/dashboard')
  const [actionError, setActionError] = useState<string | null>(null)

  if (loading && !data) return <Spinner label="Loading your dashboard" />
  if (error) return <Alert>{error}</Alert>
  if (!data) return null

  const { stats, latest } = data

  const handleDelete = async (row: AnalysisRow) => {
    if (!window.confirm(`Delete the analysis for "${row.job_title || 'Untitled role'}"?`)) return
    setActionError(null)
    try {
      await api.delete(`/analyses/${row.id}`)
      reload()
    } catch (err) {
      setActionError(getErrorMessage(err, 'Delete failed.'))
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-slate-900">Dashboard</h1>
          <p className="text-sm text-slate-500">Your resume–job analyses at a glance</p>
        </div>
        <Link
          to="/analyses/new"
          className="rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
        >
          New analysis
        </Link>
      </div>

      {actionError && <Alert>{actionError}</Alert>}

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Analyses" value={String(stats.analyses_count)} />
        <StatCard label="Resumes" value={String(stats.resumes_count)} />
        <StatCard
          label="Average score"
          value={stats.average_score === null ? 'n/a' : stats.average_score.toFixed(1)}
        />
        <StatCard
          label="Best score"
          value={stats.best_score === null ? 'n/a' : stats.best_score.toFixed(1)}
          hint={`${stats.recommendations_count} with AI recommendations`}
        />
      </div>

      {data.applications.total > 0 && <ApplicationPipelineStrip pipeline={data.applications} />}

      {!latest ? (
        <EmptyState />
      ) : (
        <div className="grid gap-6 xl:grid-cols-[1fr_20rem]">
          <div className="min-w-0 space-y-6">
            <LatestAnalysisCard latest={latest} />

            <div className="grid gap-6 lg:grid-cols-2">
              <Card title="Score trend" hint="Your most recent analyses, oldest to newest">
                <TrendChart trend={data.trend} />
              </Card>
              <Card
                title="Top required skills"
                hint="Across your analyses: on your resume vs missing"
              >
                <SkillDemandChart skills={data.top_required_skills} />
              </Card>
            </div>

            <AnalysesTable rows={data.analyses} onDelete={handleDelete} />
          </div>

          <aside className="space-y-6">
            <Card title="Most often missing" hint="Skills requested by jobs but not on your resume">
              {data.top_missing_skills.length === 0 ? (
                <p className="text-sm text-slate-500">Nothing missing so far.</p>
              ) : (
                <ul className="space-y-2">
                  {data.top_missing_skills.map((item) => (
                    <li key={item.skill} className="flex items-center justify-between text-sm">
                      <SkillChips skills={[item.skill]} tone="bad" />
                      <span className="text-xs text-slate-500">
                        {item.count} job{item.count === 1 ? '' : 's'}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Card>

            <Card title="Resume performance" hint="Average score per resume">
              <ResumePerformanceList items={data.resume_performance} />
            </Card>

            <Card title="Recent activity">
              <ActivityFeed items={data.recent_activity} />
            </Card>
          </aside>
        </div>
      )}
    </div>
  )
}
