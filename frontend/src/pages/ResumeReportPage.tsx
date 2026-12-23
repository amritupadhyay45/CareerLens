import { Link, useParams } from 'react-router-dom'
import Alert from '../components/Alert'
import CareerTimeline from '../components/quality/CareerTimeline'
import CategoryCard from '../components/quality/CategoryCard'
import RingGauge from '../components/RingGauge'
import Spinner from '../components/Spinner'
import { useFetch } from '../hooks/useFetch'
import type { QualityReport, Resume } from '../lib/types'

export default function ResumeReportPage() {
  const { id } = useParams()
  const report = useFetch<QualityReport>(`/resumes/${id}/quality`)
  const resume = useFetch<Resume>(`/resumes/${id}`)

  if (report.loading || resume.loading) return <Spinner label="Checking your resume" />
  if (report.error || !report.data) return <Alert>{report.error ?? 'Report not found.'}</Alert>

  const data = report.data
  const scored = data.categories.filter((category) => category.applicable).length

  return (
    <div className="space-y-6">
      <div>
        <Link to="/resumes" className="text-sm text-indigo-600 hover:underline">
          ← Resumes
        </Link>
        <h1 className="mt-1 text-2xl font-semibold text-slate-900">Resume quality check</h1>
        <p className="text-sm text-slate-500">{resume.data?.original_filename}</p>
      </div>

      <Alert kind="info">
        This is a checklist of common resume best practices, not a real ATS score. Every
        applicant tracking system parses differently and none publish their rules. The score
        measures structure and formatting, not how strong your experience is, and the point
        values are fixed heuristics.
      </Alert>

      <section className="grid gap-6 rounded-xl border border-slate-200 bg-white p-6 md:grid-cols-[auto_1fr]">
        <div className="flex flex-col items-center gap-3">
          <RingGauge value={data.score} label="Checklist score" size={160} stroke={14} big />
        </div>
        <dl className="grid content-center gap-4 sm:grid-cols-3">
          <div>
            <dt className="text-xs text-slate-500">Points</dt>
            <dd>
              <span className="text-2xl font-semibold text-slate-900">
                {data.points.earned}/{data.points.possible}
              </span>
              <span className="block text-xs text-slate-500">{scored} categories scored</span>
            </dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Words</dt>
            <dd className="text-2xl font-semibold text-slate-900">{data.stats.words}</dd>
          </div>
          <div>
            <dt className="text-xs text-slate-500">Bullet points</dt>
            <dd className="text-2xl font-semibold text-slate-900">{data.stats.bullets}</dd>
          </div>
        </dl>
      </section>

      <div className="grid gap-6 md:grid-cols-2">
        <section className="space-y-3 rounded-xl border border-green-200 bg-green-50 p-5">
          <h2 className="text-sm font-semibold text-green-800">
            Strengths ({data.strengths.length})
          </h2>
          {data.strengths.length === 0 ? (
            <p className="text-sm text-slate-600">No category reached the “good” level yet.</p>
          ) : (
            <ul className="space-y-1 text-sm text-green-800">
              {data.strengths.map((item) => (
                <li key={item.category}>
                  <span aria-hidden="true">✓ </span>
                  {item.category}: {item.text}
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="space-y-3 rounded-xl border border-amber-200 bg-amber-50 p-5">
          <h2 className="text-sm font-semibold text-amber-800">
            Areas for improvement ({data.improvements.length})
          </h2>
          {data.improvements.length === 0 ? (
            <p className="text-sm text-slate-600">Nothing to fix. Every check passed.</p>
          ) : (
            <ul className="space-y-2 text-sm text-amber-800">
              {data.improvements.map((item, index) => (
                <li key={index}>
                  <span className="font-medium">{item.category}: </span>
                  {item.text}
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="space-y-3">
        <h2 className="text-sm font-semibold text-slate-800">Breakdown</h2>
        <div className="grid gap-4 md:grid-cols-2">
          {data.categories.map((category) => (
            <CategoryCard key={category.key} category={category} />
          ))}
        </div>
      </section>

      <section className="space-y-3 rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-sm font-semibold text-slate-800">Career timeline</h2>
        <CareerTimeline items={data.timeline.items} gaps={data.timeline.gaps} />
        <p className="text-xs text-slate-500">
          Built from date ranges the parser could read. Year-only ranges count as whole
          calendar years.
        </p>
      </section>
    </div>
  )
}
